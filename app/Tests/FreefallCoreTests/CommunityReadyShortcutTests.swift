import Foundation
import Testing
@testable import FreefallCore

@Suite struct ReadyShortcutTests {
    @Test func readyShortcutDefaultsAndExplicitDisable() throws {
        let old = Data(#"{"memoryEnabled":true}"#.utf8)
        let decoded = try JSONDecoder().decode(CompanionSettings.self, from: old)
        #expect(decoded.ready == Shortcut.defaultReady)
        var settings = decoded
        settings.ready = nil
        #expect(try JSONDecoder().decode(CompanionSettings.self, from: JSONEncoder().encode(settings)).ready == nil)
        settings.ready = settings.talk
        #expect(try JSONDecoder().decode(CompanionSettings.self, from: JSONEncoder().encode(settings)).ready == nil)
        #expect(ShortcutRules.allowed(Shortcut.defaultReady, others: [Shortcut.defaultTalk, Shortcut.defaultOpen]))
    }
}
