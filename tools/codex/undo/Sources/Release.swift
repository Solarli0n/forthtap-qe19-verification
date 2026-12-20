// Time is monotonic milliseconds after a single key up. Never post cleanup input.
struct Sample {
    let at:Double
    var sessionCommand=false
    var unsafe:String?=nil
}
enum Verdict:Equatable {case pending, clean, blocked(String)}
struct ReleaseCheck {
    private var last:Double=0
    private var firstNeutral:Double?
    mutating func consume(_ s:Sample)->Verdict {
        if let reason=s.unsafe {return .blocked(reason)}
        guard s.at.isFinite, s.at>=100, s.at>=last else {return .blocked("clock")}
        guard s.at<450 else {return .blocked("deadline")}
        last=s.at
        if s.sessionCommand {
            return firstNeutral==nil ? .pending : .blocked("command-returned")
        }
        if let first=firstNeutral {return s.at-first >= 25 ? .clean : .pending}
        firstNeutral=s.at
        return .pending
    }
}
