import AppKit
import CoreGraphics

// One timed sequence per invocation. Operator supplies absolute global screen points.
struct Route: Codable, Equatable {
    let center, start, end: [Double]
    let key: UInt16?
    let reveal: [Double]?
    let scroll: Int32?
    let crop: Bool?
}
struct Entry: Codable { let action:String; let seconds:Double; let x,y:Double; let dx,dy:Int64?
    var steps:Int?=nil, elapsed:Double?=nil, maxGap:Double?=nil, minGap:Double?=nil
    var hidDown:Bool?=nil, combinedDown:Bool?=nil, bridgeState:String?=nil
    var axSeconds:Double?=nil, checkSeconds:Double?=nil, bridgeSeconds:Double?=nil
    var checks:Int?=nil, actualPace:Double?=nil, tailMS:Int?=nil
    var requestPhase:String?=nil, requestTotal:Double?=nil
    var gateStarted:Double?=nil, preGateSeconds:Double?=nil, preGateAX:Double?=nil
    var requiredGates:Int?=nil, maxGateAge:Double?=nil, offsets:[Double]?=nil, completionOffsets:[Double]?=nil
    var distance:Double?=nil, nominalPace:Double?=nil, actualTailMS:Double?=nil
    var pointerX:Double?=nil,pointerY:Double?=nil
    var wallEpoch:Double?=nil, protocolID:String?=nil, synthetic:Bool?=nil
    var prepDelivery:MouseDelivery.Trace?=nil
}
enum Stop: Error {case staleGate, invalidRoute, wrongWindow, escapePressed, modifiers(UInt64), parkMismatch(CGPoint,CGPoint), missingPointer, inputFailure, sourceUnavailable}
let version="QE-Hidden-180-v1"
let source=CGEventSource(stateID:.hidSystemState)
let args=CommandLine.arguments
#if SHORT_WB_TAIL
let tailMS=0
#else
let tailMS=100
#endif
let witness=HoldWitness()
let tagBase=Int64.random(in:1..<(1<<38))<<14
var tagCount:Int64=0
let replay=args.count==2 && args[1]=="--pace-replay"
let offlinePace=replay || (args.count==2 && args[1]=="--pace-offline")
let speed=180.0
let spacing=16.0
var replayDelay=0.0
let rehearsal=offlinePace || (args.count==2 && args[1]=="--pace-check")
var approvedPID:pid_t?
var checkSeconds=0.0, checkCount=0, bridgeSeconds=0.0
let diagnostic=args.count==2 && args[1]=="--preflight"
let live=diagnostic || rehearsal || args.count==4 && args[1]=="--armed"
let lock=NSHomeDirectory()+"/ForthTap-QE-Lab/catalog/Verification-QA.lrcat.lock"
func check() throws {
    if replay {
        let start=now()
        waitForStep(start+replayDelay)
        checkSeconds+=now()-start;checkCount+=1
        return
    }
    if !live || offlinePace {return}
    let began=ProcessInfo.processInfo.systemUptime
    checkCount+=1
    defer {checkSeconds+=ProcessInfo.processInfo.systemUptime-began}
    let locked=FileManager.default.fileExists(atPath:lock)
    let postOK=CGPreflightPostEventAccess(), screenOK=CGPreflightScreenCaptureAccess(), axOK=AXIsProcessTrusted()
    let current=NSWorkspace.shared.frontmostApplication
    let isLR=current?.bundleIdentifier=="com.adobe.LightroomClassicCC7"
    if diagnostic {print("lock=\(locked) post=\(postOK) screen=\(screenOK) accessibility=\(axOK) foregroundLR=\(isLR)")}
    guard locked, postOK, screenOK, axOK, isLR, let app=current,
          WindowGate.inspect(app,verbose:diagnostic),
          NSWorkspace.shared.frontmostApplication?.processIdentifier==app.processIdentifier
    else {throw Stop.wrongWindow}
    if let approvedPID,approvedPID != app.processIdentifier {throw Stop.wrongWindow}
    approvedPID=app.processIdentifier
    if CGEventSource.keyState(.combinedSessionState,key:53) {throw Stop.escapePressed}
    let flags=CGEventSource.flagsState(.combinedSessionState).intersection([.maskCommand,.maskAlternate,.maskControl,.maskShift,.maskSecondaryFn])
    if !flags.isEmpty {throw Stop.modifiers(flags.rawValue)}
}
var entries=[Entry](), t0=0.0, simulated=0.0, pos=CGPoint.zero
var bridge:Bridge?
var keyStart=0.0, held:UInt16?
func now()->Double {live ? ProcessInfo.processInfo.systemUptime-t0 : simulated}
func wait(_ t:Double) {
    if !live {simulated+=max(0,t);return}
    if t<=0 {return}
    var tb=mach_timebase_info_data_t(); mach_timebase_info(&tb)
    let target=mach_absolute_time()+UInt64(t*1e9*Double(tb.denom)/Double(tb.numer))
    mach_wait_until(target)
}
var prepared:MouseDelivery.Trace?
var heldAnchor:CGPoint?
var origin=CGPoint.zero
var sentX:Int64=0, sentY:Int64=0
// Fixed deadlines per guard interval. Never emit a burst to make up a late check.
func waitForStep(_ target:Double) {
    if !live {wait(target-now());return}
    // Bound timer coalescing at long intervals without moving the deadline.
    while target-now()>0.003 {wait((target-now())*0.65)}
    while target-now()>0.00045 {wait(0.00015)}
    while now()<target {}
}
func mark(_ label:String, dx:Int64?=nil, dy:Int64?=nil){
    entries.append(Entry(action:label,seconds:now(),x:pos.x,y:pos.y,dx:dx,dy:dy))
}
func sample(_ name:String,_ state:String?=nil) {
    mark(name)
    let i=entries.count-1
    entries[i].bridgeState=state
    if live,let held {
        if let p=CGEvent(source:nil)?.location {entries[i].pointerX=p.x;entries[i].pointerY=p.y}
        entries[i].hidDown=CGEventSource.keyState(.hidSystemState,key:held)
        entries[i].combinedDown=CGEventSource.keyState(.combinedSessionState,key:held)
    }
}
func observeMotion() throws {
    guard live,held != nil else{return}
    let sampled=ProcessInfo.processInfo.systemUptime
    defer {bridgeSeconds+=ProcessInfo.processInfo.systemUptime-sampled}
    let choosing=held==12 && bridge?.captured==nil
    let state=try bridge?.state(since:keyStart,at:Date().timeIntervalSince1970,choosing:choosing)
    if state=="ineligible" {throw BridgeIssue.contextChanged}
    sample("motion-state",held==6 ? witness.brush.stage:state)
    requestSample()
}
func requestSample(){
    if let (phase,total)=bridge?.finalRequest(since:keyStart,at:Date().timeIntervalSince1970) {
        entries[entries.count-1].requestPhase=phase
        entries[entries.count-1].requestTotal=total
    }
}
func requireGesture()throws {
    guard live && !offlinePace else{return}
    guard let approvedPID,let app=NSWorkspace.shared.frontmostApplication,
        app.processIdentifier==approvedPID,app.bundleIdentifier=="com.adobe.LightroomClassicCC7",
        FileManager.default.fileExists(atPath:lock) else {throw Stop.wrongWindow}
    if CGEventSource.keyState(.combinedSessionState,key:53) {throw Stop.escapePressed}
    let flags=CGEventSource.flagsState(.combinedSessionState).intersection([.maskCommand,.maskAlternate,.maskControl,.maskShift,.maskSecondaryFn])
    if !flags.isEmpty {throw Stop.modifiers(flags.rawValue)}
    guard let held else{return}
    guard CGEventSource.keyState(.hidSystemState,key:held) else {throw Fault.missingKey}
    if held==13 || held==6 {
        guard try witness.engaged() else {throw Fault.holdLost}
    }
}
// Quantize cumulative travel from the parked origin. Subtract the integer
// displacement already emitted so fractional steps survive segment boundaries.
func motion(_ kind:CGEventType, to target:CGPoint, deadline:Double, checked:Double) throws -> (Double,Double,Double) {
    // A held Quick Edit owns the fixed pointer; only relative deltas describe motion.
    // Keep absolute position fixed for mouseMoved, not for native pointer or slider motion.
    let point = held != nil && kind == .mouseMoved ? (heldAnchor ?? origin) : target
    guard let event=CGEvent(mouseEventSource:source,mouseType:kind,mouseCursorPosition:point,mouseButton:.left) else {throw Stop.inputFailure}
    let x=Int64((target.x-origin.x).rounded()), y=Int64((target.y-origin.y).rounded())
    event.setIntegerValueField(.mouseEventDeltaX,value:x-sentX)
    event.setIntegerValueField(.mouseEventDeltaY,value:y-sentY)
    let dx=event.getIntegerValueField(.mouseEventDeltaX)
    let dy=event.getIntegerValueField(.mouseEventDeltaY)
    guard dx==x-sentX && dy==y-sentY else {throw Stop.inputFailure}
    tagCount+=1
    event.setIntegerValueField(.eventSourceUserData,value:tagBase+tagCount)
    guard event.getDoubleValueField(.mouseEventDeltaX)==Double(dx),
          event.getDoubleValueField(.mouseEventDeltaY)==Double(dy),
          event.getIntegerValueField(.eventSourceUserData)==tagBase+tagCount,
          tagBase+tagCount != 0x46544B455953 else {throw Fault.tagMutation}
    event.flags=[]
    // Check PID, lock, input safety and readiness right before the deadline.
    // The full synchronous gate has already completed. Do not post after a stall.
    waitForStep(deadline-0.008)
    try requireGesture()
    waitForStep(deadline-0.001)
    if live && !offlinePace {
        guard let approvedPID,
              NSWorkspace.shared.frontmostApplication?.processIdentifier==approvedPID,
              FileManager.default.fileExists(atPath:lock) else {throw Stop.wrongWindow}
        if CGEventSource.keyState(.combinedSessionState,key:53) {throw Stop.escapePressed}
        let flags=CGEventSource.flagsState(.combinedSessionState).intersection([.maskCommand,.maskAlternate,.maskControl,.maskShift,.maskSecondaryFn])
        if !flags.isEmpty {throw Stop.modifiers(flags.rawValue)}
        if let held, !CGEventSource.keyState(.hidSystemState,key:held) {throw Fault.missingKey}
    }
    waitForStep(deadline)
    let age=now()-checked
    guard age<=0.100 else {throw Stop.staleGate}
    pos=target
    let dispatched=now()
    if live {
        event.timestamp=DispatchTime.now().uptimeNanoseconds
        try post(event)
    } else {
        mark(kind == .mouseMoved ? "moveStep" : "dragStep",dx:dx,dy:dy)
    }
    sentX+=dx;sentY+=dy
    return (age,dispatched,now())
}
func post(_ e:CGEvent?) throws {
    guard let e else {throw Stop.inputFailure}
    e.flags=[]
    if live && !rehearsal { e.post(tap:.cghidEventTap) }
}
func mouse(_ kind:CGEventType) throws {try post(CGEvent(mouseEventSource:source,mouseType:kind,mouseCursorPosition:pos,mouseButton:.left))}
func key(_ k:UInt16,_ down:Bool)throws {try post(CGEvent(keyboardEventSource:source,virtualKey:k,keyDown:down));mark(down ? "down-\(k)" : "up-\(k)")}
func move(_ b:CGPoint,_ drag:Bool=false)throws {
    let a=pos, distance=hypot(a.x-b.x,a.y-b.y)
    if distance==0{return}
    let duration=distance/speed, n=max(2,Int(ceil(distance/spacing)))
    let interval=duration/Double(n)
    let gates=distance<=spacing ? 1:n
    let ax0=WindowGate.axSeconds,check0=checkSeconds,n0=checkCount,bridge0=bridgeSeconds
    // First gate belongs to the workflow. No pointer command until it returns.
    let gateStart=now()
    try check()
    var checked=now()
    let pre=checked-gateStart,preAX=WindowGate.axSeconds-ax0
    mark(drag ? "drag" : "move")
    let started=entries.last!.seconds
    var last=started, steps=0, maxGap=0.0, minGap=Double.infinity
    var offsets=[Double](), completions=[Double](), maxAge=0.0
    defer {
        mark(steps==n ? "arrive":"partial",dx:sentX,dy:sentY)
        let i=entries.count-1
        entries[i].distance=distance;entries[i].nominalPace=speed
        entries[i].gateStarted=gateStart;entries[i].preGateSeconds=pre;entries[i].preGateAX=preAX
        entries[i].requiredGates=gates;entries[i].maxGateAge=maxAge;entries[i].offsets=offsets;entries[i].completionOffsets=completions
        entries[i].axSeconds=WindowGate.axSeconds-ax0
        entries[i].checks=checkCount-n0
        entries[i].checkSeconds=checkSeconds-check0
        entries[i].bridgeSeconds=bridgeSeconds-bridge0
        if steps==n && last>started {entries[i].actualPace=distance/(last-started)}
        entries[i].steps=steps;entries[i].elapsed=last-started
        entries[i].maxGap=maxGap;entries[i].minGap=steps>0 ? minGap:nil
    }
    for j in 1...n {
        if j>1 && gates>1 {
            // Same full window guard and same motion deadline. Run that guard
            // late in the existing interval, not immediately after a posted
            // event when Lightroom may still be applying the previous input.
            if live { waitForStep(max(last, last+interval-0.058)) }
            try check();checked=now()
        }
        if j==1 || gates>1 {try observeMotion()}
        let q=Double(j)/Double(n)
        let target=CGPoint(x:a.x+(b.x-a.x)*q,y:a.y+(b.y-a.y)*q)
        // Deadline relative to the ACTUAL previous completion. No catch-up.
        let (age,posted,completed)=try motion(drag ? .leftMouseDragged:.mouseMoved,to:target,deadline:last+interval,checked:checked)
        offsets.append(posted-started);completions.append(completed-started);maxAge=max(maxAge,age)
        minGap=min(minGap,posted-last);maxGap=max(maxGap,posted-last)
        last=posted;steps+=1
    }
}
func click(_ dest:CGPoint?)throws {
    try check(); try mouse(.leftMouseDown);mark("press")
    defer {try? mouse(.leftMouseUp);mark("release")}
    wait(0.055)
    if let dest {try move(dest,true);try waitForRelease()}
}
func tapCrop()throws {try check();try key(15,true);wait(0.055);try key(15,false)}
// Prescribed diagnostic interval. No value reads, feedback or extra moves.
func waitForRelease()throws {
    let last=entries.count-1, deadline=entries[last].seconds+0.100
    if tailMS==0 {
        // Last motion just ran full/late window guards; require focus/key now.
        // The unchanged full post-release window check still runs in run().
        try requireGesture()
        entries[last].actualTailMS=(now()-entries[last].seconds)*1000
        return
    }
    try check()
    wait(deadline-now())
    try requireGesture()
    requestSample()
    entries[last].actualTailMS=(now()-entries[last].seconds)*1000
}
func epoch()->Double { live ? Date().timeIntervalSince1970 : 100+now() }

