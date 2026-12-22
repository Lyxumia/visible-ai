// VISIBLE AI – native macOS admin app for the productive Windows Mateo server.
// Connects directly to the private Tailscale HTTPS endpoint (system-trusted Tailscale certificate)
// and loads the Windows admin UI/API/WebSocket. Access is authorized by the private LAN/Tailscale
// network boundary; no admin key, token entry or login mask is required.
import Cocoa
import WebKit

let defaultsServerKey = "VisibleServerURL"
let envServerKey = "VISIBLE_ADMIN_SERVER_URL"

/// Validate and normalise the Windows Mateo endpoint. Only publicly trusted Tailscale HTTPS
/// hostnames on the existing Serve port 8443 are accepted (no HTTP, LAN IPs, localhost or arbitrary hosts).
func normalizeServerURL(_ raw: String) -> URL? {
    var value = raw.trimmingCharacters(in: .whitespacesAndNewlines)
    while value.hasSuffix("/") { value.removeLast() }
    guard !value.isEmpty, let components = URLComponents(string: value),
          let scheme = components.scheme?.lowercased(), scheme == "https",
          let host = components.host?.lowercased(), !host.isEmpty,
          host.hasSuffix(".ts.net"), components.port == 8443,
          components.user == nil, components.password == nil,
          components.query == nil, components.fragment == nil,
          components.path.isEmpty || components.path == "/" else { return nil }
    return URL(string: "https://\(host):8443")
}

func configuredServerURL() -> URL? {
    if let env = ProcessInfo.processInfo.environment[envServerKey], let url = normalizeServerURL(env) {
        return url
    }
    if let stored = UserDefaults.standard.string(forKey: defaultsServerKey), let url = normalizeServerURL(stored) {
        return url
    }
    if let plist = Bundle.main.object(forInfoDictionaryKey: "VisibleServerURL") as? String,
       let url = normalizeServerURL(plist) {
        return url
    }
    return nil
}

final class AppDelegate: NSObject, NSApplicationDelegate, WKNavigationDelegate, WKUIDelegate {
    var window: NSWindow!
    var webView: WKWebView!
    var serverURL: URL?
    var session: URLSession!
    var retryWorkItem: DispatchWorkItem?

    func applicationDidFinishLaunching(_ notification: Notification) {
        session = URLSession(configuration: .ephemeral)
        buildMenu()
        let cfg = WKWebViewConfiguration()
        cfg.websiteDataStore = .default()
        cfg.preferences.setValue(true, forKey: "developerExtrasEnabled")
        cfg.mediaTypesRequiringUserActionForPlayback = []
        webView = WKWebView(frame: .zero, configuration: cfg)
        webView.navigationDelegate = self
        webView.uiDelegate = self
        webView.setValue(false, forKey: "drawsBackground")
        webView.allowsBackForwardNavigationGestures = false
        let frame = NSRect(x: 0, y: 0, width: 1320, height: 900)
        window = NSWindow(contentRect: frame, styleMask: [.titled, .closable, .miniaturizable, .resizable, .fullSizeContentView], backing: .buffered, defer: false)
        window.title = "VISIBLE AI – Mateo Admin"
        window.titlebarAppearsTransparent = true
        window.titleVisibility = .hidden
        window.backgroundColor = NSColor(calibratedRed: 0.059, green: 0.051, blue: 0.047, alpha: 1)
        window.minSize = NSSize(width: 980, height: 680)
        window.contentView = webView
        window.center()
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
        serverURL = configuredServerURL()
        if serverURL == nil {
            loadShell(message: "Windows-Server nicht konfiguriert",
                      detail: "Bitte im Menü „VISIBLE AI → Server-Adresse ändern …“ die Tailscale-Adresse des Windows-Servers (https://<host>.ts.net:8443) eingeben.")
            DispatchQueue.main.async { self.promptForServerURL(firstRun: true) }
        } else {
            connectToServer()
        }
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }

