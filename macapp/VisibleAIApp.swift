// VISIBLE AI – native macOS admin app (WKWebView wrapper with pinned local TLS and automatic server start)
import Cocoa
import WebKit
import Security

let projectRoot = ProcessInfo.processInfo.environment["VISIBLE_PROJECT_ROOT"] ?? FileManager.default.homeDirectoryForCurrentUser.path + "/Visible AI"
let serverBase = "https://127.0.0.1:8443"
let certPath = projectRoot + "/data/certs/server.crt"
let secretsPath = projectRoot + "/data/secrets.json"
let launcherPath = projectRoot + "/tools/visible-ai-server"

func readAdminToken() -> String {
    guard let data = FileManager.default.contents(atPath: secretsPath),
          let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
          let tok = obj["admin_token"] as? String else { return "" }
    return tok
}

func loadServerCertificate() -> SecCertificate? {
    guard let pem = try? String(contentsOfFile: certPath, encoding: .utf8) else { return nil }
    let lines = pem.components(separatedBy: .newlines).filter { !$0.hasPrefix("-----") && !$0.isEmpty }
    guard let der = Data(base64Encoded: lines.joined()) else { return nil }
    return SecCertificateCreateWithData(nil, der as CFData)
}

/// Accept exactly the certificate stored in data/certs/server.crt (written by our own server on this Mac).
func isPinnedServerTrust(_ trust: SecTrust) -> Bool {
    guard let pinned = loadServerCertificate() else { return false }
    guard let chain = SecTrustCopyCertificateChain(trust) as? [SecCertificate], let leaf = chain.first else { return false }
    let a = SecCertificateCopyData(leaf) as Data
    let b = SecCertificateCopyData(pinned) as Data
    return a == b
}

final class PinnedSessionDelegate: NSObject, URLSessionDelegate {
    func urlSession(_ session: URLSession, didReceive challenge: URLAuthenticationChallenge, completionHandler: @escaping (URLSession.AuthChallengeDisposition, URLCredential?) -> Void) {
        if challenge.protectionSpace.authenticationMethod == NSURLAuthenticationMethodServerTrust, let trust = challenge.protectionSpace.serverTrust, isPinnedServerTrust(trust) {
            completionHandler(.useCredential, URLCredential(trust: trust))
        } else {
            completionHandler(.performDefaultHandling, nil)
        }
    }
}

final class AppDelegate: NSObject, NSApplicationDelegate, WKNavigationDelegate, WKUIDelegate {
    var window: NSWindow!
    var webView: WKWebView!
    let sessionDelegate = PinnedSessionDelegate()
    lazy var urlSession: URLSession = URLSession(configuration: .ephemeral, delegate: sessionDelegate, delegateQueue: nil)

    func applicationDidFinishLaunching(_ notification: Notification) {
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
        startAndLoad()
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }

    func startAndLoad() {
        loadShell(message: "Mateo-Server wird vorbereitet …", detail: "Einen Moment bitte.")
        DispatchQueue.global(qos: .userInitiated).async {
            self.checkHealth { ok in
                if ok { DispatchQueue.main.async { self.loadAdmin() }; return }
                self.runLauncher(["start"]) {
                    self.checkHealth { ok2 in
                        DispatchQueue.main.async {
                            if ok2 { self.loadAdmin() } else { self.loadShell(message: "Der Mateo-Server konnte nicht gestartet werden.", detail: "Bitte prüfe data/logs/server.out und starte die App erneut.") }
                        }
                    }
                }
            }
        }
    }

    func checkHealth(completion: @escaping (Bool) -> Void) {
        guard let url = URL(string: serverBase + "/api/health") else { completion(false); return }
        var req = URLRequest(url: url); req.timeoutInterval = 2.5
        urlSession.dataTask(with: req) { _, resp, _ in
            completion((resp as? HTTPURLResponse)?.statusCode == 200)
        }.resume()
    }

    func runLauncher(_ args: [String], completion: @escaping () -> Void) {
        let p = Process()
        p.executableURL = URL(fileURLWithPath: "/bin/zsh")
        p.arguments = ["-lc", "\"\(launcherPath)\" " + args.joined(separator: " ")]
        p.currentDirectoryURL = URL(fileURLWithPath: projectRoot)
        p.standardOutput = Pipe(); p.standardError = Pipe()
        do { try p.run(); p.waitUntilExit() } catch { }
        completion()
    }

    func loadAdmin() {
        let tok = readAdminToken()
        guard let url = URL(string: serverBase + "/admin#t=" + tok) else { loadShell(message: "Ungültige Admin-URL", detail: ""); return }
        webView.load(URLRequest(url: url))
    }

