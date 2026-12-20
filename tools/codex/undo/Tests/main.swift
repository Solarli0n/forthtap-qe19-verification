import Foundation
var tested = 0
func test(_ samples:[Sample], _ expected: Verdict) {
    var probe=ReleaseCheck()
    var last:Verdict = .pending
    for s in samples {
        if last != .pending { break }
        last=probe.consume(s)
    }
    guard last==expected else {print("FAIL",tested+1,last,expected);exit(1)}
    tested+=1
}
let first=Sample(at:100), next=Sample(at:130), done=Sample(at:160)
let lag=Sample(at:100,sessionCommand:true)
test([first,next],.clean)
test([lag,next,done],.clean)
test([first],.pending)
test([lag,Sample(at:450,sessionCommand:true)],.blocked("deadline"))
test([first,Sample(at:130,sessionCommand:true),done],.blocked("command-returned"))
test([first,Sample(at:110)],.pending)
test([first,Sample(at:451)],.blocked("deadline"))
test([first,Sample(at:95)],.blocked("clock"))
for reason in ["wrong-context","button","HID-command","escape","session-key","permission","lock","modifier","focus"] {
    test([lag,Sample(at:125,unsafe:reason),done,Sample(at:200)],.blocked(reason))
}
test([first,Sample(at:130,unsafe:"button")],.blocked("button"))
print("Release tests passed:",tested)
