import Foundation

// Read-only snapshots. Never send a bridge command, and never steer by a
// measured develop value. The observer remains the independent outcome check.
struct ScrubSample {
    let stamp:Double, generation:String, phase:String, nonce:String, owner:String
    let catalog:String, eligibility:String, scope:String, sequence:Int
    init?(_ text:String) {
        let v=text.components(separatedBy:"\n")
        guard v.count==13, v[12].isEmpty,v[0]=="v4",let t=Double(v[1]),t.isFinite,
              UUID(uuidString:v[2]) != nil, let seq=Int(v[8]), seq>=0 else{return nil}
        stamp=t; generation=v[2];phase=v[3];nonce=v[4];owner=v[5]
        catalog=v[9];eligibility=v[10];scope=v[11];sequence=seq
    }
}
enum BridgeIssue:Error {
    case priorSession, contextChanged, axisMismatch, sessionChanged
    case timeout(String), missingBaseline
}
struct Bridge {
    let path:URL
    let axis:String?
    let scope:String
    let crop:Bool
    let generation:String, owner:String, catalog:String
    let old:Set<String>
    let read:(String)->String
    var captured:String?
    var lastState="pending"

    static func folder(_ key:UInt16)->URL {
        let dir = key==12 ? "ForthTapWhiteBalanceScrub" : key==7 ? "ForthTapCropScrub" : "ForthTapExposureScrubLab"
        return FileManager.default.homeDirectoryForCurrentUser
            .appendingPathComponent("Library/Application Support/Adobe/Lightroom").appendingPathComponent(dir)
    }
    static func samples(_ read:(String)->String)->[ScrubSample] {
        ["status-a","status-b"].compactMap { ScrubSample(read($0)) }.sorted{$0.stamp>$1.stamp}
    }
    init(key:UInt16,axis:String?,mask:Bool,at:Double,fixture:((String)->String)?=nil)throws {
        let folder=Self.folder(key)
        path=folder
        let reader:(String)->String = fixture ?? { name in
            (try? String(contentsOf:folder.appendingPathComponent(name),encoding:.utf8)) ?? ""
        }
        read=reader; self.axis=axis;crop=key==7;scope=mask ? "mask":"global"
        let list=Self.samples(reader)
        guard let s=list.first,at-s.stamp <= 0.45,s.stamp<=at+0.1,
              s.phase=="ready" || s.phase=="active" || s.phase=="paused",
              s.scope==scope,s.eligibility=="eligible",
              UInt64(s.owner) != nil, UInt64(s.catalog) != nil,
              reader("generation").trimmingCharacters(in:.whitespacesAndNewlines)==s.generation
        else {throw BridgeIssue.missingBaseline}
        guard s.phase=="ready",s.nonce=="-" else {throw BridgeIssue.priorSession}
        generation=s.generation;owner=s.owner;catalog=s.catalog
        old=Set(list.map{$0.nonce})
    }

    // Only the latest complete slot may authorize movement. A fresh active
    // slot is insufficient until the app has acknowledged it with "move".
    mutating func state(since:Double,at:Double,choosing:Bool)throws->String {
        func fresh(_ t:Double)->Bool {t.isFinite && t>=since && t<=at+0.01 && at-t<=0.45}
        guard let s=Self.samples(read).first,fresh(s.stamp) else{return "waiting-status"}
        guard s.generation==generation,read("generation").trimmingCharacters(in:.whitespacesAndNewlines)==generation,
              s.catalog==catalog else {throw BridgeIssue.contextChanged}
        guard s.eligibility=="eligible" else{return "ineligible"}
        guard s.owner==owner,s.scope==scope else {throw BridgeIssue.contextChanged}
        if let axis {
            let a=read("axis").components(separatedBy:"\n")
            guard a.count==5,a[0]=="v1",a[1]==generation,let t=Double(a[2]),fresh(t) else{return "waiting-axis"}
            if choosing {
                guard a[3]=="undecided",s.phase=="ready",s.nonce=="-" else {throw BridgeIssue.axisMismatch}
                return "axis-armed"
            }
            if a[3]=="undecided" {return "waiting-choice"}
            guard a[3]==axis else {throw BridgeIssue.axisMismatch}
        }
        guard s.phase=="active", UUID(uuidString:s.nonce) != nil,!old.contains(s.nonce) else{return "phase-"+s.phase}
        if let captured, captured != s.nonce {throw BridgeIssue.sessionChanged}
        captured=s.nonce
        let r=read(axis=="tint" ? "request-tint":"request").components(separatedBy:"\n")
        guard r.count==(crop ? 12:9),r.last=="",r[0]==(crop ? "crop1":"v1"),
              r[1]==generation,r[2]==s.nonce,r[crop ? 10:7]==owner,
              let t=Double(r[3]),fresh(t),let seq=Int(r[5]),seq>=s.sequence
        else{return "waiting-request"}
        return r[4]=="move" ? "active" : "request-"+r[4]
    }
}

extension Bridge {
    // Diagnostic only, sampled after key release and after the timing boundary.
    // The latest command is an app-side cumulative request, never proof of application.
    func finalRequest(since:Double,at:Double)->(String,Double)? {
        let v=read(axis=="tint" ? "request-tint":"request").components(separatedBy:"\n")
        guard let captured,v.count==(crop ? 12:9),v[0]==(crop ? "crop1":"v1"),
              v[1]==generation, v[2]==captured, v[crop ? 10:7]==owner,
              let t=Double(v[3]),t>=since,t<=at+0.01,at-t<=0.45,
              ["move","stop","end","pause"].contains(v[4]),let total=Double(v[6]),total.isFinite
        else{return nil}
        return (v[4],total)
    }
}
