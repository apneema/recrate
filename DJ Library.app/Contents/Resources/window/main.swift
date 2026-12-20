// DJ Library's own Mac window: a WebKit view onto the local app, so it shows up as "DJ Library"
// in the Dock and Cmd+Tab. The launcher builds this once per Mac (and again when this file changes).
import Cocoa
import WebKit

let appURL = URL(string: ProcessInfo.processInfo.environment["DJLIB_URL"] ?? "http://127.0.0.1:8765")!

// Beatport lookups (🔍): a hidden tab running the same engine as Safari, so Beatport's bot check sees a
// normal visit. It opens beatport.com/search, reads the results data built into the page, and hands it
// to DJ Library's page. One lookup at a time; only when you click 🔍.
final class BeatportTab: NSObject, WKNavigationDelegate {
    let web: WKWebView
    let window: NSWindow
    var queue: [(id: String, query: String)] = []
    var current: (id: String, query: String)? = nil
    var polls = 0
    var token = 0
    let finish: (String, [String: Any]) -> Void

    init(finish: @escaping (String, [String: Any]) -> Void) {
        self.finish = finish
        let config = WKWebViewConfiguration()
        config.websiteDataStore = WKWebsiteDataStore.default()   // keeps Beatport's "you're fine" cookie between lookups
        web = WKWebView(frame: NSRect(x: 0, y: 0, width: 1100, height: 800), configuration: config)
        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1100, height: 800),
                          styleMask: [.titled, .closable, .resizable], backing: .buffered, defer: false)
        super.init()
        web.navigationDelegate = self
        window.title = "Beatport check: tick the box, then close this window"
        window.isReleasedWhenClosed = false
        window.contentView = web
        window.center()
    }

    func lookup(id: String, query: String) {
        queue.append((id: id, query: query))
        if current == nil { next() }
    }

    func next() {
        guard !queue.isEmpty else { current = nil; return }
        let job = queue.removeFirst()
        current = job
        polls = 0
        token += 1
        let mine = token
        var comps = URLComponents(string: "https://www.beatport.com/search")!
        comps.queryItems = [URLQueryItem(name: "q", value: job.query)]
        web.load(URLRequest(url: comps.url!))
        DispatchQueue.main.asyncAfter(deadline: .now() + 25) { [weak self] in
            guard let self = self, self.token == mine, self.current != nil else { return }
            self.done(["error": "Beatport took too long to answer"])
        }
    }

    func done(_ result: [String: Any]) {
        guard let job = current else { return }
        current = nil
        token += 1
        if !window.isVisible { web.stopLoading() }   // got what we need: skip the rest of the page
        finish(job.id, result)
        next()
    }

    // The results data is in the page's first HTML, so start reading as soon as it arrives
    func webView(_ webView: WKWebView, didCommit navigation: WKNavigation!) {
        let mine = token
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.3) { [weak self] in
            guard let self = self, self.token == mine else { return }
            self.read()
        }
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) { read() }

    func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) { failed(error) }

    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) { failed(error) }

    func failed(_ error: Error) {
        let e = error as NSError
        if e.domain == NSURLErrorDomain && e.code == NSURLErrorCancelled { return }   // a redirect, or we stopped it
        if current != nil { done(["error": "Couldn't load Beatport (\(e.localizedDescription))"]) }
    }

    func read() {
        guard current != nil else { return }
        let mine = token
        let js = "(function(){var e=document.getElementById('__NEXT_DATA__');return e?e.textContent:('NO_DATA:'+document.title);})()"
        web.evaluateJavaScript(js) { [weak self] value, _ in
            guard let self = self, self.token == mine, self.current != nil else { return }
            let text = (value as? String) ?? ""
            if !text.isEmpty && !text.hasPrefix("NO_DATA:") {
                self.done(["data": text])
            } else if self.polls < 30 {   // still loading, or Beatport's check page (it moves on by itself)
                self.polls += 1
                DispatchQueue.main.asyncAfter(deadline: .now() + 0.5) { [weak self] in
                    guard let self = self, self.token == mine else { return }
                    self.read()
                }
            } else {
                self.done(["error": "verify"])   // a "verify you're human" box only a person can tick
            }
        }
    }

    func show() {
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
        if web.url == nil { web.load(URLRequest(url: URL(string: "https://www.beatport.com/")!)) }
    }
}

