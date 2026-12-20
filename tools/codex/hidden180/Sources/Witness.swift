import AppKit

enum Fault:Error {
    case holdUnavailable, holdLost, brushDeclined, brushUnavailable, brushEnded, missingKey, tagMutation
}

// No stored log lines. The stream is restricted to this app's hold transitions.
// A transition must postdate the current press (both bounds in continuous ticks).
struct HoldState {
    var engaged=false, lost=false
    mutating func read(_ record:Data, since:UInt64, until:UInt64) {
        guard let r=try? JSONSerialization.jsonObject(with:record) as? [String:Any],
            r["category"] as? String=="CursorHold",
            r["subsystem"] as? String=="com.forthtap.exposurescrublab",
            r["processImagePath"] as? String==NSHomeDirectory()+"/ForthTap-QE-Lab/build/local/ForthTap.app/Contents/MacOS/ForthTap",
            let stamp=r["machTimestamp"] as? UInt64,stamp>=since,stamp<=until,
            let msg=r["eventMessage"] as? String,msg.hasPrefix("cursor hold ") else{return}
        if msg.hasPrefix("cursor hold engaging -> holding ") && !engaged {engaged=true}
        else {lost=true}
    }
}
struct BrushState {
    var claimed=false, armed=false, declined=false, ended=false
    var stage="brush-no-claim"
    mutating func read(_ record:Data,since:UInt64,until:UInt64) {
        guard let r=try? JSONSerialization.jsonObject(with:record) as? [String:Any],
            r["category"] as? String=="BrushPress",
            r["subsystem"] as? String=="com.forthtap.app",
            r["processImagePath"] as? String==NSHomeDirectory()+"/ForthTap-QE-Lab/build/local/ForthTap.app/Contents/MacOS/ForthTap",
            let stamp=r["machTimestamp"] as? UInt64,stamp>=since,stamp<=until,
            let msg=r["eventMessage"] as? String,msg.hasPrefix("mode=size ") else{return}
        if msg.hasPrefix("mode=size press=declined") {
            declined=true;stage=msg.contains("cachedMs=-1") ? "brush-declined-no-cache":"brush-declined"
        } else if msg.hasPrefix("mode=size press=claimed ") {
            claimed=true
            armed=msg.split(separator:" ").contains("pending=false")
            stage=armed ? "brush-claimed-ready":"brush-claimed-pending"
        } else if msg=="mode=size press=armed" && claimed {
            armed=true;stage="brush-armed"
        } else if msg.hasPrefix("mode=size finish=") {
            ended=true;stage="brush-ended"
        } else if msg.hasPrefix("mode=size scan=miss") && !claimed && !declined {stage="brush-scan-miss"}
    }
}
final class HoldWitness {
    // The local log stream's machTimestamp includes sleep. Never compare it
    // with absolute time or relax the bounds to compensate for clock skew.
    static func tick()->UInt64 { mach_continuous_time() }
    let proc=Process(), pipe=Pipe()
    private var bytes=Data(), state=HoldState()
    var since=UInt64.max
    private(set) var brush=BrushState()
    private var isBrush=false
    func start(brush:Bool) throws {
        isBrush=brush
        proc.executableURL=URL(fileURLWithPath:"/usr/bin/log")
        proc.arguments=["stream","--style","ndjson","--predicate",
            brush ? "process == 'ForthTap' AND subsystem == 'com.forthtap.app' AND category == 'BrushPress'" :
            "process == 'ForthTap' AND subsystem == 'com.forthtap.exposurescrublab' AND category == 'CursorHold'"]
        proc.standardOutput=pipe
        proc.standardError=FileHandle.nullDevice
        let fd=pipe.fileHandleForReading.fileDescriptor
        guard fcntl(fd,F_SETFL,O_NONBLOCK)==0 else {throw Fault.holdUnavailable}
        try proc.run()
    }
    func stop() {
        if proc.isRunning {proc.terminate()}
        try? pipe.fileHandleForReading.close()
    }
    func engaged() throws -> Bool {
        guard proc.isRunning else {throw Fault.holdUnavailable}
        var buf=[UInt8](repeating:0,count:8192)
        while true {
            let n=Darwin.read(pipe.fileHandleForReading.fileDescriptor,&buf,8192)
            if n<0 && errno==EAGAIN {break}
            guard n>0,bytes.count+n<=65536 else {throw Fault.holdUnavailable}
            bytes.append(contentsOf:buf.prefix(n))
        }
        while let i=bytes.firstIndex(of:10) {
            if isBrush {brush.read(Data(bytes[..<i]),since:since,until:Self.tick())}
            else {state.read(Data(bytes[..<i]),since:since,until:Self.tick())}
            bytes.removeSubrange(...i)
        }
        if isBrush {
            if brush.declined {throw Fault.brushDeclined}
            if brush.ended {throw Fault.brushEnded}
            return brush.claimed && brush.armed
        }
        guard !state.lost else {throw Fault.holdLost}
        return state.engaged
    }
}
