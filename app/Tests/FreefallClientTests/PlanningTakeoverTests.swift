import Foundation
import Testing
@testable import FreefallClient
@testable import FreefallCore

@Suite struct PlanningTakeoverTests {
    @MainActor @Test func stopPendingPlanningBeforeTheFirstCommand() {
        var cfg = SessionConfig()
        cfg.mode = .drive
        cfg.driveConsent = true
        cfg.captureEnabled = false
        let session = ClientSession(config: cfg)
        session.handle(Envelope(type: EventType.labelUpdated, ts: 0, data: ["label": "Thinking"]))
        #expect(session.inFlight == nil && session.queue.isEmpty)
        session.userInput(.interrupt)
        #expect(session.connection.sentEvents == 1)
        session.userInput(.interrupt)
        #expect(session.connection.sentEvents == 1)
        session.handle(Envelope(type: EventType.labelUpdated, ts: 0, data: ["label": "Paused"]))
        session.handle(Envelope(type: EventType.labelUpdated, ts: 1, data: ["label": "Thinking"]))
        session.userInput(.interrupt)
        #expect(session.connection.sentEvents == 2)
    }

    @MainActor @Test func takeoverUsesTheExistingInputThresholdAndStopsLateCommands() {
        var config = SessionConfig()
        config.mode = .dryRun
        let s = ClientSession(config: config)
        let tap = UserInputTap(clock: s.clock)
        tap.agentBusy = { s.acceptsTakeover }
        tap.onDecision = { d, _ in s.userInput(d) }
        s.handle(Envelope(type: EventType.labelUpdated, ts: 0, data: ["label": "Thinking"]))
        #expect(s.acceptsTakeover)
        #expect(tap.handle(ObservedInput(kind: .keyDown, userData: Freefall.eventTag, time: 0)) == .ignore)
        for i in 0..<8 {
            tap.handle(ObservedInput(kind: .mouseMove, time: 0.01 * Double(i), x: 12 * Double(i), y: 0))
        }
        #expect(!s.acceptsTakeover && s.connection.sentEvents == 1)
        s.handle(Envelope(type: EventType.labelUpdated, ts: 1, data: ["label": "Working"]))
        s.handle(Envelope(type: EventType.commands, ts: 1,
                          data: ["cmds": [["cmd_id": "late", "line": "click 10 10", "mode": "dry-run"]]]))
        #expect(!s.acceptsTakeover && !s.busy && s.queue.isEmpty && s.connection.sentEvents == 1)
        s.handle(Envelope(type: EventType.labelUpdated, ts: 2, data: ["label": "Paused"]))
        #expect(!s.acceptsTakeover)
        s.handle(Envelope(type: EventType.labelUpdated, ts: 3, data: ["label": "Working"]))
        #expect(s.acceptsTakeover)
    }

    @MainActor @Test func typingDuringGuideBackgroundOrConfirmationDoesNotCancelTheTask() {
        for mode in InputMode.allCases {
            var config = SessionConfig()
            config.mode = mode
            let s = ClientSession(config: config)
            #expect(!s.acceptsTakeover)
            s.handle(Envelope(type: EventType.labelUpdated, ts: 0, data: ["label": "Thinking"]))
            #expect(s.acceptsTakeover == (mode == .dryRun || mode == .drive))
            s.handle(Envelope(type: EventType.labelUpdated, ts: 1, data: ["label": "Waiting for you"]))
            #expect(!s.acceptsTakeover)
            s.handle(Envelope(type: EventType.labelUpdated, ts: 2, data: ["label": "Listening"]))
            #expect(!s.acceptsTakeover)
        }
    }
}

@Suite struct CommunityReadyAfterStopTests {
    @MainActor func setup(owner: Bool = true) -> ClientSession {
        var cfg = SessionConfig()
        cfg.mode = .dryRun
        cfg.captureEnabled = false
        cfg.inputTap = false
        cfg.ownerToken = owner ? "synthetic-owner-token" : nil
        let s = ClientSession(config: cfg)
        var nonce: String?
        s.connection.sentTap = { env in
            if case .object(let o) = env.data, case .string(let n) = o["owner_nonce"] { nonce = n }
        }
        s.opened()
        var data: [String: JSONValue] = ["session": "s_test", "provider": "fake:demo"]
        if let nonce { data["owner_proof"] = .string(BrainLaunch.ownerProof(token: cfg.ownerToken!, role: .brain, nonce: nonce)) }
        s.handle(Envelope(type: EventType.sessionCreated, ts: 0, data: .object(data)))
        return s
    }
    func task(_ s: ClientSession, _ id: String, _ state: String) {
        s.handle(Envelope(type: EventType.taskUpdated, ts: 1, data: ["task_id": .string(id), "state": .string(state), "title": "synthetic"]))
    }
    func pause(_ s: ClientSession) {
        s.handle(Envelope(type: EventType.labelUpdated, ts: 1, data: ["label": "Paused"]))
    }
    @MainActor @Test func readyNeedsAckAndTerminalButSendsNoInput() {
        let s = setup()
        defer { s.close() }
        task(s, "1", "active")
        task(s, "2", "queued")
        s.userStop()
        #expect(!s.readyAfterStop())
        pause(s)
        #expect(!s.readyAfterStop()) // stop acknowledgement alone does not prove the run ended
        task(s, "1", "stopped")
        task(s, "2", "stopped")
        let sent = s.connection.sentEvents
        #expect(s.readyAfterStop())
        #expect(s.stopped && s.connection.sentEvents == sent)
        #expect(!s.readyAfterStop())
        // A newly accepted external task list may publish queued before active.
        task(s, "3", "queued")
        task(s, "3", "active")
        #expect(!s.stopped) // a fresh id from the proven local brain
        s.userStop()
        #expect(!s.readyAfterStop())
    }
    @MainActor @Test func oldQueuedOrActiveTaskCannotRearm() {
        for old in ["1", "2"] {
            let s = setup()
            task(s, "1", "active")
            task(s, "2", "queued")
            s.userStop()
            pause(s)
            task(s, "1", "stopped")
            task(s, "2", "stopped")
            #expect(s.readyAfterStop())
            task(s, old, "active")
            #expect(s.stopped)
            task(s, "3", "active")
            #expect(s.stopped) // unexpected old task invalidated pending Ready
            s.close()
        }
    }
    @MainActor @Test func remoteAndClosedSessionsCannotAutoRearm() {
        let s = setup(owner: false)
        s.userStop()
        pause(s)
        #expect(s.readyAfterStop())
        task(s, "1", "active")
        #expect(s.stopped)
        s.close()
        pause(s)
        #expect(!s.readyAfterStop())
        s.resumeInput()
        #expect(s.stopped)
    }
}