final class AppDelegate: NSObject, NSApplicationDelegate, WKUIDelegate, WKNavigationDelegate, WKScriptMessageHandler {
    var window: NSWindow!
    var web: WKWebView!
    var retries = 0
    var serverStopped = false
    var beatport: BeatportTab!

    func applicationDidFinishLaunching(_ notification: Notification) {
        buildMenu()
        let config = WKWebViewConfiguration()
        config.mediaTypesRequiringUserActionForPlayback = []
        config.userContentController.add(self, name: "djlib")
        // tells the page this window can do Beatport lookups itself
        config.userContentController.addUserScript(WKUserScript(source: "window.__djlibNative = {beatport: 1};",
                                                                injectionTime: .atDocumentStart, forMainFrameOnly: true))
        beatport = BeatportTab(finish: { [weak self] id, result in self?.sendBeatport(id: id, result: result) })
        web = WKWebView(frame: NSRect(x: 0, y: 0, width: 1440, height: 900), configuration: config)
        web.uiDelegate = self
        web.navigationDelegate = self
        web.autoresizingMask = [.width, .height]

        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1440, height: 900),
                          styleMask: [.titled, .closable, .miniaturizable, .resizable],
                          backing: .buffered, defer: false)
        window.title = "DJ Library"
        window.minSize = NSSize(width: 420, height: 480)
        window.backgroundColor = NSColor(calibratedRed: 0.07, green: 0.08, blue: 0.09, alpha: 1)
        window.collectionBehavior = [.fullScreenPrimary]
        window.contentView = web
        window.center()
        window.setFrameAutosaveName("DJLibraryMain")   // reopens where you left it, same size
        window.makeKeyAndOrderFront(nil)
        web.load(URLRequest(url: appURL))
        NSApp.activate(ignoringOtherApps: true)
    }

    func buildMenu() {
        let main = NSMenu()
        let appItem = NSMenuItem()
        main.addItem(appItem)
        let appMenu = NSMenu()
        appMenu.addItem(withTitle: "Hide DJ Library", action: #selector(NSApplication.hide(_:)), keyEquivalent: "h")
        appMenu.addItem(NSMenuItem.separator())
        appMenu.addItem(withTitle: "Quit DJ Library", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        appItem.submenu = appMenu

        // Undo is left out on purpose: Cmd+Z goes to DJ Library's own undo.
        let editItem = NSMenuItem()
        main.addItem(editItem)
        let edit = NSMenu(title: "Edit")
        edit.addItem(withTitle: "Cut", action: #selector(NSText.cut(_:)), keyEquivalent: "x")
        edit.addItem(withTitle: "Copy", action: #selector(NSText.copy(_:)), keyEquivalent: "c")
        edit.addItem(withTitle: "Paste", action: #selector(NSText.paste(_:)), keyEquivalent: "v")
        edit.addItem(withTitle: "Select All", action: #selector(NSText.selectAll(_:)), keyEquivalent: "a")
        editItem.submenu = edit

        let viewItem = NSMenuItem()
        main.addItem(viewItem)
        let view = NSMenu(title: "View")
        let reload = NSMenuItem(title: "Reload", action: #selector(reloadPage(_:)), keyEquivalent: "r")
        reload.target = self
        view.addItem(reload)
        let full = NSMenuItem(title: "Enter Full Screen", action: #selector(NSWindow.toggleFullScreen(_:)), keyEquivalent: "f")
        full.keyEquivalentModifierMask = [.command, .control]
        view.addItem(full)
        viewItem.submenu = view

        let winItem = NSMenuItem()
        main.addItem(winItem)
        let win = NSMenu(title: "Window")
        win.addItem(withTitle: "Minimize", action: #selector(NSWindow.performMiniaturize(_:)), keyEquivalent: "m")
        win.addItem(withTitle: "Close", action: #selector(NSWindow.performClose(_:)), keyEquivalent: "w")
        winItem.submenu = win

        NSApp.mainMenu = main
        NSApp.windowsMenu = win
    }

    @objc func reloadPage(_ sender: Any?) {
        web.reload()
    }

    // Closing the window quits the app (and stops the local server; unsynced edits are kept).
    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool {
        return true
    }

    func applicationWillTerminate(_ notification: Notification) {
        if serverStopped { return }
        var req = URLRequest(url: appURL.appendingPathComponent("api/quit"))
        req.httpMethod = "POST"
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        req.httpBody = "{}".data(using: .utf8)
        req.timeoutInterval = 2
        let done = DispatchSemaphore(value: 0)
        URLSession.shared.dataTask(with: req) { _, _, _ in done.signal() }.resume()
        _ = done.wait(timeout: .now() + 2)
    }

    // The page's Quit button, and its Beatport lookups
    func userContentController(_ userContentController: WKUserContentController, didReceive message: WKScriptMessage) {
        if let body = message.body as? String, body == "quit" {
            serverStopped = true
            NSApp.terminate(nil)
        } else if let d = message.body as? [String: Any] {
            if let q = d["bp"] as? String, let id = d["id"] as? String {
                beatport.lookup(id: id, query: q)
            } else if d["bpShow"] != nil {
                beatport.show()
            }
        }
    }

    func sendBeatport(id: String, result: [String: Any]) {
        var r = result
        r["id"] = id
        guard let data = try? JSONSerialization.data(withJSONObject: r),
              let json = String(data: data, encoding: .utf8) else { return }
        web.evaluateJavaScript("window.__bpResult && window.__bpResult(" + json + ")", completionHandler: nil)
    }

    // The server may still be starting: try again for a few seconds.
    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
        if retries >= 30 { return }
        retries += 1
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.5) {
            webView.load(URLRequest(url: appURL))
        }
    }

    // Links to other sites open in your browser.
    func webView(_ webView: WKWebView, decidePolicyFor navigationAction: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        if let u = navigationAction.request.url, let scheme = u.scheme, scheme.hasPrefix("http"), u.host != appURL.host {
            NSWorkspace.shared.open(u)
            decisionHandler(.cancel)
            return
        }
        decisionHandler(.allow)
    }

    func webView(_ webView: WKWebView, createWebViewWith configuration: WKWebViewConfiguration,
                 for navigationAction: WKNavigationAction, windowFeatures: WKWindowFeatures) -> WKWebView? {
        if let u = navigationAction.request.url {
            NSWorkspace.shared.open(u)
        }
        return nil
    }

    func webViewDidClose(_ webView: WKWebView) {
        NSApp.terminate(nil)
    }

    func webView(_ webView: WKWebView, runJavaScriptAlertPanelWithMessage message: String,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping () -> Void) {
        let a = NSAlert()
        a.messageText = message
        a.addButton(withTitle: "OK")
        a.runModal()
        completionHandler()
    }

    func webView(_ webView: WKWebView, runJavaScriptConfirmPanelWithMessage message: String,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping (Bool) -> Void) {
        let a = NSAlert()
        a.messageText = message
        a.addButton(withTitle: "OK")
        a.addButton(withTitle: "Cancel")
        completionHandler(a.runModal() == .alertFirstButtonReturn)
    }
}

let app = NSApplication.shared
let delegate = AppDelegate()
app.delegate = delegate
app.setActivationPolicy(.regular)
app.run()
