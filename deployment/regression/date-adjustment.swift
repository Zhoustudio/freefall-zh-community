import Foundation

typealias A = DateSegmentAdjustment
var tests = 0
func check(_ name: String, _ assertion: @autoclosure () -> Bool) {
    precondition(assertion(), "FAIL: \(name)")
    tests += 1
    print("PASS \(name)")
}
final class Fixture {
    var value: Int?
    var peersOK = true
    var focused = true
    var alive = true
    var continued = true
    var sends: [A.Direction] = []
    var waitCount = 0
    var whenPress: ((Fixture, A.Direction) -> Bool)?
    var whenWait: ((Fixture) -> Void)?
    var seed = 2026
    init(_ value: Int?) { self.value = value }
    func go(_ target: Int, min: Double? = nil, max: Double? = nil) -> A.Result {
        A.run(current: value ?? -1, target: target, minimum: min, maximum: max,
              allowed: { self.peersOK && self.focused && self.alive && self.continued },
              read: { self.value },
              press: { d in
                  self.sends.append(d)
                  if let f = self.whenPress { return f(self, d) }
                  if self.value == 0 { self.value = self.seed }
                  else if let v = self.value { self.value = v + (d == .up ? 1 : -1) }
                  return true
              }, wait: { self.waitCount += 1; self.whenWait?(self) })
    }
}
var f = Fixture(2026)
check("2026->2027 exact one Up", f.go(2027) == .reached && f.sends == [.up])
f = Fixture(12)
check("12->1 exact eleven Down", f.go(1,min:1,max:12) == .reached && f.sends == Array(repeating:.down,count:11))
f = Fixture(22)
check("22->12 exact ten Down", f.go(12,min:1,max:31) == .reached && f.sends.count == 10)
f = Fixture(0)
check("blank year initializes then moves to requested value", f.go(2027) == .reached && f.sends == [.up,.up])
f = Fixture(0); f.seed = 1
check("blank month seeds one", f.go(1,min:1,max:12) == .reached && f.sends == [.up])
f = Fixture(0); f.seed = 1
check("blank day 0->1->19", f.go(19,min:1,max:31) == .reached && f.sends.count == 19)
f = Fixture(2027)
check("already equal no input", f.go(2027) == .reached && f.sends.isEmpty)
f = Fixture(1)
check("out of range month rejected", f.go(13,min:1,max:12) == .invalid && f.sends.isEmpty)
f = Fixture(1)
check("invalid target zero", f.go(0) == .invalid && f.sends.isEmpty)
f = Fixture(-1)
check("missing or malformed baseline", f.go(2) == .invalid && f.sends.isEmpty)
f = Fixture(1)
check("NaN bounds denied", f.go(2,min:.nan) == .invalid && f.sends.isEmpty)
f = Fixture(1)
check("far year refused before input", f.go(1000) == .invalid && f.sends.isEmpty)
f = Fixture(2026); f.focused=false
check("focus missing, no input", f.go(2027) == .blocked && f.sends.isEmpty)
f = Fixture(2026); f.alive=false
check("target gone, no input", f.go(2027) == .blocked && f.sends.isEmpty)
f = Fixture(2026); f.peersOK=false
check("changed adjacent field, no input", f.go(2027) == .blocked && f.sends.isEmpty)
f = Fixture(1); f.continued=false
check("cancel before start, no input", f.go(3) == .blocked && f.sends.isEmpty)
f = Fixture(1); f.whenPress={ q,_ in q.value=2; q.continued=false;return true }
check("cancel during first step, no second input", f.go(3) == .blocked && f.sends.count==1)
f = Fixture(1); f.whenPress={q,_ in q.value=2;q.focused=false;return true}
check("focus drift stops before second input", f.go(3) == .blocked && f.sends.count==1)
f = Fixture(1); f.whenPress={q,_ in q.value=2;q.peersOK=false;return true}
check("collateral change stops before further input", f.go(3) == .blocked && f.sends.count==1)
f = Fixture(1); f.whenPress={_,_ in false}
check("failed input never retried", f.go(3) == .refused && f.sends.count==1)
f = Fixture(1); f.whenPress={_,_ in true}
check("no mutation after event, no retry", f.go(3) == .noProgress && f.sends.count==1)
f = Fixture(1); f.whenPress={q,_ in q.value=3;return true}
check("unexpected two-unit jump refused even if target", f.go(3) == .unexpectedValue && f.sends.count==1)
f = Fixture(1); f.whenPress={q,_ in q.value=nil;return true}
check("disappearing value stops", f.go(3) == .unexpectedValue && f.sends.count==1)
f = Fixture(1); f.whenPress={_,_ in true};f.whenWait={q in q.value=2}
check("delayed readback accepts one event, no duplicate", f.go(2) == .reached && f.sends.count==1)
f = Fixture(0); f.whenPress={_,_ in true}
check("blank initialization fails closed when unchanged", f.go(2) == .noProgress && f.sends.count==1)
f = Fixture(0); f.seed=2026
check("blank seed too far stops after one known initialization", f.go(1900) == .invalid && f.sends.count==1)
f = Fixture(12); f.whenPress={q,_ in q.value=1;return true}
check("wraparound rejected", f.go(11,min:1,max:12) == .unexpectedValue && f.sends.count==1)
print("DATE-ADJUSTMENT \(tests)/\(tests) PASS")
