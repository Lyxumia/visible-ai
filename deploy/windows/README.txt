================================================================================
 VISIBLE AI (MATEO) - INSTALLATION AUF DEM SPOOKY-PC
 Kurzanleitung fuer Laien (Windows 11, Rechner <SPOOKY-HOSTNAME> / <SPOOKY-LAN-IP>)
================================================================================

Was ist das?
------------
Mit diesem Paket wird Visible AI (Mateo) als dauerhaft laufender Server-Dienst auf
dem Spooky-PC eingerichtet. Mateo ist danach im Heimnetz (und optional über
Tailscale) mit iPhone, Tablet oder PC erreichbar - auch ohne offenes Fenster.

Der Installer aendert NICHT deine bestehenden Dienste: Jellyfin, die SMB-Freigabe
"Seagate", Ollama, Home Assistant, Tailscale, Windows Update und fremde
Firewall-Regeln bleiben unangetastet. Neu angelegt werden nur:
  - der Windows-Dienst "VisibleAI" (Autostart)
  - die Firewall-Regel "Visible AI (Mateo) HTTPS 8443" (nur private/Domain-Netze)
  - zwei geplante Aufgaben: Watchdog (alle 5 Minuten) und Backup (taeglich 03:30)
  - die Desktop-Verknuepfung "Mateo Admin"
  - der Programmordner C:\Program Files\VisibleAI und C:\ProgramData\VisibleAI


1. Voraussetzungen
------------------
  - Der Spooky-PC laeuft, ist im Heimnetz erreichbar und du bist als Admin an
    diesem PC angemeldet (UAC-Dialog bestaetigen koennen).
  - Internetzugang auf dem Spooky-PC (fuer Python-Pakete, FFmpeg, WinSW-Fallback
    und ggf. das Ollama-Modell). WinSW liegt bereits im Paket bei.
  - Im Quellpaket muss eine gueltige deutsche Piper-Stimme liegen
    (assets\voices\de\*.onnx + .onnx.json, echte Modelldatei > 1 MB).
    Fehlt sie, laeuft die Installation trotzdem durch; der Installer zeigt dann
    am Ende einen deutlichen Hinweis, und die deutsche Sprachausgabe bleibt
    deaktiviert, bis die Stimme nachgetragen und der Installer erneut gestartet
    wurde (siehe Abschnitt 8).
  - Ollama ist auf dem Spooky-PC vorhanden und erreichbar unter
    http://127.0.0.1:11434. Der Installer prueft das und versucht bei Bedarf,
    das Modell qwen3.5:4b-q4_K_M zu laden (kann einige Minuten dauern).
    Ist Ollama nicht erreichbar, laeuft die Installation weiter; Mateo kann
    dann erst antworten, wenn Ollama laeuft und das Modell geladen ist.


2. Installation starten (vom Seagate-Share)
-------------------------------------------
  1. Auf dem Spooky-PC im Explorer den Ordner oeffnen:
        \\<SPOOKY-LAN-IP>\Seagate\VISIBLE_AI\SpookyPC\deploy\windows
  2. Doppelklick auf:  Install-Spooky.cmd
     (Alternativ Rechtsklick -> "Als Administrator ausfuehren". Der Installer
     fordert die Admin-Rechte auch selbst per UAC-Dialog an.)
  3. Windows fragt "Moechten Sie zulassen, dass ... Aenderungen an diesem
     Geraet vornimmt?" -> "Ja" klicken.
  4. Das Fenster bleibt offen, bis die Installation fertig ist. Das kann beim
     ersten Mal 5-15 Minuten dauern (Paket-Download, pip-Pakete, FFmpeg,
     ggf. Ollama-Modell).