    func cancelRetry() {
        retryWorkItem?.cancel()
        retryWorkItem = nil
    }

    func scheduleRetry(after seconds: TimeInterval = 4.0) {
        cancelRetry()
        let item = DispatchWorkItem { [weak self] in
            self?.retryWorkItem = nil
            self?.connectToServer()
        }
        retryWorkItem = item
        DispatchQueue.main.asyncAfter(deadline: .now() + seconds, execute: item)
    }

    func connectToServer() {
        guard let base = serverURL else { return }
        cancelRetry()
        guard let healthURL = URL(string: base.absoluteString + "/api/health") else { return }
        var request = URLRequest(url: healthURL)
        request.timeoutInterval = 5.0
        request.cachePolicy = .reloadIgnoringLocalAndRemoteCacheData
        // Default URLSession trust evaluation: Tailscale HTTPS certificates are publicly trusted
        // (system PKI, certificate rotation works); invalid/expired certificates fail closed.
        session.dataTask(with: request) { [weak self] data, response, error in
            DispatchQueue.main.async {
                guard let self = self else { return }
                guard let http = response as? HTTPURLResponse, http.statusCode == 200 else {
                    let detail: String
                    if let e = error {
                        detail = "Verbindung über Tailscale fehlgeschlagen: \(e.localizedDescription). Läuft Tailscale auf Mac und Windows-Server?"
                    } else {
                        detail = "Der Windows-Server antwortet nicht mit Status 200. Bitte Tailscale und den VisibleAI-Dienst prüfen."
                    }
                    self.loadShell(message: "Windows-Mateo nicht erreichbar", detail: detail)
                    self.scheduleRetry()
                    return
                }
                self.loadAdmin()
            }
        }.resume()
    }

    func loadAdmin() {
        guard let base = serverURL, let url = URL(string: base.absoluteString + "/admin") else {
            loadShell(message: "Ungültige Admin-URL", detail: "")
            return
        }
        webView.load(URLRequest(url: url))
    }

    func promptForServerURL(firstRun: Bool = false) {
        let alert = NSAlert()
        alert.messageText = "Windows-Server-Adresse"
        alert.informativeText = "Bitte die bestehende Tailscale-HTTPS-Adresse des produktiven Windows-Mateo-Servers eingeben (nur https://<host>.ts.net:8443)."
        let field = NSTextField(frame: NSRect(x: 0, y: 0, width: 420, height: 24))
        field.placeholderString = "https://<host>.ts.net:8443"
        field.stringValue = serverURL?.absoluteString ?? ""
        alert.accessoryView = field
        alert.window.initialFirstResponder = field
        alert.addButton(withTitle: "Speichern")
        alert.addButton(withTitle: "Abbrechen")
        if alert.runModal() == .alertFirstButtonReturn {
            guard let url = normalizeServerURL(field.stringValue) else {
                let err = NSAlert()
                err.messageText = "Ungültige Server-Adresse"
                err.informativeText = "Erlaubt ist ausschließlich eine Tailscale-HTTPS-Adresse auf Port 8443, z. B. https://<host>.ts.net:8443. HTTP, LAN-IPs, localhost und andere Ports werden abgelehnt."
                err.addButton(withTitle: "OK")
                err.runModal()
                DispatchQueue.main.async { self.promptForServerURL(firstRun: firstRun) }
                return
            }
            UserDefaults.standard.set(url.absoluteString, forKey: defaultsServerKey)
            serverURL = url
            loadShell(message: "Verbinde mit Windows-Mateo …", detail: url.absoluteString)
            connectToServer()
        } else if firstRun && serverURL == nil {
            loadShell(message: "Windows-Server nicht konfiguriert", detail: "Bitte im Menü „VISIBLE AI → Server-Adresse ändern …“ die Tailscale-Adresse des Windows-Servers eingeben.")
        }
    }

