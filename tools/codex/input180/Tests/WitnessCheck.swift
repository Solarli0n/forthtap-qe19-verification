import Foundation
@main struct WitnessCheck {
    static func main() throws {
        let root=NSHomeDirectory()+"/ForthTap-QE-Lab/"
        let binary="/ForthTap.app/Contents/MacOS/ForthTap"
        let target=root+"build/local"+binary
        let old=root+"old-build/local"+binary
        var checks=0
        for path in [target,old,"/Applications"+binary] {
            for stamp in [99,100,105,110,111] {
                let accept = path==target && (100...110).contains(stamp)
                func event(_ brush:Bool) throws -> Data {
                    return try JSONSerialization.data(withJSONObject:["category":brush ? "BrushPress":"CursorHold",
                    "subsystem":brush ? "com.forthtap.app":"com.forthtap.exposurescrublab",
                    "processImagePath":path,"machTimestamp":stamp,
                    "eventMessage":brush ? "mode=size press=claimed pending=false":"cursor hold engaging -> holding test"])
                }
                var h=HoldState(),b=BrushState()
                try h.read(event(false),since:100,until:110)
                try b.read(event(true),since:100,until:110)
                guard h.engaged==accept && (b.claimed && b.armed)==accept else {
                    print("Mismatch at timestamp",stamp,"expected:",accept,"observed:",h.engaged,b.armed);exit(1)
                }
                checks+=2
            }
        }
        print("Witness checks:",checks)
    }
}