Was macht Install-Spooky.cmd genau?
  - Es kopiert das Paket zuerst lokal nach
        %LOCALAPPDATA%\VisibleAI\Staging
    (damit die Installation auch dann klappt, wenn der Admin-Prozess keinen
    Zugriff auf den Netzwerk-Share hat).
  - Danach startet es den eigentlichen Installer
        Install-VisibleAI.ps1 -Source "%LOCALAPPDATA%\VisibleAI\Staging"
    aus dem lokalen Staging. Dieser fordert Administratorrechte an.

  Hinweis: Wenn das Kopieren vom Share scheitert (z.B. Share nicht erreichbar),
  den Ordner SpookyPC einfach komplett auf den PC kopieren (z.B. nach
  C:\Temp\SpookyPC) und dort deploy\windows\Install.cmd doppelklicken.

Am Ende zeigt das Fenster eine Zusammenfassung mit URL, Pairing-Hinweis,
Logpfaden und "Exitcode: 0". Exitcode 0 bedeutet: alles erfolgreich.
Andere Exitcodes und ihre Bedeutung stehen in docs\WINDOWS_SPOOKY.md bzw. am
Ende dieser Datei.


3. Erster Start: Admin-Konsole, Token und Pairing
-------------------------------------------------
  - Admin-Konsole im Browser auf dem Spooky-PC:
        https://127.0.0.1:8443/admin
    (Desktop-Verknuepfung "Mateo Admin")
  - Der Browser zeigt wegen des selbstsignierten Zertifikats eine Warnung.
    Einmalig "Erweitert" -> "Weiter zu 127.0.0.1 (unsicher)" klicken.
    Alternativ das CA-Zertifikat einmal in Windows importieren (optional, als
    Admin in der Eingabeaufforderung):
        certutil -user -addstore Root "C:\Program Files\VisibleAI\data\certs\ca.crt"
  - Admin-Token: steht in
        C:\Program Files\VisibleAI\data\secrets.json
    Datei mit dem Editor (als Admin) oeffnen und den Wert von "admin_token"
    herauskopieren. Diesen Token NICHT weitergeben und nicht in Screenshots
    zeigen. Die Datei wird beim ersten Start automatisch erzeugt.
  - Pairing (Kopplung von iPhone/Tablet/PC):
      In der Admin-Konsole anmelden und dort die Geraete-Kopplung starten
      (Pairing-Code bzw. QR-Code anzeigen). Auf dem Geraet die App-Seite
      https://<SPOOKY-LAN-IP>:8443 oeffnen und den Code eingeben bzw. QR scannen.
      Der Pairing-Code ist nur begrenzt gueltig - bei Bedarf in der Admin-Konsole
      einen neuen erzeugen.
  - Die App lauscht auf allen Netzwerkschnittstellen (0.0.0.0) auf Port 8443.
    Vom iPhone im gleichen WLAN ist sie unter https://<SPOOKY-LAN-IP>:8443
    erreichbar (Firewall-Regel wird vom Installer angelegt).


