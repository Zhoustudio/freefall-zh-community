import Foundation
import Testing
@testable import FreefallApp
import FreefallCore

@MainActor @Test func communityMemoryEnabledWhenEmptyAndExplicitlyCleared() throws {
    let dir = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
    defer { try? FileManager.default.removeItem(at: dir) }
    let memory = MemoryStore(directory: dir)
    let suite = "ai.freefall.tests.zh040.memory." + UUID().uuidString
    let store = UserDefaults(suiteName: suite)!
    defer { store.removePersistentDomain(forName: suite) }
    let state = AppState(store: store, memory: memory)
    state.companion.memoryEnabled = true
    #expect(state.memoryContext == "Memory enabled; no saved items.")
    memory.record(task: "synthetic library lookup")
    #expect(state.memoryContext.contains("synthetic library lookup"))
    state.clearMemory()
    #expect(state.memoryContext == "Memory enabled; no saved items.")
    state.companion.memoryEnabled = false
    #expect(state.memoryContext.isEmpty)
}
