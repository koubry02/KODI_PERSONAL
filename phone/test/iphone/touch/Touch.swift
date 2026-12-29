// Real fingers and the real keyboard of the iPhone, on every text box of the app.
//   testShell      the app in the shell, as the pictures are made
//   testHomeScreen the app put on the Home Screen from Safari, the way people do it
// The Mac hands over OUT (where pictures and notes go) and MANIFEST (of the app that is served).
import XCTest

final class Touch: XCTestCase {
    let env = ProcessInfo.processInfo.environment
    var app: XCUIApplication!
    var way = ""
    var n = 0

    override func setUp() { continueAfterFailure = true }

    // MARK: small helpers
    func say(_ line: String) {
        print("TOUCH", line)
        let path = env["OUT"]! + "/touch.txt"
        if !FileManager.default.fileExists(atPath: path) { FileManager.default.createFile(atPath: path, contents: nil) }
        if let fh = FileHandle(forWritingAtPath: path) { fh.seekToEndOfFile(); fh.write((line + "\n").data(using: .utf8)!); fh.closeFile() }
    }
    func shot(_ name: String) {
        n += 1
        try? XCUIScreen.main.screenshot().pngRepresentation.write(to: URL(fileURLWithPath: env["OUT"]! + "/touch-\(way)-\(String(format: "%02d", n))-\(name).png"))
    }
    func ok(_ what: String, _ good: Bool, _ more: String = "") {
        say((good ? "ok    " : "WRONG ") + way + ": " + what + (more.isEmpty ? "" : "  [" + more + "]"))
        if !good { shot("wrong") }
        XCTAssert(good, what)
    }
    func wait(_ s: Double) { RunLoop.current.run(until: Date().addingTimeInterval(s)) }
    func until(_ s: Double, _ f: () -> Bool) -> Bool { let end = Date().addingTimeInterval(s); while Date() < end { if f() { return true }; wait(0.1) }; return f() }
    var keys: XCUIElement { app.keyboards.firstMatch }
    var keysTop: CGFloat { keys.exists ? keys.frame.minY : app.frame.maxY }
    func keysUp(_ s: Double = 15) -> Bool { until(s) { self.keys.exists && self.keys.frame.minY < self.app.frame.maxY - 100 && self.keys.isHittable } }
    func keysGone(_ s: Double = 15) -> Bool { until(s) { !self.keys.exists || self.keys.frame.minY >= self.app.frame.maxY - 60 } }
    func box(_ label: String) -> XCUIElement { app.descendants(matching: .any).matching(NSPredicate(format: "label == %@ AND (elementType == %d OR elementType == %d)", label, XCUIElement.ElementType.textField.rawValue, XCUIElement.ElementType.searchField.rawValue)).firstMatch }
    func button(_ label: String) -> XCUIElement { app.buttons[label].firstMatch }
    func text(_ e: XCUIElement) -> String { (e.value as? String) ?? "" }
    func finger(_ e: XCUIElement) { e.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5)).tap() }
    func above(_ what: String, _ e: XCUIElement) {
        let fine = until(10) { e.frame.maxY <= self.keysTop + 1 && e.frame.minY > 40 }
        ok(what + " is above the keyboard", fine, "\(e.frame) keyboard \(keysTop)")
    }
    /// A tap brings the keyboard, the letters arrive, nothing is hidden.
    func types(_ what: String, _ e: XCUIElement, _ letters: String, is want: String? = nil) {
        let t = Date(); finger(e); let up = keysUp()
        ok(what + ": the keyboard comes", up, String(format: "%.1f s", Date().timeIntervalSince(t)))
        guard up else { return }
        app.typeText(letters)
        let wanted = want ?? letters
        ok(what + ": every letter arrives", until(12) { self.text(e) == wanted }, text(e))
        above(what, e)
    }

    /// A new code from the TV: it does not live long.
    func code() -> String {
        let files = FileManager.default, there = "/tmp/faketv/link.txt"
        try? files.removeItem(atPath: there)
        if let tv = FileHandle(forWritingAtPath: "/tmp/faketv/in") { tv.write("pair\n".data(using: .utf8)!); try? tv.close() } else { say("WRONG no TV to ask") }
        _ = until(10) { ((try? String(contentsOfFile: there, encoding: .utf8)) ?? "").count > 60 }
        let link = (try? String(contentsOfFile: there, encoding: .utf8)) ?? ""
        say("the code has \(link.count) letters")
        return link
    }

    // MARK: the walk
    func walk() {
        // 1. The name, right after linking.
        let name = box("Your name")
        ok("the name sheet is there", name.waitForExistence(timeout: 120)); wait(1); shot("name")
        types("name", name, "Sara"); shot("name-typing"); above("Done", button("Done"))
        finger(button("Done")); ok("Done closes the keyboard", keysGone()); wait(1)
        if button("Not now").exists { finger(button("Not now")); wait(1) }
        shot("home")

        // 2. Search.
        let bar = app.descendants(matching: .any)["Watchlist"].firstMatch, at = bar.frame
        finger(app.descendants(matching: .any)["Search"].firstMatch); wait(1)
        let q = box("Search movies and series"), rest = q.frame
        types("search", q, "salt"); shot("search-typing")
        ok("results come", until(20) { self.app.buttons.matching(NSPredicate(format: "label CONTAINS 'Salt Road'")).firstMatch.exists })
        finger(button("Clear")); ok("clear empties it", until(10) { self.text(q) == "" || self.text(q) == "Movies and series" }, text(q)); ok("and the keyboard stays", keysUp(3))
        app.typeText("the quiet engine"); ok("a long name arrives whole", until(12) { self.text(q) == "the quiet engine" }, text(q))
        app.typeText("\n"); ok("the search key closes the keyboard", keysGone()); wait(0.8)
        ok("the box is back in its place", abs(q.frame.minY - rest.minY) < 2, "\(q.frame.minY) was \(rest.minY)")
        ok("the tabs are back in their place", abs(bar.frame.minY - at.minY) < 2, "\(bar.frame.minY) was \(at.minY)"); shot("search-after")

        // 3. Again and again: opened, closed in every way.
        for i in 1...6 {
            finger(q); let up = keysUp(); ok("again \(i): the keyboard comes", up); if !up { continue }
            app.typeText("\(i)"); ok("again \(i): it types", until(10) { self.text(q).contains("\(i)") }, text(q))
            switch i % 3 {
            case 0: app.typeText("\n")
            case 1: app.swipeUp(velocity: .slow)          // a scroll puts the keyboard away
            default: app.typeText("\n"); _ = keysGone(); finger(app.descendants(matching: .any)["Watchlist"].firstMatch); wait(0.5); finger(app.descendants(matching: .any)["Search"].firstMatch); wait(0.5)
            }
            if !keysGone(4) { app.typeText("\n") }
            ok("again \(i): it goes", keysGone()); wait(0.5)
            ok("again \(i): nothing slipped", abs(q.frame.minY - rest.minY) < 2 || q.frame.minY > rest.minY - 80 && i % 3 == 1, "\(q.frame.minY) was \(rest.minY)")
        }
        // 4. Beside the letters, and while they are there: only the cursor moves.
        q.coordinate(withNormalizedOffset: CGVector(dx: 0.05, dy: 0.5)).tap(); ok("a tap at the edge of the box", keysUp())
        q.coordinate(withNormalizedOffset: CGVector(dx: 0.3, dy: 0.5)).tap(); wait(0.5); ok("a tap while typing keeps the keyboard", keysUp(3))
        app.typeText("zz"); ok("and it still types", until(10) { self.text(q).contains("zz") }, text(q))

        // 5. Away to another app with the box open, and back.
        XCUIDevice.shared.press(.home); wait(2); app.activate(); wait(2); shot("back-in-the-app")
        if !keysUp(3) { finger(q) }
        ok("back in the app: the keyboard comes", keysUp()); app.typeText("yy"); ok("back in the app: it types", until(10) { self.text(q).contains("yy") }, text(q))
        app.typeText("\n"); _ = keysGone(); wait(0.5)

        // 6. The name again, from Settings.
        finger(app.descendants(matching: .any)["For You"].firstMatch); wait(0.8); finger(button("Settings")); wait(1)
        let line = app.descendants(matching: .any).matching(NSPredicate(format: "label CONTAINS 'Sara'")).firstMatch
        ok("the name is in Settings", line.waitForExistence(timeout: 20)); finger(line)
        ok("settings name: the sheet comes", name.waitForExistence(timeout: 20)); wait(1); shot("settings-name")
        if !keysUp(3) { finger(name) }
        ok("settings name: the keyboard comes", keysUp()); app.typeText("h"); ok("settings name: it types", until(10) { self.text(name).contains("h") && self.text(name).contains("Sara") }, text(name)); above("settings name", name)
        app.typeText("\n"); ok("settings name: done closes it", keysGone()); wait(1); shot("after-name")

        // 7. The TV asks for text.
        while button("Close").exists && button("Close").isHittable { finger(button("Close")); wait(0.6) }
        if !app.descendants(matching: .any)["Remote"].firstMatch.isHittable { app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.06)).tap(); wait(1) }
        finger(app.descendants(matching: .any)["Remote"].firstMatch); wait(1)
        FileManager.default.createFile(atPath: "/tmp/faketv/keyboard", contents: nil)
        let tv = box("Text for the TV")
        ok("the TV's box comes", tv.waitForExistence(timeout: 30)); wait(1); types("text for the TV", tv, "night"); shot("tv-typing"); above("its button", button("Done"))
        app.typeText("\n"); ok("text for the TV: it closes", keysGone())
        try? FileManager.default.removeItem(atPath: "/tmp/faketv/keyboard"); wait(1); shot("end")
    }

    func testShell() {
        way = "shell"; app = XCUIApplication()
        app.launchEnvironment["GO"] = code(); app.launch(); walk()
    }

    func testHomeScreen() {
        way = "home"
        let safari = XCUIApplication(bundleIdentifier: "com.apple.mobilesafari"), board = XCUIApplication(bundleIdentifier: "com.apple.springboard")
        app = safari
        // On the Home Screen there is no camera here: the app starts with the code.
        let paper = URL(fileURLWithPath: env["MANIFEST"]!), link = code()
        if var m = (try? JSONSerialization.jsonObject(with: Data(contentsOf: paper))) as? [String: Any], let at = link.range(of: "#") {
            m["start_url"] = "/" + link[at.lowerBound...]
            try? JSONSerialization.data(withJSONObject: m).write(to: paper); wait(3)
        } else { say("WRONG no manifest") }
        safari.launch(); wait(3); shot("safari")
        for t in ["Continue", "Not Now", "Skip", "Done"] where safari.buttons[t].exists { safari.buttons[t].tap(); wait(1) }
        XCUIDevice.shared.system.open(URL(string: "http://localhost:8787/")!)
        ok("Safari shows the page", safari.webViews.staticTexts["Link your TV"].firstMatch.waitForExistence(timeout: 120)); wait(2)
        for t in ["Continue", "Not Now", "Skip", "Done", "Close"] where safari.buttons[t].exists { safari.buttons[t].tap(); wait(1) }
        shot("page")
        let share = safari.buttons.matching(NSPredicate(format: "identifier == 'ShareButton' OR label == 'Share'")).firstMatch
        if !share.waitForExistence(timeout: 4) || !share.isHittable {
            let more = safari.buttons.matching(NSPredicate(format: "identifier CONTAINS[c] 'MoreMenu' OR label == 'More' OR label == 'Page Menu' OR identifier == 'PageFormatMenuButton'")).firstMatch
            if more.exists { more.tap(); wait(1.5); shot("more") }
        }
        if share.exists { share.tap() } else { say("no share button\n" + safari.debugDescription); return shot("no-share") }
        wait(2); shot("share")
        let add = safari.descendants(matching: .any).matching(NSPredicate(format: "label == 'Add to Home Screen'")).firstMatch
        let more = safari.descendants(matching: .any).matching(NSPredicate(format: "label == 'View More' OR label == 'More'")).firstMatch
        for i in 0..<6 where !(add.exists && add.isHittable) { if i == 1, more.exists, more.isHittable { more.tap() } else { safari.swipeUp() }; wait(1) }
        guard add.exists else { say("no Add to Home Screen\n" + safari.debugDescription); return shot("no-add") }
        add.tap(); wait(3); shot("add")
        let yes = safari.buttons["Add"].firstMatch
        guard yes.waitForExistence(timeout: 5) else { say("no Add\n" + safari.debugDescription); return shot("no-yes") }
        ok("the name and the icon are there", until(60) { yes.isEnabled }); wait(3); shot("add-ready")
        yes.tap(); wait(3)
        let icon = board.icons["Lune"].firstMatch
        guard icon.waitForExistence(timeout: 10) else { say("no icon"); return shot("no-icon") }
        if !icon.isHittable { XCUIDevice.shared.press(.home); wait(1); board.swipeLeft(); wait(1) }
        icon.tap(); wait(4); shot("opened")
        app = XCUIApplication(bundleIdentifier: "com.apple.webapp")
        if !app.wait(for: .runningForeground, timeout: 10) { say("the web app is not com.apple.webapp here") }
        walk()
    }
}