4. CA-Zertifikat auf dem iPhone installieren und PWA hinzufuegen
----------------------------------------------------------------
Damit Safari/iPhone dem selbstsignierten HTTPS-Zertifikat vertraut, muss das
CA-Zertifikat des Servers einmal auf dem iPhone installiert und als vertrauens-
wuerdig aktiviert werden:

  a) CA-Zertifikat aufs iPhone bringen (nur ca.crt - NIEMALS ca.key oder
     server.key weitergeben!):
       - Am einfachsten: Im iPhone-Safari
             https://<SPOOKY-LAN-IP>:8443/ca.crt
         oeffnen. Die Zertifikatswarnung einmal mit "Erweitert -> Weiter"
         bestaetigen; die Datei visible-ai-ca.crt wird als Profil angeboten
         ("Oeffnen" antippen). Es erscheint "Profil geladen".
       - Alternative: Auf dem Spooky-PC die Datei
             C:\Program Files\VisibleAI\data\certs\ca.crt
         auf den Share kopieren (\\<SPOOKY-LAN-IP>\Seagate\VISIBLE_AI\) und auf
         dem iPhone in der Dateien-App oeffnen und antippen.
  b) Profil installieren:
       Einstellungen -> Allgemein -> VPN & Geraeteverwaltung -> "Visible AI
       Local CA" (bzw. geladenes Profil) -> Installieren -> Installieren.
  c) Vertrauen aktivieren (wichtig, sonst bleibt die Warnung):
       Einstellungen -> Allgemein -> Info -> Zertifikatsvertrauen ->
       "Visible AI Local CA" einschalten.
  d) App oeffnen: Safari -> https://<SPOOKY-LAN-IP>:8443
       (Zertifikat muss passen; sonst Dienst neu starten, siehe Abschnitt 6.)
  e) PWA zum Home-Bildschirm hinzufuegen:
       In Safari unten "Teilen" (Quadrat mit Pfeil) -> "Zum Home-Bildschirm"
       -> Name z.B. "Mateo" -> "Hinzufuegen".
  Hinweis: Das Zertifikat enthaelt die LAN-IP <SPOOKY-LAN-IP>, 127.0.0.1 und die
  Hostnamen (u.a. <SPOOKY-HOSTNAME> / visible-ai.local). Aendert sich die IP oder
  kommt eine Tailscale-IP hinzu, muss das Serverzertifikat neu erzeugt werden
  (Dienst neu starten oder Installer erneut ausfuehren). Das CA-Zertifikat
  bleibt dabei normalerweise dasselbe - eine erneute Installation auf dem
  iPhone ist dann nicht noetig.


5. Tailscale / Fernzugriff (optional)
-------------------------------------
  - Der Server lauscht bereits auf 0.0.0.0:8443, also auf allen Interfaces.
  - Auf dem Spooky-PC und auf dem iPhone Tailscale installieren und mit
    demselben Tailnet verbinden (auf dem Spooky-PC ggf. "Tailscale als Dienst"
    aktivieren, damit die Verbindung auch ohne Anmeldung besteht).
  - Danach auf dem Spooky-PC den Dienst VisibleAI neu starten, damit das
    Serverzertifikat die Tailscale-IP (100.x.y.z) und ggf. den MagicDNS-Namen
    aufnimmt. Am einfachsten: Installer erneut ausfuehren (idempotent, Daten
    bleiben erhalten) oder als Admin:
        Restart-Service VisibleAI
    (Der Server erzeugt das Serverzertifikat beim Start neu, wenn die
    Tailscale-IP fehlt; das CA-Zertifikat bleibt gleich.)
  - Auf dem iPhone im Tailnet aufrufen:
        https://<Tailscale-IP-des-Spooky-PCs>:8443
    bzw. https://<MagicDNS-Name>:8443
  - Die Firewall-Regel gilt nur fuer private und Domain-Netzwerke; das
    Tailscale-Interface wird von Windows ueblicherweise als privates Netz
    behandelt. Falls der Zugriff ueber Tailscale nicht klappt, in den
    Windows-Firewall-Einstellungen pruefen, ob das Tailscale-Netz als
    "Privat" eingestuft ist (der Installer aendert daran nichts).
  - Nach einem Wechsel der Tailscale-IP (z.B. Neuinstallation) Zertifikat
    wieder per Dienst-Neustart auffrischen.


