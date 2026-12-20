import AppKit
import CoreGraphics
import ApplicationServices
func refuse(_ s:String)->Never{fputs(s+"\n",stderr);exit(2)}
let argv=CommandLine.arguments
let lock=NSHomeDirectory()+"/ForthTap-QE-Lab/catalog/Verification-QA.lrcat.lock"
func can(_ app:NSRunningApplication)->Bool{
 let flags:CGEventFlags=[.maskCommand,.maskShift,.maskControl,.maskAlternate,.maskSecondaryFn]
 return FileManager.default.fileExists(atPath:lock) && CGDisplayBounds(CGMainDisplayID()).size==CGSize(width:1280,height:800) &&
 app.bundleIdentifier=="com.adobe.LightroomClassicCC7" &&
 NSWorkspace.shared.frontmostApplication?.processIdentifier==app.processIdentifier &&
 WindowGate.inspect(app,verbose:false) && CGPreflightPostEventAccess() && AXIsProcessTrusted() &&
 CGEventSource.flagsState(.combinedSessionState).intersection(flags).isEmpty &&
 !CGEventSource.keyState(.combinedSessionState,key:53) &&
 !CGEventSource.buttonState(.combinedSessionState,button:.left) &&
 !CGEventSource.buttonState(.combinedSessionState,button:.right)
}
guard argv.count==2,let n=Int32(argv[1]),[-11].contains(n),
 let a=NSWorkspace.shared.frontmostApplication,can(a),
 let source=CGEventSource(stateID:.hidSystemState),
 let m=CGEvent(mouseEventSource:source,mouseType:.mouseMoved,mouseCursorPosition:CGPoint(x:1244,y:410),mouseButton:.left),
 let e=CGEvent(scrollWheelEvent2Source:source,units:.pixel,wheelCount:1,wheel1:n,wheel2:0,wheel3:0)
else{refuse("unguarded or disallowed untimed scroll")}
m.post(tap:.cghidEventTap);Thread.sleep(forTimeInterval:0.060)
guard can(a) else{refuse("wrong window before scroll")}
e.setIntegerValueField(.scrollWheelEventIsContinuous,value:1); e.setIntegerValueField(.scrollWheelEventDeltaAxis1,value:0); e.setIntegerValueField(.scrollWheelEventPointDeltaAxis1,value:Int64(n)); e.setDoubleValueField(.scrollWheelEventFixedPtDeltaAxis1,value:Double(n));
e.location=CGPoint(x:1244,y:410); e.post(tap:.cghidEventTap);Thread.sleep(forTimeInterval:0.43)
guard can(a) else{refuse("wrong window after scroll")}
print("One untimed scroll: \(n)")