    func loadShell(message: String, detail: String) {
        let html = """
        <!doctype html><html lang="de"><head><meta charset="utf-8"><style>
        body{margin:0;height:100vh;display:flex;align-items:center;justify-content:center;background:#0f0d0c;color:#f4ede4;font-family:-apple-system,BlinkMacSystemFont,sans-serif}
        .card{text-align:center;max-width:520px;padding:40px}.ring{width:64px;height:64px;border-radius:50%;border:3px solid rgba(242,184,128,.25);border-top-color:#f2b880;margin:0 auto 24px;animation:spin 1s linear infinite}
        h1{font-weight:600;font-size:24px;margin:0 0 10px;color:#ffe3c4}p{color:#b9aaa0;line-height:1.5}@keyframes spin{to{transform:rotate(360deg)}}
        </style></head><body><div class="card"><div class="ring"></div><h1>\(message)</h1><p>\(detail)</p></div></body></html>
        """
        webView.loadHTMLString(html, baseURL: nil)
    }

    // Only allow our own admin origin inside the app window; everything else opens in the default browser.
    func webView(_ webView: WKWebView, decidePolicyFor navigationAction: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let url = navigationAction.request.url else { decisionHandler(.cancel); return }
        if url.scheme == "about" || (url.scheme == "https" && url.host == "127.0.0.1" && url.port == 8443) {
            decisionHandler(.allow)
        } else if url.scheme == "http" || url.scheme == "https" {
            NSWorkspace.shared.open(url); decisionHandler(.cancel)
        } else {
            decisionHandler(.cancel)
        }
    }

    func webView(_ webView: WKWebView, didReceive challenge: URLAuthenticationChallenge, completionHandler: @escaping (URLSession.AuthChallengeDisposition, URLCredential?) -> Void) {
        if challenge.protectionSpace.authenticationMethod == NSURLAuthenticationMethodServerTrust, let trust = challenge.protectionSpace.serverTrust, isPinnedServerTrust(trust) {
            completionHandler(.useCredential, URLCredential(trust: trust))
        } else {
            completionHandler(.performDefaultHandling, nil)
        }
    }

    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
        loadShell(message: "Verbindung zum Mateo-Server fehlgeschlagen.", detail: "Die App versucht es automatisch erneut, sobald der Server bereit ist.")
        DispatchQueue.main.asyncAfter(deadline: .now() + 3.0) { self.startAndLoad() }
    }

    func webView(_ webView: WKWebView, runJavaScriptAlertPanelWithMessage message: String, initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping () -> Void) {
        let a = NSAlert(); a.messageText = "VISIBLE AI"; a.informativeText = message; a.addButton(withTitle: "OK"); a.beginSheetModal(for: window) { _ in completionHandler() }
    }

    func webView(_ webView: WKWebView, runJavaScriptConfirmPanelWithMessage message: String, initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping (Bool) -> Void) {
        let a = NSAlert(); a.messageText = "Bestätigung"; a.informativeText = message; a.addButton(withTitle: "OK"); a.addButton(withTitle: "Abbrechen")
        a.beginSheetModal(for: window) { resp in completionHandler(resp == .alertFirstButtonReturn) }
    }

    func webView(_ webView: WKWebView, runJavaScriptTextInputPanelWithPrompt prompt: String, defaultText: String?, initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping (String?) -> Void) {
        let a = NSAlert(); a.messageText = prompt; a.addButton(withTitle: "OK"); a.addButton(withTitle: "Abbrechen")
        let input = NSTextField(frame: NSRect(x: 0, y: 0, width: 320, height: 24)); input.stringValue = defaultText ?? ""; a.accessoryView = input
        a.beginSheetModal(for: window) { resp in completionHandler(resp == .alertFirstButtonReturn ? input.stringValue : nil) }
    }

    @objc func reloadAdmin() { startAndLoad() }
    @objc func openInBrowser() { if let u = URL(string: serverBase + "/admin#t=" + readAdminToken()) { NSWorkspace.shared.open(u) } }
    @objc func restartServer() {
        loadShell(message: "Mateo-Server wird neu gestartet …", detail: "")
        DispatchQueue.global().async { self.runLauncher(["restart"]) { DispatchQueue.main.async { self.startAndLoad() } } }
    }
    @objc func openDisplayInBrowser() {
        // Open the mobile display in the default browser and copy the current pairing URL if available.
        if let u = URL(string: serverBase + "/") { NSWorkspace.shared.open(u) }
    }

    func buildMenu() {
        let main = NSMenu()
        let appItem = NSMenuItem(); main.addItem(appItem)
        let appMenu = NSMenu()
        appMenu.addItem(withTitle: "Über VISIBLE AI", action: #selector(NSApplication.orderFrontStandardAboutPanel(_:)), keyEquivalent: "")
        appMenu.addItem(.separator())
        appMenu.addItem(withTitle: "Admin im Browser öffnen", action: #selector(openInBrowser), keyEquivalent: "").target = self
        appMenu.addItem(withTitle: "Anzeige im Browser öffnen", action: #selector(openDisplayInBrowser), keyEquivalent: "").target = self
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
        viewMenu.addItem(withTitle: "Admin neu laden", action: #selector(reloadAdmin), keyEquivalent: "r").target = self
        viewMenu.addItem(withTitle: "Mateo-Server neu starten", action: #selector(restartServer), keyEquivalent: "R").target = self
        viewMenu.addItem(.separator())
        viewMenu.addItem(withTitle: "Vollbild", action: #selector(NSWindow.toggleFullScreen(_:)), keyEquivalent: "f").target = window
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