6. Dienst, Watchdog, Logs
-------------------------
  - Dienst: "VisibleAI" (Dienste-App: services.msc). Starttyp Automatisch,
    Neustart bei Absturz nach 5 s (WinSW), zusaetzlich Recovery ueber Windows.
  - Watchdog: geplante Aufgabe \VisibleAI\Watchdog, alle 5 Minuten, laeuft als
    SYSTEM auch ohne Anmeldung. Prueft https://127.0.0.1:8443/api/health,
    startet den Dienst bei Bedarf neu und protokolliert RAM/CPU.
  - Backup: geplante Aufgabe \VisibleAI\Backup, taeglich 03:30, SYSTEM.
  - Logdateien (alle unter C:\ProgramData\VisibleAI\Logs):
        Install.log      Installationsprotokoll (inkl. Hardware, pip, Fehler)
        WinSW.out.log    Ausgaben des Dienstes (stdout, wird rotiert)
        WinSW.err.log    Fehlerausgaben des Dienstes (stderr, wird rotiert)
        Watchdog.log     Watchdog-Protokoll (max. 5 MB, 3 alte Dateien)
        Backup.log       Backup-Protokoll (max. 5 MB, 3 alte Dateien)
        Restore.log      Protokoll von Restore-Backup.ps1
    Zusaetzlich: C:\Program Files\VisibleAI\data\logs\ (App-Logs, z.B. asr.log)
    Hardwarebericht: C:\ProgramData\VisibleAI\hardware.json

  - Dienst manuell neu starten (Admin-Eingabeaufforderung/PowerShell):
        Restart-Service VisibleAI
        Get-Service VisibleAI
    Logs ansehen (Editor oder PowerShell):
        notepad C:\ProgramData\VisibleAI\Logs\Watchdog.log
        Get-Content C:\ProgramData\VisibleAI\Logs\WinSW.err.log -Tail 50


7. Backup und Wiederherstellung
-------------------------------
  - Jeden Tag um 03:30 Uhr erstellt der Spooky-PC automatisch ein ZIP-Backup:
        C:\ProgramData\VisibleAI\Backups\visible-ai-YYYYMMDD-HHMMSS.zip
    Inhalt: config.json, secrets.json, certs\ (CA + Serverzertifikat),
    visible.db (konsistent inkl. WAL-Inhalt), optional memory-export.json.
    Aufbewahrung: 14 Tage (aeltere Backups werden automatisch geloescht).
  - Zusaetzlich wird das Backup auf das Seagate-Laufwerk kopiert, falls ein
    Laufwerk mit der Bezeichnung "Seagate" vorhanden ist:
        <Seagate>:\VISIBLE_AI\Backups\
    Ist kein solches Laufwerk da, wird die zusaetzliche Kopie einfach
    uebersprungen (kein Fehler).
  - Backup sofort ausloesen (Admin-PowerShell):
        Start-ScheduledTask -TaskPath "\VisibleAI\" -TaskName "Backup"
    oder direkt:
        powershell -ExecutionPolicy Bypass -File "C:\Program Files\VisibleAI\scripts\Backup.ps1"

  Backup zurueckspielen (ersetzen des aktuellen Stands):
    1. Admin-PowerShell oeffnen (Windows-Taste -> "PowerShell" -> Rechtsklick
       "Als Administrator ausfuehren").
    2. Befehl ausfuehren (Beispiel-Dateiname anpassen):
         powershell -ExecutionPolicy Bypass -File "C:\Program Files\VisibleAI\scripts\Restore-Backup.ps1" -BackupPath "C:\ProgramData\VisibleAI\Backups\visible-ai-20261214-033000.zip"
       (mit -Force ohne Rueckfrage; das Skript legt vorher automatisch eine
       Sicherung des aktuellen Stands an).
    3. Das Skript stoppt den Dienst, ersetzt config.json, secrets.json, certs\
       und visible.db (alte -wal/-shm-Dateien werden entfernt), startet den
       Dienst und prueft den Health-Check. Ergebnis: "Restore erfolgreich" bzw.
       Exitcode 0.
    Manuell (falls das Skript nicht verfuegbar ist): Dienst stoppen, ZIP
    entpacken, config.json + secrets.json + certs\ + visible.db nach
    C:\Program Files\VisibleAI\data kopieren, dabei visible.db-wal und
    visible.db-shm loeschen, Dienst starten.
    Hinweis: Backups enthalten secrets.json und certs\ (private Schluessel) -
    ZIP-Dateien deshalb nicht oeffentlich teilen.


