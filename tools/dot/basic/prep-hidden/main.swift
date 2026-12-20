import AppKit
import CoreGraphics
import ApplicationServices
func refuse(_ s:String)->Never{fputs(s+"\n",stderr);exit(2)}
let argv=CommandLine.arguments
if argv==[argv[0],"--dry"] {print("Only Basic collapse at 1234,215; no events"); exit(0)}
guard argv==[argv[0],"--collapse-visible-only"] else {refuse("invalid mode")}
let lock=NSHomeDirectory()+"/ForthTap-QE-Lab/catalog/Verification-QA.lrcat.lock"
func can(_ app:NSRunningApplication)->Bool{
    let flags:CGEventFlags=[.maskCommand,.maskShift,.maskControl,.maskAlternate,.maskSecondaryFn]
    return FileManager.default.fileExists(atPath:lock) &&
      CGDisplayBounds(CGMainDisplayID()).size==CGSize(width:1280,height:800) &&
      app.bundleIdentifier=="com.adobe.LightroomClassicCC7" &&
      NSWorkspace.shared.frontmostApplication?.processIdentifier==app.processIdentifier &&
      WindowGate.inspect(app,verbose:false) && CGPreflightPostEventAccess() && AXIsProcessTrusted() &&
      CGEventSource.flagsState(.combinedSessionState).intersection(flags).isEmpty &&
      !CGEventSource.keyState(.combinedSessionState,key:53) &&
      !CGEventSource.buttonState(.combinedSessionState,button:.left) &&
      !CGEventSource.buttonState(.combinedSessionState,button:.right)
}
let p=CGPoint(x:1234,y:215)
guard let a=NSWorkspace.shared.frontmostApplication,can(a),
      let source=CGEventSource(stateID:.hidSystemState),
      let move=CGEvent(mouseEventSource:source,mouseType:.mouseMoved,mouseCursorPosition:p,mouseButton:.left),
      let down=CGEvent(mouseEventSource:source,mouseType:.leftMouseDown,mouseCursorPosition:p,mouseButton:.left),
      let up=CGEvent(mouseEventSource:source,mouseType:.leftMouseUp,mouseCursorPosition:p,mouseButton:.left)
else {refuse("stand not proven")}
move.post(tap:.cghidEventTap);Thread.sleep(forTimeInterval:0.060)
guard can(a) else {refuse("focus changed before setup click")}
down.post(tap:.cghidEventTap);Thread.sleep(forTimeInterval:0.060);up.post(tap:.cghidEventTap)
Thread.sleep(forTimeInterval:0.35)
guard can(a) else {refuse("unverified release or changed window")}
print("One Basic setup click outside timing; verify ROI and unchanged baseline.")
