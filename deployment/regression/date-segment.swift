import Foundation
import FreefallCore
let accepted = ["2027":2027,"01":1,"12":12]
let rejected = ["0","-1","+1","1.0"," 1","1\n","10000","二","１２","2027-01-12",""]
for (s,v) in accepted { precondition(DateSegmentInput.value(s)==v) }
for s in rejected { precondition(DateSegmentInput.value(s)==nil) }
precondition(DateSegmentInput.inRange(1,minimum:1,maximum:12))
precondition(!DateSegmentInput.inRange(13,minimum:1,maximum:12))
precondition(!DateSegmentInput.inRange(0,minimum:nil,maximum:nil))
precondition(!DateSegmentInput.inRange(1,minimum:.nan,maximum:nil))
precondition(!DateSegmentInput.inRange(1,minimum:nil,maximum:.infinity))
print("Date segment constraints:", accepted.count+rejected.count+5, "/",accepted.count+rejected.count+5,"passed")