    @objc func changeServerURL() {
        promptForServerURL(firstRun: false)
    }

    func loadShell(message: String, detail: String) {
        let html = """
        <!doctype html><html lang="de"><head><meta charset="utf-8"><style>
        body{margin:0;height:100vh;display:flex;align-items:center;justify-content:center;background:#0f0d0c;color:#f4ede4;font-family:-apple-system,BlinkMacSystemFont,sans-serif}
        .card{text-align:center;max-width:560px;padding:40px}.ring{width:64px;height:64px;border-radius:50%;border:3px solid rgba(242,184,128,.25);border-top-color:#f2b880;margin:0 auto 24px;animation:spin 1s linear infinite}
        h1{font-weight:600;font-size:24px;margin:0 0 10px;color:#ffe3c4}p{color:#b9aaa0;line-height:1.5;white-space:pre-line}@keyframes spin{to{transform:rotate(360deg)}}
        </style></head><body><div class="card"><div class="ring"></div><h1>\(escapeHTML(message))</h1><p>\(escapeHTML(detail))</p></div></body></html>
        """
        webView.loadHTMLString(html, baseURL: nil)
    }

    func escapeHTML(_ value: String) -> String {
        value.replacingOccurrences(of: "&", with: "&amp;")
            .replacingOccurrences(of: "<", with: "&lt;")
            .replacingOccurrences(of: ">", with: "&gt;")
            .replacingOccurrences(of: "\"", with: "&quot;")
    }

    // Only the configured Windows Tailscale origin may be navigated inside the app window.
    // All API and WebSocket URLs are relative to this origin (wss://<host>:8443/ws).
    func webView(_ webView: WKWebView, decidePolicyFor navigationAction: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let url = navigationAction.request.url else { decisionHandler(.cancel); return }
        if url.scheme == "about" { decisionHandler(.allow); return }
        if let base = serverURL, url.scheme == "https", url.host?.lowercased() == base.host?.lowercased(), url.port == base.port {
            decisionHandler(.allow)
        } else if url.scheme == "http" || url.scheme == "https" {
            NSWorkspace.shared.open(url)
            decisionHandler(.cancel)
        } else {
            decisionHandler(.cancel)
        }
    }

    func webView(_ webView: WKWebView, createWebViewWith configuration: WKWebViewConfiguration, for navigationAction: WKNavigationAction, windowFeatures: WKWindowFeatures) -> WKWebView? {
        if let url = navigationAction.request.url {
            if let base = serverURL, url.scheme == "https", url.host?.lowercased() == base.host?.lowercased(), url.port == base.port {
                webView.load(URLRequest(url: url))
            } else {
                NSWorkspace.shared.open(url)
            }
        }
        return nil
    }

