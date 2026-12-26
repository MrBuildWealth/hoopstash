// Hoopstash's own window on a Mac. The installer builds it on your computer: it runs start.py and shows it.
// A contribution to the community by MrBuildWealth, https://mrbuildwealth.com
import Cocoa
import WebKit

final class App: NSObject, NSApplicationDelegate, WKUIDelegate, WKNavigationDelegate, WKScriptMessageHandler {
    var window: NSWindow!
    var web: WKWebView!
    let server = Process()
    var heard = ""
    var opened = false
    var titleWatch: NSKeyValueObservation?

    func applicationDidFinishLaunching(_ n: Notification) {
        let setup = WKWebViewConfiguration()
        setup.userContentController.add(self, name: "brand")
        web = WKWebView(frame: .zero, configuration: setup)
        web.uiDelegate = self
        web.navigationDelegate = self
        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1280, height: 820),
                          styleMask: [.titled, .closable, .miniaturizable, .resizable], backing: .buffered, defer: false)
        window.title = ""
        window.contentView = web
        titleWatch = web.observe(\.title) { [weak self] page, _ in self?.window.title = page.title ?? "" }   // your name, once you give one
        window.center()
        window.setFrameAutosaveName("Hoopstash")
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
        start()
    }

    func start() {
        let info = Bundle.main.infoDictionary ?? [:]
        server.executableURL = URL(fileURLWithPath: info["HoopstashPython"] as? String ?? "/usr/bin/python3")
        server.arguments = [info["HoopstashScript"] as? String ?? ""]
        var env = ProcessInfo.processInfo.environment
        env["HOOPSTASH_QUIET"] = "1"
        env["HOOPSTASH_APP"] = "1"
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        server.environment = env
        let out = Pipe()
        server.standardOutput = out
        out.fileHandleForReading.readabilityHandler = { h in
            let data = h.availableData
            if data.isEmpty { h.readabilityHandler = nil; DispatchQueue.main.async { self.gaveUp() }; return }
            let text = String(decoding: data, as: UTF8.self)
            DispatchQueue.main.async { self.listen(text) }
        }
        do { try server.run() } catch { gaveUp() }
    }

    func listen(_ text: String) {
        heard += text
        if opened { return }
        guard let found = heard.range(of: "http://127\\.0\\.0\\.1:[0-9]+/", options: .regularExpression),
              let url = URL(string: String(heard[found])) else { return }
        opened = true
        web.load(URLRequest(url: url))
    }

    // your logo in the Dock while it is open
    func userContentController(_ c: WKUserContentController, didReceive message: WKScriptMessage) {
        let text = message.body as? String ?? ""
        let start = "data:image/png;base64,"
        if text.hasPrefix(start), let data = Data(base64Encoded: String(text.dropFirst(start.count))), let picture = NSImage(data: data) {
            NSApp.applicationIconImage = picture
        } else {
            NSApp.applicationIconImage = nil
        }
    }

    func gaveUp() {
        if opened { return }
        opened = true
        ask("It could not start. Run the install again.", cancel: false) { _ in NSApp.terminate(nil) }
    }

    func ask(_ text: String, cancel: Bool, _ done: @escaping (Bool) -> Void) {
        let box = NSAlert()
        box.messageText = text
        box.addButton(withTitle: "OK")
        if cancel { box.addButton(withTitle: "Cancel") }
        box.beginSheetModal(for: window) { done($0 == .alertFirstButtonReturn) }
    }

    // the page's own questions and file pickers
    func webView(_ w: WKWebView, runJavaScriptAlertPanelWithMessage text: String, initiatedByFrame f: WKFrameInfo, completionHandler done: @escaping () -> Void) {
        ask(text, cancel: false) { _ in done() }
    }
    func webView(_ w: WKWebView, runJavaScriptConfirmPanelWithMessage text: String, initiatedByFrame f: WKFrameInfo, completionHandler done: @escaping (Bool) -> Void) {
        ask(text, cancel: true, done)
    }
    func webView(_ w: WKWebView, runOpenPanelWith p: WKOpenPanelParameters, initiatedByFrame f: WKFrameInfo, completionHandler done: @escaping ([URL]?) -> Void) {
        let pick = NSOpenPanel()
        pick.allowsMultipleSelection = p.allowsMultipleSelection
        pick.beginSheetModal(for: window) { done($0 == .OK ? pick.urls : nil) }
    }

    // only Hoopstash itself is shown here; a link to anywhere else opens in the browser
    func webView(_ w: WKWebView, decidePolicyFor a: WKNavigationAction, decisionHandler decide: @escaping (WKNavigationActionPolicy) -> Void) {
        if let url = a.request.url, url.scheme?.hasPrefix("http") == true, url.host != "127.0.0.1" {
            NSWorkspace.shared.open(url)
            return decide(.cancel)
        }
        decide(.allow)
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ app: NSApplication) -> Bool { true }
    func applicationWillTerminate(_ n: Notification) { if server.isRunning { server.terminate() } }
}

let app = NSApplication.shared
app.setActivationPolicy(.regular)
let menu = NSMenu()
func submenu(_ title: String, _ items: [(String, Selector, String)]) {
    let holder = NSMenuItem()
    let m = NSMenu(title: title)
    for (name, action, key) in items { m.addItem(withTitle: name, action: action, keyEquivalent: key) }
    holder.submenu = m
    menu.addItem(holder)
}
submenu("Hoopstash", [("Hide Hoopstash", #selector(NSApplication.hide(_:)), "h"), ("Quit Hoopstash", #selector(NSApplication.terminate(_:)), "q")])
submenu("Edit", [("Undo", Selector(("undo:")), "z"), ("Redo", Selector(("redo:")), "Z"), ("Cut", #selector(NSText.cut(_:)), "x"),
                 ("Copy", #selector(NSText.copy(_:)), "c"), ("Paste", #selector(NSText.paste(_:)), "v"), ("Select All", #selector(NSText.selectAll(_:)), "a")])
submenu("Window", [("Minimize", #selector(NSWindow.performMiniaturize(_:)), "m"), ("Close", #selector(NSWindow.performClose(_:)), "w")])
app.mainMenu = menu
let delegate = App()
app.delegate = delegate
app.run()
