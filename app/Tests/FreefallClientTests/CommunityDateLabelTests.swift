import Testing
@testable import FreefallClient

@Test func dateSegmentLabelsDistinguishDepartureAndReturn() {
    #expect(AXSearch.dateSegmentTitle(title: "day", label: "", dateTitle: "Departure", dateLabel: "") == "Departure — day")
    #expect(AXSearch.dateSegmentTitle(title: "", label: "日", dateTitle: "", dateLabel: "返程") == "返程 — 日")
    #expect(AXSearch.dateSegmentTitle(title: "month", label: "", dateTitle: "", dateLabel: "") == "month")
}
