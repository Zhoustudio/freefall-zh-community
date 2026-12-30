import Foundation

/// Deliberately narrow numeric input for an explicitly identified date segment.
/// The caller must enforce app/PID, date ancestor, security, mode and AX freshness.
public enum DateSegmentInput {
    public static func value(_ text: String) -> Int? {
        guard (1...4).contains(text.utf8.count),
              text.utf8.allSatisfy({ (48...57).contains($0) }),
              let number = Int(text), (1...9999).contains(number) else { return nil }
        return number
    }
    public enum Part: Hashable {
        case year, month, day
        public init?(label: String) {
            switch label.trimmingCharacters(in: .whitespacesAndNewlines).lowercased() {
            case "year", "年": self = .year
            case "month", "月": self = .month
            case "day", "日": self = .day
            default: return nil
            }
        }
    }

    /// WebKit can omit AXMin/Max for date segments. Check calendar semantics
    /// before any AX mutation or key. Unknown siblings are explicitly blank;
    /// without a known month, only days 1...28 are safe.
    public static func calendarAllowed(_ value: Int, part: Part, peers: [Part: Int]) -> Bool {
        guard peers.count == 2, peers[part] == nil, (1...9999).contains(value) else { return false }
        var date = peers
        date[part] = value
        guard let y = date[.year], let m = date[.month], let d = date[.day],
              (0...9999).contains(y), (0...12).contains(m), (0...31).contains(d) else { return false }
        let leap = y > 0 && y % 4 == 0 && (y % 100 != 0 || y % 400 == 0)
        let maxDay: Int
        switch m {
        case 0: maxDay = 28
        case 2: maxDay = leap ? 29 : 28
        case 4, 6, 9, 11: maxDay = 30
        default: maxDay = 31
        }
        return d <= maxDay
    }

    public static func calendarPathAllowed(current: Int, target: Int, part: Part, peers: [Part: Int]) -> Bool {
        guard calendarAllowed(target, part: part, peers: peers) else { return false }
        if current == 0 {
            // The date control chooses the initial native seed. If it could
            // invalidate a known date, require the day to be set safely first.
            if (part == .month || part == .year), (peers[.day] ?? 0) > 28 { return false }
            return true
        }
        guard (1...9999).contains(current) else { return false }
        return (min(current, target)...max(current, target)).allSatisfy { calendarAllowed($0, part: part, peers: peers) }
    }

    public static func inRange(_ value: Int, minimum: Double?, maximum: Double?) -> Bool {
        if let minimum, (!minimum.isFinite || Double(value) < minimum) { return false }
        if let maximum, (!maximum.isFinite || Double(value) > maximum) { return false }
        return (1...9999).contains(value)
    }
}

/// A bounded, read-back checked keyboard adjustment for *one* date segment.
/// The caller owns the visible target, exact focus, siblings, safety gate,
/// and cancellation checks. A zero current segment is an explicit blank
/// (Safari's raw stepper value), not a real date even if its parent shows today.
public enum DateSegmentAdjustment {
    public enum Direction: String { case up, down }
    public enum Result: String, Equatable {
        case reached, blocked, invalid, refused, noProgress, unexpectedValue
    }

    public static let maxSteps = 31

    /// Exactly one event at a time. A blank segment is initialized by a single
    /// native Up, then read back and validated before any bounded adjustment.
    /// No retry of an event reporting no change or unexpected side effects.
    public static func run(current initial: Int, target: Int, minimum: Double?, maximum: Double?,
                           allowed: () -> Bool, read: () -> Int?, press: (Direction) -> Bool,
                           wait: () -> Void, validStep: (Int) -> Bool = { _ in true }) -> Result {
        func valid(_ x: Int) -> Bool {
            DateSegmentInput.inRange(x, minimum: minimum, maximum: maximum) && validStep(x)
        }
        guard valid(target), initial == 0 || valid(initial) else { return .invalid }
        guard allowed(), read() == initial else { return .blocked }
        var current = initial
        if current == target { return .reached }
        if current == 0 {
            guard allowed(), read() == 0 else { return .blocked }
            guard press(.up) else { return .refused }
            var seed: Int?
            for _ in 0..<4 {
                guard allowed() else { return .blocked }
                guard let value = read() else { return .unexpectedValue }
                if value != 0 { seed = value; break }
                wait()
            }
            guard let seed else { return .noProgress }
            guard valid(seed) else { return .unexpectedValue }
            current = seed
        }
        guard abs(target - current) <= maxSteps,
              (min(current, target)...max(current, target)).allSatisfy(valid) else { return .invalid }
        while current != target {
            let direction: Direction = target > current ? .up : .down
            let expected = current + (direction == .up ? 1 : -1)
            guard valid(expected), allowed(), read() == current else { return .blocked }
            guard press(direction) else { return .refused }
            var advanced = false
            for _ in 0..<4 {
                guard allowed() else { return .blocked }
                guard let actual = read() else { return .unexpectedValue }
                if actual == expected { advanced = true; break }
                if actual != current { return .unexpectedValue }
                wait()
            }
            guard advanced else { return .noProgress }
            current = expected
        }
        return allowed() && read() == target ? .reached : .blocked
    }
}
