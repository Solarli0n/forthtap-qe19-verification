import AppKit

struct WindowGate {
    // All invocations are serial. Only accumulate the AX part, after the CG query.
    static var axSeconds=0.0
    static let title = "Verification-QA.lrcat - Adobe Photoshop Lightroom Classic - Develop"
    static func permits(titles: [String], main: String, focused: String, same: Bool,
                        modal: Bool, sheet: Bool, standard: Bool) -> Bool {
        let named = titles.filter { !$0.trimmingCharacters(in:.whitespacesAndNewlines).isEmpty }
        return named.first == title && named.filter({$0 == title}).count == 1 &&
            main == title && focused == title && same && !modal && !sheet && standard
    }
    // Exclude only the observed Lightroom-owned header accessory. All input is below 75 pt;
    // all other window titles keep their order and the full AX dialog/sheet gate still applies.
    static func isHeaderAccessory(_ name:String,_ box:CGRect,_ main:CGRect) -> Bool {
        name == "Window" && box == CGRect(x:main.minX+6,y:main.minY+6,width:66,height:20)
            && box.maxY < 75
    }
    static func inspect(_ app:NSRunningApplication, verbose:Bool) -> Bool {
        let root = AXUIElementCreateApplication(app.processIdentifier)
        func attrs(_ e: AXUIElement, _ keys: [String]) -> [CFTypeRef]? {
            var values: CFArray?
            guard AXUIElementCopyMultipleAttributeValues(e, keys as CFArray, AXCopyMultipleAttributeOptions(rawValue: 0), &values) == .success,
                  let all = values as? [CFTypeRef], all.count == keys.count else { return nil }
            return all
        }
        func window(_ obj: CFTypeRef) -> AXUIElement? {
            guard CFGetTypeID(obj) == AXUIElementGetTypeID() else { return nil }
            return (obj as! AXUIElement)
        }
        guard let list=CGWindowListCopyWindowInfo([.optionOnScreenOnly,.excludeDesktopElements],0) as? [[String:Any]] else{return false}
        let layers = list.filter { ($0[kCGWindowOwnerPID as String] as? NSNumber)?.int32Value == app.processIdentifier && ($0[kCGWindowLayer as String] as? Int) == 0 }
        func bounds(_ w: [String:Any]) -> CGRect? {
            guard let raw = w[kCGWindowBounds as String] as? [String:Double],
                  let x=raw["X"], let y=raw["Y"], let width=raw["Width"], let height=raw["Height"] else { return nil }
            return CGRect(x:x,y:y,width:width,height:height)
        }
        let mains = layers.filter { $0[kCGWindowName as String] as? String == title }
        let mainBounds = mains.count == 1 ? bounds(mains[0]) : nil
        let titles = layers.compactMap { w -> String? in
            let name = w[kCGWindowName as String] as? String ?? ""
            if let box = bounds(w), let mainBounds, isHeaderAccessory(name, box, mainBounds) { return nil }
            return name
        }
        if verbose {
            for w in list where (w[kCGWindowOwnerPID as String] as? NSNumber)?.int32Value == app.processIdentifier && (w[kCGWindowLayer as String] as? Int) == 0 {
                let name = w[kCGWindowName as String] as? String ?? ""
                print("CG window name=\(name.debugDescription) bounds=\(w[kCGWindowBounds as String] ?? "-")")
            }
        }
        if verbose {print("CG layer0=\(titles.count) expectedTitleMatches=\(titles.filter{$0==title}.count)")}
        let axStart=ProcessInfo.processInfo.systemUptime
        defer { axSeconds += ProcessInfo.processInfo.systemUptime - axStart }
        guard let pair = attrs(root, ["AXMainWindow", "AXFocusedWindow"]),
              let main = window(pair[0]), let focus = window(pair[1]), CFEqual(main, focus),
              let windowValues = attrs(focus, ["AXTitle", "AXModal", "AXSubrole", "AXChildren", "AXDocument", "AXURL"]),
              let m = windowValues[0] as? String, let children = windowValues[3] as? [AXUIElement] else {
            if verbose { print("AX main/focused identity, title or children unavailable") }
            return false
        }
        let expected = URL(fileURLWithPath:NSHomeDirectory()+"/ForthTap-QE-Lab/catalog/Verification-QA.lrcat").standardizedFileURL
        func catalogURL(_ value: CFTypeRef?) -> URL? {
            guard let value else { return nil }
            if let url=value as? URL { return url }
            if let string=value as? String { return string.hasPrefix("/") ? URL(fileURLWithPath:string) : URL(string:string) }
            return nil
        }
        var actual = catalogURL(windowValues[4]) ?? catalogURL(windowValues[5])
        if actual == nil {
            var raw: CFTypeRef?
            if AXUIElementCopyAttributeValue(focus, "AXDocument" as CFString, &raw) == .success { actual = catalogURL(raw) }
        }
        guard let actual, actual.isFileURL, actual.standardizedFileURL == expected else {
            if verbose { print("AX catalog URL check failed; response type \(CFGetTypeID(windowValues[4])); decoded=\(actual != nil)") }
            return false
        }
        let same = true, f = m
        let modal = windowValues[1] as? Bool ?? false
        let standard = (windowValues[2] as? String) == "AXStandardWindow"
        var sheet = false
        for child in children {
            guard let state = attrs(child, ["AXRole", "AXModal"]), let role = state[0] as? String else { return false }
            if ["AXSheet", "AXDialog"].contains(role) || (state[1] as? Bool) == true {
                sheet = true
                break
            }
        }
        if verbose {print("AX mainMatches=\(m==title) focusMatches=\(f==title) same=\(same) modal=\(modal) sheet=\(sheet) standard=\(standard)")}
        return permits(titles:titles,main:m,focused:f,same:same,modal:modal,sheet:sheet,standard:standard)
    }
}
