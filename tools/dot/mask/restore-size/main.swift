import AppKit
import ApplicationServices
import CoreGraphics

func stop(_ s:String)->Never {fputs(s+"\n",stderr);exit(2)}
let argv=CommandLine.arguments
guard (argv.count==2 || argv.count==3), ["Q5","Q6"].contains(argv[1]) else {stop("usage: MaskField Q5|Q6 [allowed baseline]")}
let q=argv[1]
let p=q=="Q5" ? CGPoint(x:1213,y:389.5) : CGPoint(x:1218,y:260)
let lock=NSHomeDirectory()+"/ForthTap-QE-Lab/catalog/Verification-QA.lrcat.lock"
func front()->NSRunningApplication?{
 guard FileManager.default.fileExists(atPath:lock), let a=NSWorkspace.shared.frontmostApplication,a.bundleIdentifier=="com.adobe.LightroomClassicCC7",CGDisplayBounds(CGMainDisplayID()).size==CGSize(width:1280,height:800) else {return nil}
 return a
}
func val(_ e:AXUIElement,_ k:String)->CFTypeRef? {
 var v:CFTypeRef?; return AXUIElementCopyAttributeValue(e,k as CFString,&v) == .success ? v : nil
}
func at(_ a:NSRunningApplication)->AXUIElement?{
 let app=AXUIElementCreateApplication(a.processIdentifier)
 var e:AXUIElement?
 guard AXUIElementCopyElementAtPosition(app,Float(p.x),Float(p.y),&e) == .success, let e,
       val(e,"AXRole") as? String=="AXTextField" else{return nil}
 return e
}
guard let app=front(),WindowGate.inspect(app,verbose:false),let field=at(app),
      let old=val(field,"AXValue") as? String,
      Double(old.replacingOccurrences(of:",",with:".")) != nil else {stop("no verified visible numeric field")}
if argv.count==2 {print(old);exit(0)}
let v=argv[2]
guard (q=="Q5" ? ["0","0,44"] : ["2,7"]).contains(v),
      CGPreflightPostEventAccess(),let source=CGEventSource(stateID:.hidSystemState),
      !CGEventSource.keyState(.combinedSessionState,key:53),
      !CGEventSource.buttonState(.combinedSessionState,button:.left),
      !CGEventSource.buttonState(.combinedSessionState,button:.right),
      CGEventSource.flagsState(.combinedSessionState).intersection([.maskShift,.maskControl,.maskCommand,.maskAlternate]).isEmpty,
      front()?.processIdentifier==app.processIdentifier
else{stop("unsafe non-measured baseline")}
func mouse(_ t:CGEventType) {CGEvent(mouseEventSource:source,mouseType:t,mouseCursorPosition:p,mouseButton:.left)!.post(tap:.cghidEventTap)}
mouse(.mouseMoved); mouse(.leftMouseDown);Thread.sleep(forTimeInterval:0.065);mouse(.leftMouseUp);Thread.sleep(forTimeInterval:0.2)
let aa=AXUIElementCreateApplication(app.processIdentifier)
guard front()?.processIdentifier==app.processIdentifier else {stop("lost focus")}
let focused = val(aa, "AXFocusedUIElement").flatMap { CFGetTypeID($0) == AXUIElementGetTypeID() ? unsafeDowncast($0, to: AXUIElement.self) : nil }
var pid:pid_t = 0
let verifiedExact = focused.map { CFEqual(field, $0) } ?? false
let verifiedEditor = focused.map { f in
   AXUIElementGetPid(f, &pid) == .success && pid == app.processIdentifier &&
   (val(f,"AXRole") as? String) == "AXTextField" &&
   (val(f,"AXSelectedText") as? String) == old &&
   at(app).map { CFEqual(field,$0) || CFEqual(f,$0) } == true
} ?? false
let sameHotspot = at(app).map { e in
    CFEqual(field,e) && (val(e,"AXFocused") as? Bool) == true &&
    (val(e,"AXSelectedText") as? String) == old
} ?? false
guard verifiedExact || verifiedEditor || sameHotspot else {stop("correct field was not focused")}

func key(_ k:CGKeyCode,flags:CGEventFlags=[],utf16:[UInt16]=[]) {
 for down in [true,false] {let e=CGEvent(keyboardEventSource:source,virtualKey:k,keyDown:down)!; e.flags=flags
  if !utf16.isEmpty {utf16.withUnsafeBufferPointer{e.keyboardSetUnicodeString(stringLength:utf16.count,unicodeString:$0.baseAddress!)}}
  e.post(tap:.cghidEventTap);Thread.sleep(forTimeInterval:0.034)
 }
}
key(0,flags:[.maskCommand])
for c in v.utf16 { guard front()?.processIdentifier==app.processIdentifier else {stop("lost focus")}; key(0,utf16:[c]) }
guard front()?.processIdentifier==app.processIdentifier else{stop("lost focus")}
key(36);Thread.sleep(forTimeInterval:0.34)
guard let a=front(),a.processIdentifier==app.processIdentifier,WindowGate.inspect(a,verbose:false),let now=at(a).flatMap({val($0,"AXValue") as? String}),
 Double(now.replacingOccurrences(of:",",with:"."))==Double(v.replacingOccurrences(of:",",with:".")) else {stop("baseline changed unexpectedly or was not applied")}
print(now)
