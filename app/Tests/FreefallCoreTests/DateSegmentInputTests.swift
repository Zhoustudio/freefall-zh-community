import Testing
@testable import FreefallCore

@Suite struct DateSegmentInputTests {
    @Test func acceptsNumericDateSegmentsOnly() {
        #expect(DateSegmentInput.value("2027") == 2027)
        #expect(DateSegmentInput.value("01") == 1)
        #expect(DateSegmentInput.value("12") == 12)
        for rejected in ["0", "-1", "+1", "1.0", " 1", "1\n", "10000", "二", "１２", "2027-01-12", ""] {
            #expect(DateSegmentInput.value(rejected) == nil)
        }
    }
    @Test func requiresFiniteActualRange() {
        #expect(DateSegmentInput.inRange(1, minimum: 1, maximum: 12))
        #expect(!DateSegmentInput.inRange(13, minimum: 1, maximum: 12))
        #expect(!DateSegmentInput.inRange(0, minimum: nil, maximum: nil))
        #expect(!DateSegmentInput.inRange(1, minimum: .nan, maximum: nil))
        #expect(!DateSegmentInput.inRange(1, minimum: nil, maximum: .infinity))
    }
    @Test func rejectsInvalidCalendarSegmentsEvenWhenAXBoundsAreMissing() {
        #expect(!DateSegmentInput.calendarAllowed(13, part: .month, peers: [.year: 2027, .day: 12]))
        #expect(!DateSegmentInput.calendarAllowed(0, part: .day, peers: [.year: 2027, .month: 1]))
        #expect(!DateSegmentInput.calendarAllowed(29, part: .day, peers: [.year: 2027, .month: 2]))
        #expect(DateSegmentInput.calendarAllowed(29, part: .day, peers: [.year: 2028, .month: 2]))
        #expect(!DateSegmentInput.calendarAllowed(29, part: .day, peers: [.year: 0, .month: 2]))
        #expect(!DateSegmentInput.calendarAllowed(31, part: .day, peers: [.year: 2027, .month: 0]))
        #expect(!DateSegmentInput.calendarAllowed(31, part: .day, peers: [.year: 2027, .month: 4]))
        #expect(DateSegmentInput.calendarAllowed(31, part: .day, peers: [.year: 2027, .month: 1]))
        #expect(!DateSegmentInput.calendarPathAllowed(current: 1, target: 3, part: .month, peers: [.year: 2027, .day: 31]))
        #expect(!DateSegmentInput.calendarPathAllowed(current: 2028, target: 2029, part: .year, peers: [.month: 2, .day: 29]))
        #expect(DateSegmentInput.calendarPathAllowed(current: 0, target: 2027, part: .year, peers: [.month: 0, .day: 0]))
        #expect(DateSegmentInput.Part(label: "month") == .month)
        #expect(DateSegmentInput.Part(label: "月份未知") == nil)
    }
    @Test func invalidInterveningCalendarDatePostsNoEvents() {
        var events = 0
        let result = DateSegmentAdjustment.run(current: 1, target: 3, minimum: nil, maximum: nil,
            allowed: { true }, read: { 1 }, press: { _ in events += 1; return true }, wait: {},
            validStep: { DateSegmentInput.calendarAllowed($0, part: .month, peers: [.year: 2027, .day: 31]) })
        #expect(result == .invalid)
        #expect(events == 0)
    }
}
