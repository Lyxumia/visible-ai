"""Security helpers: local CA/TLS generation, pairing codes, token hashing, signed media URLs."""
from __future__ import annotations

import base64
import hashlib
import hmac
import ipaddress
import os
import secrets
import shutil
import socket
import subprocess
import threading
from datetime import datetime
import time
from collections import defaultdict, deque
from pathlib import Path

from . import config

# Private/authorized networks: loopback, RFC1918 LAN, link-local, Tailscale
# 100.64.0.0/10, IPv6 ULA/link-local. Public internet clients never receive
# owner/admin access without network isolation.
_PRIVATE_NETWORKS = (
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("169.254.0.0/16"),
    ipaddress.ip_network("100.64.0.0/10"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("fc00::/7"),
    ipaddress.ip_network("fe80::/10"),
)


def is_private_client_host(host: str | None) -> bool:
    """True for loopback, LAN, Tailscale and local hostnames; False for public IPs."""
    if not host:
        return False
    h = str(host).strip().strip("[]")
    if h in ("testclient", "localhost"):
        return True
    if "%" in h:
        h = h.split("%", 1)[0]
    if h.lower().startswith("::ffff:"):
        h = h[7:]
    try:
        ip = ipaddress.ip_address(h)
    except ValueError:
        return False
    return any(ip.version == net.version and ip in net for net in _PRIVATE_NETWORKS)

CERT_DIR = config.CERT_DIR
CA_KEY = CERT_DIR / "ca.key"
CA_CERT = CERT_DIR / "ca.crt"
SERVER_KEY = CERT_DIR / "server.key"
SERVER_CERT = CERT_DIR / "server.crt"
SERVER_CSR = CERT_DIR / "server.csr"
SERVER_EXT = CERT_DIR / "server.ext"
PAIRING_TTL = 900  # 15 minutes
PAIRING_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
_tls_lock = threading.Lock()


def _cert_dns_names(cert: Path) -> list[str]:
    try:
        from cryptography import x509
        c = x509.load_pem_x509_certificate(cert.read_bytes())
        san = c.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
        out = [n for n in san.get_values_for_type(x509.DNSName)]
        out += [str(ip) for ip in san.get_values_for_type(x509.IPAddress)]
        return out
    except Exception:
        return []


def _cert_valid_days(cert: Path) -> float:
    try:
        from cryptography import x509
        from datetime import timezone
        c = x509.load_pem_x509_certificate(cert.read_bytes())
        return (c.not_valid_after_utc - datetime.now(timezone.utc)).total_seconds() / 86400.0
    except Exception:
        return -1.0


def cert_fingerprint(cert: Path | None = None) -> str:
    cert = cert or SERVER_CERT
    if not cert.exists():
        return ""
    try:
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes
        c = x509.load_pem_x509_certificate(cert.read_bytes())
        fp = c.fingerprint(hashes.SHA256())
        return ":".join(f"{b:02X}" for b in fp)
    except Exception:
        return ""


def _write_private(path: Path, data: bytes) -> None:
    path.write_bytes(data)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def ensure_tls(force: bool = False) -> dict:
    """Create (or renew) the local CA and server certificate using pure Python cryptography (macOS/Linux/Windows)."""
    from datetime import datetime, timedelta, timezone
    from ipaddress import ip_address
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

    with _tls_lock:
        CERT_DIR.mkdir(parents=True, exist_ok=True)
        tail_ips, tail_name = config.get_tailscale_identity()
        ips = config.get_lan_ips() + tail_ips
        hostnames = set(config.get_local_hostnames())
        if tail_name:
            hostnames.add(tail_name)
        hostnames.update({"localhost", "visible-ai.local"})
        try:
            hn = socket.gethostname()
            if hn:
                hostnames.add(hn.split(".")[0] + ".local")
        except Exception:
            pass
        dns = sorted({h for h in hostnames if h})
        all_ips = sorted({"127.0.0.1", *ips})
        needed = set(dns) | set(all_ips)
        current_sans = set(_cert_dns_names(SERVER_CERT)) if SERVER_CERT.exists() else set()
        days_left = _cert_valid_days(SERVER_CERT) if SERVER_CERT.exists() else -1
        need_new_ca = force or not CA_CERT.exists() or not CA_KEY.exists() or _cert_valid_days(CA_CERT) < 30
        need_new_server = need_new_ca or not SERVER_CERT.exists() or not SERVER_KEY.exists() or days_left < 30 or not needed.issubset(current_sans)
        if not need_new_server:
            return tls_info()
        now = datetime.now(timezone.utc)
        if need_new_ca:
            ca_key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
            ca_name = x509.Name([x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Visible AI"), x509.NameAttribute(NameOID.COMMON_NAME, "Visible AI Local CA")])
            ca_cert = (
                x509.CertificateBuilder().subject_name(ca_name).issuer_name(ca_name).public_key(ca_key.public_key())
                .serial_number(x509.random_serial_number()).not_valid_before(now - timedelta(days=1)).not_valid_after(now + timedelta(days=3650))
                .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
                .add_extension(x509.KeyUsage(digital_signature=True, content_commitment=False, key_encipherment=False, data_encipherment=False, key_agreement=False, key_cert_sign=True, crl_sign=True, encipher_only=False, decipher_only=False), critical=True)
                .add_extension(x509.SubjectKeyIdentifier.from_public_key(ca_key.public_key()), critical=False)
                .sign(ca_key, hashes.SHA256())
            )
            _write_private(CA_KEY, ca_key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL, serialization.NoEncryption()))
            CA_CERT.write_bytes(ca_cert.public_bytes(serialization.Encoding.PEM))
        else:
            ca_cert = x509.load_pem_x509_certificate(CA_CERT.read_bytes())
            ca_key = serialization.load_pem_private_key(CA_KEY.read_bytes(), password=None)
        server_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        server_name = x509.Name([x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Visible AI"), x509.NameAttribute(NameOID.COMMON_NAME, "visible-ai.local")])
        san_entries = [x509.DNSName(h) for h in dns] + [x509.IPAddress(ip_address(ip)) for ip in all_ips]
        builder = (
            x509.CertificateBuilder().subject_name(server_name).issuer_name(ca_cert.subject).public_key(server_key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(now - timedelta(days=1)).not_valid_after(now + timedelta(days=397))
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
            .add_extension(x509.KeyUsage(digital_signature=True, content_commitment=False, key_encipherment=True, data_encipherment=False, key_agreement=False, key_cert_sign=False, crl_sign=False, encipher_only=False, decipher_only=False), critical=True)
            .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
            .add_extension(x509.SubjectAlternativeName(san_entries), critical=False)
            .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()), critical=False)
        )
        server_cert = builder.sign(ca_key, hashes.SHA256())
        _write_private(SERVER_KEY, server_key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL, serialization.NoEncryption()))
        SERVER_CERT.write_bytes(server_cert.public_bytes(serialization.Encoding.PEM))
        return tls_info()


def tls_info() -> dict:
    ips = config.get_lan_ips()
    return {
        "ca_cert": str(CA_CERT) if CA_CERT.exists() else "",
        "server_cert": str(SERVER_CERT) if SERVER_CERT.exists() else "",
        "server_key": str(SERVER_KEY) if SERVER_KEY.exists() else "",
        "fingerprint": cert_fingerprint(SERVER_CERT),
        "ca_fingerprint": cert_fingerprint(CA_CERT),
        "sans": _cert_dns_names(SERVER_CERT) if SERVER_CERT.exists() else [],
        "days_left": round(_cert_valid_days(SERVER_CERT), 1) if SERVER_CERT.exists() else -1,
        "lan_ips": ips,
        "hostnames": config.get_local_hostnames(),
    }


# ----------------------------------------------------------------------------
# Token / pairing helpers
# ----------------------------------------------------------------------------
def sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def new_device_token() -> str:
    return secrets.token_urlsafe(32)


def verify_admin_token(token: str | None) -> bool:
    if not token:
        return False
    sec = config.load_secrets()
    return hmac.compare_digest(str(token), sec["admin_token"])


def create_pairing_code(ttl: int = PAIRING_TTL) -> dict:
    sec = config.load_secrets()
    code = "".join(secrets.choice(PAIRING_ALPHABET) for _ in range(8))
    expires = time.time() + ttl
    sec["pairing"] = {
        "code_hash": sha256_hex(sec["pairing_salt"] + ":" + code),
        "code": code,
        "expires_at": expires,
        "created_at": time.time(),
    }
    config.save_secrets(sec)
    return {"code": code, "expires_at": expires, "ttl": ttl}


def current_pairing() -> dict | None:
    sec = config.load_secrets()
    p = sec.get("pairing")
    if not p or p.get("expires_at", 0) <= time.time():
        return None
    return {"code": p.get("code", ""), "expires_at": p["expires_at"], "created_at": p.get("created_at", 0)}


def revoke_pairing() -> None:
    sec = config.load_secrets()
    sec.pop("pairing", None)
    config.save_secrets(sec)


def verify_and_consume_pairing(code: str) -> bool:
    if not code:
        return False
    sec = config.load_secrets()
    p = sec.get("pairing")
    if not p or p.get("expires_at", 0) <= time.time():
        return False
    norm = "".join(ch for ch in code.upper().strip() if ch.isalnum())
    candidate = sha256_hex(sec["pairing_salt"] + ":" + norm)
    if not hmac.compare_digest(candidate, p.get("code_hash", "")):
        return False
    # one-time: remove immediately
    sec.pop("pairing", None)
    config.save_secrets(sec)
    return True


# ----------------------------------------------------------------------------
# Signed media URLs
# ----------------------------------------------------------------------------
def sign_media(relpath: str, ttl: int = 7200) -> dict:
    sec = config.load_secrets()
    rel = relpath.lstrip("/")
    exp = int(time.time()) + ttl
    msg = f"{rel}|{exp}".encode("utf-8")
    sig = base64.urlsafe_b64encode(hmac.new(sec["media_secret"].encode("utf-8"), msg, hashlib.sha256).digest()).decode("ascii").rstrip("=")
    return {"url": f"/media/{rel}?exp={exp}&sig={sig}", "expires_at": exp}


def verify_media_signature(relpath: str, exp: str | int | None, sig: str | None) -> bool:
    if not exp or not sig:
        return False
    try:
        exp_i = int(exp)
    except Exception:
        return False
    if exp_i < time.time():
        return False
    sec = config.load_secrets()
    rel = relpath.lstrip("/")
    msg = f"{rel}|{exp_i}".encode("utf-8")
    expected = base64.urlsafe_b64encode(hmac.new(sec["media_secret"].encode("utf-8"), msg, hashlib.sha256).digest()).decode("ascii").rstrip("=")
    return hmac.compare_digest(expected, sig)


class RateLimiter:
    """Tiny in-memory sliding-window limiter."""

    def __init__(self) -> None:
        self._hits: dict[str, deque] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str, limit: int, window_s: float) -> bool:
        now = time.monotonic()
        with self._lock:
            q = self._hits[key]
            while q and now - q[0] > window_s:
                q.popleft()
            if len(q) >= limit:
                return False
            q.append(now)
            return True


limiter = RateLimiter()