8. Deutsche Stimme nachtragen (falls der Installer warnt)
---------------------------------------------------------
  - Der Installer prueft assets\voices\de auf echte Piper-Modelle
    (*.onnx groesser als 1 MB mit gleichnamiger .onnx.json, z.B.
    de_DE-thorsten-medium.onnx und de_DE-thorsten-medium.onnx.json).
  - Fehlt die Stimme (oder sind nur Platzhalterdateien vorhanden), erscheint
    am Ende eine Warnung. Dann:
      1. Die echten Modelldateien im Quellpaket unter assets\voices\de ablegen
         (auf dem Mac) bzw. direkt unter
         C:\Program Files\VisibleAI\assets\voices\de (auf dem Spooky-PC).
      2. Installer erneut ausfuehren (Daten und Einstellungen bleiben erhalten).
    Die Stimme kann spaeter in der Admin-Konsole umgestellt werden.


9. Energie / Standby
--------------------
  Der Installer aendert KEINE Energieeinstellungen. Damit Mateo dauerhaft
  erreichbar bleibt, sollte der Spooky-PC im Netzbetrieb nicht in Standby oder
  Ruhezustand gehen. Das kann man in Windows manuell einstellen:
      Einstellungen -> System -> Energie und Akku -> Bildschirm, Standby und
      Ruhezustand -> "Nie" (Netzbetrieb)
  Monitor-Aus ist unproblematisch. Details und optionale powercfg-Befehle
  stehen in docs\WINDOWS_SPOOKY.md. Windows Update wird nicht veraendert;
  nach einem Neustart startet der Dienst automatisch wieder.


10. Aenderungen, Update, Deinstallation
---------------------------------------
  - Update: Installer einfach erneut ausfuehren (z.B. nach erneutem Staging).
    Vorhandene data\ (Datenbank, Konfiguration, Zertifikate) bleibt erhalten.
  - Konfiguration: C:\Program Files\VisibleAI\data\config.json (Einstellungen
    moeglichst in der Admin-Konsole aendern; die Datei wird vom Installer nie
    ueberschrieben).
  - Deinstallieren (Daten bleiben erhalten):
        powershell -ExecutionPolicy Bypass -File "C:\Program Files\VisibleAI\deploy\windows\Uninstall-VisibleAI.ps1"
    Mit -PurgeData werden zusaetzlich data\, Logs, Backups und Caches geloescht:
        powershell -ExecutionPolicy Bypass -File "C:\Program Files\VisibleAI\deploy\windows\Uninstall-VisibleAI.ps1" -PurgeData
    Jellyfin, SMB/Seagate, Ollama, Home Assistant und Tailscale werden dabei
    nicht angefasst.


11. Exitcodes des Installers (bei Fehlern)
------------------------------------------
  0   Erfolg
  1   unerwarteter Fehler (Details in Install.log)
  2   UAC-Dialog abgebrochen / keine Adminrechte
  4   Quellordner unvollstaendig (z.B. app\main.py oder requirements-windows.txt fehlt)
  10  Python 3.11 konnte nicht bereitgestellt werden
  11  venv-Erstellung oder pip-Installation fehlgeschlagen (Netzwerk/Proxy pruefen)
  12  Kopieren der Anwendung fehlgeschlagen
  13  FFmpeg fehlt / konnte nicht installiert werden
  14  WinSW konnte nicht geladen/verifiziert werden
  15  Dienst konnte nicht installiert/registriert werden
  16  Dienst gestartet, aber Health-Check unter https://127.0.0.1:8443/api/health
      nach 180 s nicht erfolgreich (Logs: WinSW.out.log / WinSW.err.log)
  17  Geplante Aufgaben (Watchdog/Backup) konnten nicht registriert werden

  Bei Fehlern: C:\ProgramData\VisibleAI\Logs\Install.log oeffnen (letzte Zeilen
  mit "ERROR" oder "WARN"), Ursache beheben und Install-Spooky.cmd / Install.cmd
  einfach erneut ausfuehren. Der Installer ist idempotent und kann beliebig oft
  wiederholt werden.

================================================================================
 Technische Details stehen in docs\WINDOWS_SPOOKY.md im Paket
 (auf dem Share unter \\<SPOOKY-LAN-IP>\Seagate\VISIBLE_AI\SpookyPC\docs\WINDOWS_SPOOKY.md).
================================================================================
