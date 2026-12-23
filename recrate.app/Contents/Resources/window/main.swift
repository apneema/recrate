// re:crate's own Mac window: a WebKit view onto the local app, so it shows up as "re:crate"
// in the Dock and Cmd+Tab. The launcher builds this once per Mac (and again when this file changes).
import Cocoa
import Carbon
import WebKit

let appURL = URL(string: ProcessInfo.processInfo.environment["DJLIB_URL"] ?? "http://127.0.0.1:8765")!

// Grab's global hotkey: works while re:crate is open, even in the background. macOS's own hotkey
// registration, so no Accessibility permission is needed. The page tells us the combo ("Ctrl+Opt+S").
final class GrabHotkey {
    static var current: GrabHotkey?
    var ref: EventHotKeyRef?
    var handlerInstalled = false
    let onPress: () -> Void

    init(onPress: @escaping () -> Void) { self.onPress = onPress }

    func set(_ combo: String) -> Bool {
        if let r = ref { UnregisterEventHotKey(r); ref = nil }
        guard let key = GrabHotkey.parse(combo) else { return false }
        if !handlerInstalled {
            var spec = EventTypeSpec(eventClass: OSType(kEventClassKeyboard), eventKind: UInt32(kEventHotKeyPressed))
            InstallEventHandler(GetApplicationEventTarget(), { (_, _, _) -> OSStatus in
                DispatchQueue.main.async { GrabHotkey.current?.onPress() }
                return noErr
            }, 1, &spec, nil, nil)
            handlerInstalled = true
        }
        GrabHotkey.current = self
        let id = EventHotKeyID(signature: OSType(0x444A4C42), id: 1)
        return RegisterEventHotKey(key.0, key.1, id, GetApplicationEventTarget(), 0, &ref) == noErr
    }

    static func parse(_ combo: String) -> (UInt32, UInt32)? {
        let keys: [String: UInt32] = [
            "a": 0x00, "s": 0x01, "d": 0x02, "f": 0x03, "h": 0x04, "g": 0x05, "z": 0x06, "x": 0x07, "c": 0x08, "v": 0x09,
            "b": 0x0B, "q": 0x0C, "w": 0x0D, "e": 0x0E, "r": 0x0F, "y": 0x10, "t": 0x11, "1": 0x12, "2": 0x13, "3": 0x14,
            "4": 0x15, "6": 0x16, "5": 0x17, "9": 0x19, "7": 0x1A, "8": 0x1C, "0": 0x1D, "o": 0x1F, "u": 0x20, "i": 0x22,
            "p": 0x23, "l": 0x25, "j": 0x26, "k": 0x28, "n": 0x2D, "m": 0x2E,
            "f1": 0x7A, "f2": 0x78, "f3": 0x63, "f4": 0x76, "f5": 0x60, "f6": 0x61, "f7": 0x62, "f8": 0x64,
            "f9": 0x65, "f10": 0x6D, "f11": 0x67, "f12": 0x6F]
        var mods: UInt32 = 0
        var code: UInt32? = nil
        for part in combo.split(separator: "+").map({ $0.trimmingCharacters(in: .whitespaces).lowercased() }) {
            switch part {
            case "ctrl", "control": mods |= UInt32(controlKey)
            case "opt", "alt", "option": mods |= UInt32(optionKey)
            case "shift": mods |= UInt32(shiftKey)
            case "cmd", "command": mods |= UInt32(cmdKey)
            default: code = keys[part]
            }
        }
        guard let c = code, mods != 0 else { return nil }
        return (c, mods)
    }
}

// Beatport lookups (🔍): a hidden tab running the same engine as Safari, so Beatport's bot check sees a
// normal visit. It opens beatport.com/search, reads the results data built into the page, and hands it
// to re:crate's page. One lookup at a time; only when you click 🔍.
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
    var hotkey: GrabHotkey!

    func applicationDidFinishLaunching(_ notification: Notification) {
        buildMenu()
        // show the current icon right away, even if the Dock still has an old one cached
        if let path = Bundle.main.path(forResource: "AppIcon", ofType: "icns"), let icon = NSImage(contentsOfFile: path) {
            NSApp.applicationIconImage = icon
        }
        let config = WKWebViewConfiguration()
        config.mediaTypesRequiringUserActionForPlayback = []
        config.userContentController.add(self, name: "djlib")
        // tells the page this window can do Beatport lookups itself
        config.userContentController.addUserScript(WKUserScript(source: "window.__djlibNative = {beatport: 1, hotkey: 1};",
                                                                injectionTime: .atDocumentStart, forMainFrameOnly: true))
        beatport = BeatportTab(finish: { [weak self] id, result in self?.sendBeatport(id: id, result: result) })
        hotkey = GrabHotkey(onPress: { [weak self] in self?.grabNow() })
        web = WKWebView(frame: NSRect(x: 0, y: 0, width: 1440, height: 900), configuration: config)
        web.uiDelegate = self
        web.navigationDelegate = self
        web.autoresizingMask = [.width, .height]

        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1440, height: 900),
                          styleMask: [.titled, .closable, .miniaturizable, .resizable],
                          backing: .buffered, defer: false)
        window.title = "re:crate"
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
        appMenu.addItem(withTitle: "Hide re:crate", action: #selector(NSApplication.hide(_:)), keyEquivalent: "h")
        appMenu.addItem(NSMenuItem.separator())
        appMenu.addItem(withTitle: "Quit re:crate", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        appItem.submenu = appMenu

        // Undo is left out on purpose: Cmd+Z goes to re:crate's own undo.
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
            } else if let combo = d["hotkey"] as? String {
                let ok = hotkey.set(combo)
                web.evaluateJavaScript("window.__hotkeyResult && window.__hotkeyResult(" + (ok ? "true" : "false") + ")", completionHandler: nil)
            }
        }
    }

    // the hotkey: the server reads Spotify, checks your library, adds the song and shows a notification
    func grabNow() {
        var req = URLRequest(url: appURL.appendingPathComponent("api/grab/now"))
        req.httpMethod = "POST"
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        req.httpBody = "{}".data(using: .utf8)
        URLSession.shared.dataTask(with: req) { [weak self] _, _, _ in
            DispatchQueue.main.async { self?.web.evaluateJavaScript("window.__grabbed && window.__grabbed()", completionHandler: nil) }
        }.resume()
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