func awaitBridge(choosing:Bool, since:Double, deadline:Double, minimum:Double) throws {
    let desired=choosing ? "axis-armed":"active"
    if !live && bridge==nil {wait(max(0,minimum-now()));sample("simulated-ready",desired);return}
    var lastGate = -1.0, prior="", witnessed=false
    while now()<deadline {
        if now()-lastGate>=0.09 {try check();lastGate=now()}
        guard let state=try bridge?.state(since:since,at:epoch(),choosing:choosing) else {throw BridgeIssue.missingBaseline}
        if state != prior {sample("bridge",state);prior=state}
        if held==13 && !witnessed {
            witnessed=try witness.engaged()
            if witnessed {mark("hold-confirmed")}
        }
        if state==desired && now()>=minimum && now()<deadline && (held != 13 || witnessed) {
            if held==13 {
                try check();try requireGesture()
                guard now()<deadline,try bridge?.state(since:since,at:epoch(),choosing:false)=="active" else {throw BridgeIssue.timeout("not-active-at-motion")}
                guard let p=CGEvent(source:nil)?.location else {throw Stop.missingPointer}
                guard hypot(p.x-origin.x,p.y-origin.y)<2 else {throw Stop.parkMismatch(origin,p)}
            }
            sample(choosing ? "axis-ready":"bridge-ready",state);return
        }
        wait(!live && state==desired ? max(0,minimum-now()) : 0.010)
    }
    if held==13 && !witnessed {throw Fault.holdUnavailable}
    throw BridgeIssue.timeout(prior)
}