    func webView(_ webView: WKWebView, didReceive challenge: URLAuthenticationChallenge, completionHandler: @escaping (URLSession.AuthChallengeDisposition, URLCredential?) -> Void) {
        // System PKI validation only: verifies the Tailscale HTTPS certificate chain and hostname.
        completionHandler(.performDefaultHandling, nil)
    }

    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
        if (error as NSError).code == NSURLErrorCancelled { return }
        loadShell(message: "Verbindung zum Windows-Mateo fehlgeschlagen", detail: "\(error.localizedDescription)\n\nBitte Tailscale-Verbindung und den VisibleAI-Dienst auf dem Windows-Server prüfen. Ein erneuter Verbindungsversuch läuft automatisch.")
        scheduleRetry()
    }

    func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) {
        if (error as NSError).code == NSURLErrorCancelled { return }
        loadShell(message: "Verbindung zum Windows-Mateo fehlgeschlagen", detail: "\(error.localizedDescription)\n\nBitte Tailscale-Verbindung und den VisibleAI-Dienst auf dem Windows-Server prüfen. Ein erneuter Verbindungsversuch läuft automatisch.")
        scheduleRetry()
    }

    // MARK: - Menüs / Aktionen
    @objc func reloadAdmin() {
        if serverURL == nil { promptForServerURL(firstRun: true); return }
        loadShell(message: "Verbinde mit Windows-Mateo …", detail: serverURL?.absoluteString ?? "")
        connectToServer()
    }

    @objc func openAdminInBrowser() {
        guard let base = serverURL, let url = URL(string: base.absoluteString + "/admin") else { return }
        NSWorkspace.shared.open(url)
    }

    @objc func openDisplayInBrowser() {
        guard let base = serverURL, let url = URL(string: base.absoluteString + "/") else { return }
        NSWorkspace.shared.open(url)
    }

    func buildMenu() {
        let main = NSMenu()
        let appItem = NSMenuItem(); main.addItem(appItem)
        let appMenu = NSMenu()
        appMenu.addItem(withTitle: "Über VISIBLE AI", action: #selector(NSApplication.orderFrontStandardAboutPanel(_:)), keyEquivalent: "")
        appMenu.addItem(.separator())
        let reload = appMenu.addItem(withTitle: "Admin neu laden", action: #selector(reloadAdmin), keyEquivalent: "r"); reload.target = self
        let addr = appMenu.addItem(withTitle: "Server-Adresse ändern …", action: #selector(changeServerURL), keyEquivalent: ""); addr.target = self
        appMenu.addItem(.separator())
        let browserAdmin = appMenu.addItem(withTitle: "Admin im Browser öffnen", action: #selector(openAdminInBrowser), keyEquivalent: ""); browserAdmin.target = self
        let browserDisplay = appMenu.addItem(withTitle: "Mateo-Anzeige im Browser öffnen", action: #selector(openDisplayInBrowser), keyEquivalent: ""); browserDisplay.target = self
        appMenu.addItem(.separator())
        appMenu.addItem(withTitle: "VISIBLE AI beenden", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        appItem.submenu = appMenu

        let editItem = NSMenuItem(); main.addItem(editItem)
        let editMenu = NSMenu(title: "Bearbeiten")
        editMenu.addItem(withTitle: "Widerrufen", action: Selector(("undo:")), keyEquivalent: "z")
        editMenu.addItem(withTitle: "Wiederholen", action: Selector(("redo:")), keyEquivalent: "Z")
        editMenu.addItem(.separator())
        editMenu.addItem(withTitle: "Ausschneiden", action: #selector(NSText.cut(_:)), keyEquivalent: "x")
        editMenu.addItem(withTitle: "Kopieren", action: #selector(NSText.copy(_:)), keyEquivalent: "c")
        editMenu.addItem(withTitle: "Einfügen", action: #selector(NSText.paste(_:)), keyEquivalent: "v")
        editMenu.addItem(withTitle: "Alles auswählen", action: #selector(NSText.selectAll(_:)), keyEquivalent: "a")
        editItem.submenu = editMenu

        let viewItem = NSMenuItem(); main.addItem(viewItem)
        let viewMenu = NSMenu(title: "Ansicht")
        viewMenu.addItem(withTitle: "Vollbild", action: #selector(NSWindow.toggleFullScreen(_:)), keyEquivalent: "f")
        viewItem.submenu = viewMenu

        let winItem = NSMenuItem(); main.addItem(winItem)
        let winMenu = NSMenu(title: "Fenster")
        winMenu.addItem(withTitle: "Minimieren", action: #selector(NSWindow.performMiniaturize(_:)), keyEquivalent: "m")
        winMenu.addItem(withTitle: "Schließen", action: #selector(NSWindow.performClose(_:)), keyEquivalent: "w")
        winItem.submenu = winMenu
        NSApp.mainMenu = main
    }
}

let app = NSApplication.shared
let delegate = AppDelegate()
app.delegate = delegate
app.setActivationPolicy(.regular)
app.run()
