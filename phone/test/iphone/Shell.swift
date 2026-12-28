// The app as it looks from the Home Screen: Apple's web engine, edge to edge.
// It does what drive.py says: fetches the next step, runs it, answers.
import UIKit
import WebKit

@main final class App: UIResponder, UIApplicationDelegate {
    var window: UIWindow?
    func application(_ a: UIApplication, didFinishLaunchingWithOptions o: [UIApplication.LaunchOptionsKey: Any]?) -> Bool {
        window = UIWindow(frame: UIScreen.main.bounds)
        window!.rootViewController = Page()
        window!.makeKeyAndVisible()
        return true
    }
}
final class Page: UIViewController, WKUIDelegate {
    var web: WKWebView!
    override var preferredStatusBarStyle: UIStatusBarStyle { .lightContent }
    override func viewDidLoad() {
        let how = WKWebViewConfiguration()
        how.allowsInlineMediaPlayback = true
        how.userContentController.addUserScript(WKUserScript(source: "Object.defineProperty(navigator,'standalone',{get:()=>true});window.errs=[];addEventListener('error',e=>errs.push(e.message));addEventListener('unhandledrejection',e=>errs.push(String(e.reason)))", injectionTime: .atDocumentStart, forMainFrameOnly: true))
        web = WKWebView(frame: view.bounds, configuration: how)
        web.autoresizingMask = [.flexibleWidth, .flexibleHeight]
        web.scrollView.contentInsetAdjustmentBehavior = .never
        web.scrollView.isScrollEnabled = false
        web.isOpaque = false; web.backgroundColor = .black; view.backgroundColor = .black
        web.uiDelegate = self
        view.addSubview(web)
        next()
    }
    func next() {
        URLSession.shared.dataTask(with: URL(string: "http://localhost:9000/next")!) { data, _, _ in
            guard let data, let step = try? JSONSerialization.jsonObject(with: data) as? [String: String] else { return DispatchQueue.main.asyncAfter(deadline: .now() + 0.2) { self.next() } }
            DispatchQueue.main.async { self.run(step) }
        }.resume()
    }
    func run(_ step: [String: String]) {
        if let to = step["go"] { web.load(URLRequest(url: URL(string: to)!)); return answer("ok") }
        web.callAsyncJavaScript(step["js"] ?? "", in: nil, in: .page) { r in
            switch r {
            case .success(let v): self.answer((v as? String) ?? String(describing: v))
            case .failure(let e): self.answer("ERROR " + ((e as NSError).userInfo["WKJavaScriptExceptionMessage"] as? String ?? e.localizedDescription))
            }
        }
    }
    func answer(_ text: String) {
        var r = URLRequest(url: URL(string: "http://localhost:9000/did")!)
        r.httpMethod = "POST"; r.httpBody = text.data(using: .utf8)
        URLSession.shared.dataTask(with: r) { _, _, _ in DispatchQueue.main.async { self.next() } }.resume()
    }
}