func quick(_ k:UInt16,to b:CGPoint,axis:String?)throws {
    if live {
        guard let p=CGEvent(source:nil)?.location else{throw Stop.missingPointer}
        guard hypot(p.x-origin.x,p.y-origin.y)<2 else{throw Stop.parkMismatch(origin,p)}
        heldAnchor=p
    }
    keyStart=epoch();witness.since=HoldWitness.tick()
    try key(k,true);held=k
    entries[entries.count-1].wallEpoch=keyStart
    let down=now()
    do {
        if k==6 {
            if live {
                var stage="", lastGate = -1.0, ready=false
                while now()-down<1.30 {
                    if now()-lastGate>=0.09 {try check();lastGate=now()}
                    let armed:Bool
                    do {armed=try witness.engaged()} catch {
                        sample("brush-state",witness.brush.stage);throw error
                    }
                    if stage != witness.brush.stage {stage=witness.brush.stage;sample("brush-state",stage)}
                    if armed && now()-down>=0.48 && now()-down<1.30 {
                        ready=true;sample("brush-ready",stage);break
                    }
                    wait(0.010)
                }
                if !ready {throw Fault.brushUnavailable}
            } else {wait(0.48);sample("simulated-ready","brush")}
        } else if let axis {
            try awaitBridge(choosing:true,since:keyStart,deadline:down+1.30,minimum:down+0.48)
            let lead=axis=="temperature" ? CGPoint(x:pos.x+4,y:pos.y) : CGPoint(x:pos.x,y:pos.y-4)
            let axisStart=epoch()
            mark("select-"+axis)
            try move(lead)
            try awaitBridge(choosing:false,since:axisStart,deadline:now()+1.30,minimum:now())
        } else {
            try awaitBridge(choosing:false,since:keyStart,deadline:down+1.30,minimum:down+0.48)
        }
        if live && k==13 {
            sample("before-motion-intent");requestSample()
            if let t=entries.last?.requestTotal,abs(t)>0.00001 { throw Stop.invalidRoute }
        }
        try move(b)
        try waitForRelease()
    } catch {
        try? key(k,false);held=nil
        throw error
    }
    try key(k,false);held=nil
}
func run(_ r:Route)throws {
    func point(_ a:[Double])throws->CGPoint{
        guard a.count==2,a.allSatisfy({$0.isFinite && abs($0)<10000}) else {throw Stop.invalidRoute}
        let p=CGPoint(x:a[0],y:a[1])
        if live && (p.y < 75 || !CGDisplayBounds(CGMainDisplayID()).insetBy(dx:4,dy:28).contains(p)){throw Stop.invalidRoute}
        return p
    }
    pos=try point(r.center)
    let a=try point(r.start), b=try point(r.end), reveal=try r.reveal.map(point)
    guard a != b, abs(Int(r.scroll ?? 0))<=50, hypot(a.x-b.x,a.y-b.y)<=900 else {throw Stop.invalidRoute}
    if let k=r.key {
        guard [6,7,12,13].contains(k),pos==a,reveal==nil,r.scroll==nil,r.crop != true else {throw Stop.invalidRoute}
    }
    var axis:String?
    if r.key==12 {
        if a.y==b.y && b.x-a.x>4 {axis="temperature"}
        else if a.x==b.x && a.y-b.y>4 {axis="tint"}
        else {throw Stop.invalidRoute}
    }
    try check()
    defer {if live && (r.key==13 || r.key==6) {witness.stop()}}
    if live {
        guard CGDisplayBounds(CGMainDisplayID()).size==CGSize(width:1280,height:800) else {throw Stop.invalidRoute}
        if r.key==13 || r.key==6 {try witness.start(brush:r.key==6);try check()}
        // Position without posting a mouseMoved event before W. A delayed park
        // event otherwise can get attributed to the subsequent measured gesture.
        var parked:CGPoint?
        var lastPosition=pos
        // Retry only untimed parking, never a measured user gesture.
        for _ in 0..<3 {
            guard CGWarpMouseCursorPosition(pos) == .success else {throw Stop.inputFailure}
            wait(0.25);try check()
            guard let reading=CGEvent(source:nil)?.location else{throw Stop.missingPointer}
            lastPosition=reading
            if hypot(reading.x-pos.x,reading.y-pos.y)<2 { parked=reading;break }
        }
        guard let p=parked else {throw Stop.parkMismatch(pos,lastPosition)}
        do {
            // Consume a cursor-position resynchronisation while no shortcut is held.
            // Wait for this exact zero-relative-motion event to be observed.
            let prep=MouseDelivery()
            prep.open(base:tagBase,clock:{ ProcessInfo.processInfo.systemUptime })
            defer {prep.close()}
            guard prep.running,let e=CGEvent(mouseEventSource:source,mouseType:.mouseMoved,mouseCursorPosition:p,mouseButton:.left) else{throw Stop.inputFailure}
            tagCount+=1
            e.setIntegerValueField(.eventSourceUserData,value:tagBase+tagCount)
            e.setIntegerValueField(.mouseEventDeltaX,value:0); e.setIntegerValueField(.mouseEventDeltaY,value:0)
            prep.beforePost(e); try post(e)
            let limit=ProcessInfo.processInfo.systemUptime+0.35
            while prep.trace.observed.isEmpty && ProcessInfo.processInfo.systemUptime<limit {prep.drain();wait(0.005)}
            guard prep.trace.observed.count==1 && !prep.trace.disabled,let landed=prep.trace.observed.first,landed.dx==0,landed.dy==0 else {throw Stop.inputFailure}
            wait(0.24);prep.drain();prepared=prep.trace;try check()
        }
        if let k=r.key,k != 6 {
            bridge=try Bridge(key:k,axis:axis,mask:args[3]=="Q5",at:Date().timeIntervalSince1970)
        }
    }
    if !live,let axis { bridge=try simulatedWB(axis:axis) }
    origin=pos;sentX=0;sentY=0
    let axStart=WindowGate.axSeconds,checkStart=checkSeconds,countStart=checkCount
    t0=ProcessInfo.processInfo.systemUptime;mark("start")
    entries[0].prepDelivery=prepared;entries[0].tailMS=tailMS;entries[0].protocolID=version;entries[0].synthetic = !live
    if let k=r.key {
        try quick(k,to:b,axis:axis)
    } else {
        if r.crop==true {try tapCrop();wait(0.48)}
        if let reveal {try move(reveal);try click(nil);wait(0.25)}
        if let lines=r.scroll {
            let gutter=CGPoint(x:1244,y:410)
            try move(gutter);try check()
            if live {
                guard let p=CGEvent(source:nil)?.location,hypot(p.x-gutter.x,p.y-gutter.y)<2 else {throw Stop.wrongWindow}
            }
            guard let wheel=CGEvent(scrollWheelEvent2Source:source,units:.line,wheelCount:1,wheel1:lines,wheel2:0,wheel3:0) else {throw Stop.inputFailure}
            wheel.location=gutter
            try post(wheel);mark("scroll");wait(0.30);try check()
        }
        try move(a)
        if live, let lines=r.scroll {
            try check()
            guard let pid=approvedPID else {throw Stop.wrongWindow}
            let app=AXUIElementCreateApplication(pid)
            var field:AXUIElement?,role:CFTypeRef?,value:CFTypeRef?
            guard AXUIElementCopyElementAtPosition(app,lines==50 ? 1218:1213,lines==50 ? 260:389.5,&field) == .success,let field,
                  AXUIElementCopyAttributeValue(field,"AXRole" as CFString,&role) == .success,role as? String=="AXTextField",
                  AXUIElementCopyAttributeValue(field,"AXValue" as CFString,&value) == .success,let str=value as? String,
                  Double(str.replacingOccurrences(of:",",with:".")) == (lines==50 ? 20.0:0.0) else {throw Stop.wrongWindow}
            mark("baseline-field")
        }
        try click(b)
        if r.crop==true {wait(0.15);try tapCrop()}
    }
    mark("end")
    if let i=entries.lastIndex(where:{$0.action=="arrive"}),i+1<entries.count {
        entries[i].actualTailMS=(entries[i+1].seconds-entries[i].seconds)*1000
    }
    let last=entries.count-1
    entries[last].axSeconds=WindowGate.axSeconds-axStart
    entries[last].checkSeconds=checkSeconds-checkStart
    entries[last].checks=checkCount-countStart
    try check()
    if live, bridge != nil {
        // Leave the completed input interval unchanged while the event tap drains.
        wait(0.08)
        requestSample()
    }
}
do {
    guard source != nil else {throw Stop.sourceUnavailable}
    if diagnostic {try check();print("QE-Hidden-180-v1 preflight passed. No input sent.");exit(0)}
    if rehearsal {
        try check()
        t0=ProcessInfo.processInfo.systemUptime
        // Match live warm-up from the untimed parked cursor. post() is disabled here.
        try mouse(.mouseMoved)
        mark(replay ? "replay-no-post" : (offlinePace ? "offline-no-guard-no-post":"checked-no-post"))
        // Replay uses per-distance historical MEANS, never hidden live input.
        for (distance,meanMS) in [(5,31.45),(60,99.35/3),(445,612.73/18),(2,34.1),(11,44.21)] {
            if replay {replayDelay=meanMS/1000}
            pos=CGPoint(x:629,y:330);origin=pos;sentX=0;sentY=0
            try move(CGPoint(x:629+Double(distance),y:330),distance<=5)
        }
        try check()
        print(String(decoding:try JSONEncoder().encode(entries),as:UTF8.self))
        exit(0)
    }
    guard (args.count==3 && args[1]=="--simulate") ||
        (args.count==4 && args[1]=="--armed" && ["Q1","Q2","Q3","Q4","Q5","Q6"].contains(args[3])) else {throw Stop.invalidRoute}
    let payload=try Data(contentsOf:URL(fileURLWithPath:args[2]))
    let route=try JSONDecoder().decode(Route.self,from:payload)
    guard let object=try JSONSerialization.jsonObject(with:payload) as? [String:Any],
          Set(object.keys).isSubset(of:["center","start","end","key","reveal","scroll","crop"]),
          !object.values.contains(where:{$0 is NSNull}),
          permittedRoutes.contains(where:{ item in
              item.1 == route && (!live || item.0 == args[3])
          }) else {throw Stop.invalidRoute}
    if live {
        let q=args[3]
        guard route.center==((q=="Q5" || q=="Q6") ? [448,330]:[629,330]),
              route.end.count==2,route.start.count==2 else {throw Stop.invalidRoute}
        if let k=route.key {
            let keys:[String:UInt16]=["Q1":13,"Q2":12,"Q3":12,"Q4":7,"Q5":13,"Q6":6]
            let x=route.end[0]-route.center[0],y=route.end[1]-route.center[1]
            guard k==keys[q], q=="Q4" ? (x==0 && y>0) : (q=="Q3" ? x==0 && y < -4 : x>0 && y==0) else {throw Stop.invalidRoute}
        } else if (route.crop==true) != (q=="Q4") {throw Stop.invalidRoute}
    }
    try run(route)
    print(String(decoding:try JSONEncoder().encode(entries),as:UTF8.self))
} catch {
    if !entries.isEmpty,let data=try? JSONEncoder().encode(entries) {
        FileHandle.standardOutput.write(data)
    }
    fputs("QEInput stopped: \(error)\n",stderr);exit(2)}

// A synthetic lease changes only once the real simulation loop has emitted
// four points. The very same awaitBridge and state parser run in both modes.
func simulatedWB(axis:String)throws->Bridge {
    let gen=UUID().uuidString,id=UUID().uuidString
    return try Bridge(key:12,axis:axis,mask:false,at:100,fixture:{name in
        let travel=axis=="temperature" ? sentX : -sentY
        let chosen=travel>=4
        let t=String(epoch())
        switch name {
        case "generation": return gen
        case "status-a":
            let phase=chosen ? "active":"ready"
            return ["v4",t,gen,phase,chosen ? id:"-","11","0.00","wb","1","12","eligible","global",""].joined(separator:"\n")
        case "axis":return ["v1",gen,t,chosen ? axis:"undecided",""].joined(separator:"\n")
        case "request","request-tint":
            guard chosen,name==(axis=="temperature" ? "request":"request-tint") else {return ""}
            return ["v1",gen,id,t,"move","2","0","11",""].joined(separator:"\n")
        default:return ""
        }
    })
}
