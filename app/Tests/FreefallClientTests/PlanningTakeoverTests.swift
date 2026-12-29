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

@Suite struct ReadyAfterStopTests {
    @MainActor @Test func readyRequiresAcknowledgedStopAndDoesNotSendAnything() {
        let s = ClientSession(config: SessionConfig())
        #expect(!s.readyAfterStop())
        s.handle(Envelope(type: EventType.taskUpdated, ts: 0, data: ["task_id": "1", "state": "active", "title": "old"]))
        s.userStop()
        #expect(s.stopped)
        let sent = s.connection.sentEvents
        #expect(!s.readyAfterStop())
        #expect(s.stopped)
        s.handle(Envelope(type: EventType.labelUpdated, ts: 1, data: ["label": "Paused"]))
        #expect(s.readyAfterStop())
        #expect(s.stopped) // ready UI does not rearm stale input
        #expect(s.connection.sentEvents == sent)
        #expect(!s.readyAfterStop())
        s.handle(Envelope(type: EventType.taskUpdated, ts: 2, data: ["task_id": "1", "state": "active", "title": "old"]))
        #expect(s.stopped) // stale task identity remains stopped
        s.handle(Envelope(type: EventType.taskUpdated, ts: 3, data: ["task_id": "2", "state": "active", "title": "new"]))
        #expect(!s.stopped)
        #expect(s.connection.sentEvents == sent)
        // A later stop must be acknowledged again; an old receipt cannot arm input.
        s.userStop()
        #expect(!s.readyAfterStop())
    }

    @MainActor @Test func activePlanCannotBeRearmedByReady() {
        let s = ClientSession(config: SessionConfig())
        s.userStop()
        s.handle(Envelope(type: EventType.labelUpdated, ts: 1, data: ["label": "Paused"]))
        s.handle(Envelope(type: EventType.labelUpdated, ts: 2, data: ["label": "Thinking"]))
        #expect(!s.readyAfterStop())
        #expect(s.stopped)
    }
}
