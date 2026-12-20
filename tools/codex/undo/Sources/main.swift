import AppKit
import CoreGraphics
import CryptoKit

func fail(_ reason:String)->Never { fputs("blocked: "+reason+"\n",stderr); exit(2) }
let args=CommandLine.arguments
let targetHash="16144205e6495674823f8e4ac7b44df33f69f896700b18ce07a1f64fac55995a"
guard args.count==2, args[1].hasPrefix("/"), URL(fileURLWithPath:args[1]).lastPathComponent=="QEInput",
      let data=try? Data(contentsOf:URL(fileURLWithPath:args[1])),
      SHA256.hash(data:data).map({String(format:"%02x",$0)}).joined()==targetHash
else {fail("expected signed-off QE-Night-180-v1 absolute binary path")}
let catalog=NSHomeDirectory()+"/ForthTap-QE-Lab/catalog/Verification-QA.lrcat"
let lock=catalog+".lock"
let ws=NSWorkspace.shared
guard let app=ws.frontmostApplication, app.bundleIdentifier=="com.adobe.LightroomClassicCC7" else {fail("foreground")}
let pid=app.processIdentifier
func context()->String? {
    guard FileManager.default.fileExists(atPath:catalog),FileManager.default.fileExists(atPath:lock) else {return "lock"}
    guard CGPreflightPostEventAccess(), CGPreflightScreenCaptureAccess(), AXIsProcessTrusted() else {return "permission"}
    guard ws.frontmostApplication?.processIdentifier==pid, !app.isTerminated else {return "foreground"}
    guard WindowGate.inspect(app,verbose:false) else {return "window/catalog"}
    guard ws.frontmostApplication?.processIdentifier==pid,FileManager.default.fileExists(atPath:lock) else {return "focus/lock"}
    return nil
}
func input()->(String?,Bool) {
    for s:CGEventSourceStateID in [.hidSystemState,.combinedSessionState] {
        let label=s == .hidSystemState ? "HID" : "session"
        for k:CGKeyCode in [53,54,55,56,57,58,59,60,61,62,63,6] {
            if CGEventSource.keyState(s,key:k) {return ("\(label)-key-\(k)",false)}
        }
        if CGEventSource.buttonState(s,button:.left) || CGEventSource.buttonState(s,button:.right) || CGEventSource.buttonState(s,button:.center) {return (label+"-button",false)}
        let f=CGEventSource.flagsState(s)
        if !f.intersection([.maskShift,.maskControl,.maskAlternate,.maskSecondaryFn]).isEmpty {return (label+"-modifier",false)}
        if f.contains(.maskCommand) {
            if s == .hidSystemState {return ("HID-command",false)}
            return (nil,true)
        }
    }
    return (nil,false)
}
func requireNeutral(){
    if let err=context() {fail(err)}
    let (problem,cmd)=input()
    if let problem {fail(problem)}
    if cmd {fail("session-command")}
}
requireNeutral()
let gate=Process()
gate.executableURL=URL(fileURLWithPath:args[1])
gate.arguments=["--preflight"]
gate.standardOutput=FileHandle.nullDevice
gate.standardError=FileHandle.nullDevice
do {try gate.run();gate.waitUntilExit()} catch {fail("preflight could not start")}
guard gate.terminationStatus==0 else {fail("preflight refused")}
guard let source=CGEventSource(stateID:.hidSystemState),
      let down=CGEvent(keyboardEventSource:source,virtualKey:6,keyDown:true),
      let up=CGEvent(keyboardEventSource:source,virtualKey:6,keyDown:false) else {fail("input construction")}
down.flags=[.maskCommand]; up.flags=[]
requireNeutral()
down.post(tap:.cghidEventTap)
Thread.sleep(forTimeInterval:0.03)
up.post(tap:.cghidEventTap)
let released=ProcessInfo.processInfo.systemUptime
func elapsed()->Double {(ProcessInfo.processInfo.systemUptime-released)*1000}
print("one key pair posted, delivery unverified")
Thread.sleep(forTimeInterval:0.100)
var probe=ReleaseCheck()
while true {
    let problem=context()
    let (unsafe,cmd)=input()
    let s=Sample(at:elapsed(), sessionCommand:cmd,unsafe:problem ?? unsafe)
    let decision=probe.consume(s)
    print(String(format:"%.3f ms",s.at),cmd ? "session-command":"session-command-clear", decision)
    switch decision {
        case .clean: exit(0)
        case .blocked(let reason):fail(reason)
        case .pending:Thread.sleep(forTimeInterval:0.025)
    }
}
