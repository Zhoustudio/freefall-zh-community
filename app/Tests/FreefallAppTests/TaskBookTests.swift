import AppKit
import Foundation
import SwiftUI
import FreefallCore
import Testing
@testable import FreefallApp

private func step(_ id: String, _ line: String) -> Step {
    Step(id: id, line: line, text: line, status: .done)
}

@Test func aRestartedBrainStartsANewRecordForTheSameTaskID() {
    var tasks: [TaskRecord] = []
    let first = Date(timeIntervalSince1970: 1000)
    TaskBook.update(TaskUpdated(taskID: "1", state: "active", title: "open Google Chrome"), session: "s_a", mode: "background", in: &tasks, now: first)
    TaskBook.record(step("c_000000000001", "press cmd+space"), session: "s_a", in: &tasks)
    TaskBook.update(TaskUpdated(taskID: "1", state: "done", title: "open Google Chrome"), session: "s_a", mode: "background", in: &tasks, now: first.addingTimeInterval(5))

    // The brain restarts: task "1" and command c_000000000001 again.
    let second = Date(timeIntervalSince1970: 2000)
    TaskBook.update(TaskUpdated(taskID: "1", state: "active", title: "search YouTube"), session: "s_b", mode: "drive", in: &tasks, now: second)
    TaskBook.record(step("c_000000000001", "click 10 10"), session: "s_b", in: &tasks)
    TaskBook.update(TaskUpdated(taskID: "1", state: "done", title: "search YouTube"), session: "s_b", mode: "drive", in: &tasks, now: second.addingTimeInterval(3))

    #expect(tasks.count == 2)
    let new = tasks[0], old = tasks[1]
    #expect(new.id != old.id)
    #expect(new.title == "search YouTube" && new.mode == "drive" && new.started == second)
    #expect(new.ended == second.addingTimeInterval(3))
    #expect(new.steps.map(\.line) == ["click 10 10"])
    #expect(old.title == "open Google Chrome" && old.mode == "background" && old.started == first)
    #expect(old.ended == first.addingTimeInterval(5))
    #expect(old.steps.map(\.line) == ["press cmd+space"])
}

@Test func stepsAndClocksIgnoreStaleRecordsFromHistory() {
    // An older record (raw task id, no run) left "active" when the app quit.
    var tasks = [TaskRecord(id: "1", title: "old", state: "active", started: Date(timeIntervalSince1970: 0), mode: "background",
                            steps: [step("c_000000000001", "press cmd+space")])]
    TaskBook.record(step("c_000000000001", "type x"), session: "s_b", in: &tasks)
    #expect(tasks[0].steps.map(\.line) == ["press cmd+space"])
    #expect(TaskBook.stepIndex(cmd: "c_000000000001", session: "s_b", in: tasks) == nil)

    TaskBook.update(TaskUpdated(taskID: "1", state: "active", title: "new"), session: "s_b", mode: "drive", in: &tasks)
    TaskBook.record(step("c_000000000001", "type x"), session: "s_b", in: &tasks)
    #expect(tasks.count == 2)
    #expect(tasks[0].steps.map(\.line) == ["type x"])
    #expect(tasks[1].steps.map(\.line) == ["press cmd+space"])
    #expect(TaskBook.stepIndex(cmd: "c_000000000001", session: "s_b", in: tasks)! == (0, 0))
}

@Test func olderHistoryFilesStillLoad() throws {
    let json = """
    [{"id":"2","title":"open Google Chrome","state":"done","started":700000000,"ended":700000010,"mode":"background","notes":[],
      "steps":[{"id":"c_000000000001","line":"press cmd+space","text":"Pressed cmd+space","status":"done","ok":true,"via":"pid-events"}]}]
    """
    let tasks = try JSONDecoder().decode([TaskRecord].self, from: Data(json.utf8))
    #expect(tasks.count == 1 && tasks[0].id == "2" && tasks[0].run == nil && tasks[0].steps.count == 1)
}

@Test func taskHistoryRetainsOnlyNewestFinishedRunsWithoutDroppingPendingRuns() {
    let start = Date(timeIntervalSince1970: 1000)
    var tasks = (1...200).map { number in
        TaskRecord(id: String(number), title: "Finished", state: "done", started: start, ended: start, mode: "guide")
    }
    tasks += [
        TaskRecord(id: "active", run: "test/active", title: "Active", state: "active", started: start, mode: "guide"),
        TaskRecord(id: "queued", run: "test/queued", title: "Queued", state: "queued", started: start, mode: "guide"),
    ]
    TaskBook.update(TaskUpdated(taskID: "new", state: "done", title: "New"), session: "test", mode: "guide", in: &tasks, now: start)
    #expect(tasks.count == 202)
    #expect(tasks.first?.title == "New")
    #expect(!tasks.contains { $0.id == "200" })
    #expect(tasks.suffix(2).map(\.id) == ["active", "queued"])

    TaskBook.update(TaskUpdated(taskID: "active", state: "done", title: "Active"), session: "test", mode: "guide", in: &tasks, now: start)
    #expect(tasks.count == 201)
    #expect(tasks.last?.id == "queued")
}

@Test func anUnfinishedRecordOfAnEarlierSessionCountsTowardTheHistoryLimit() {
    let start = Date(timeIntervalSince1970: 1000)
    // The app quit mid-task last time: that record stays "active" for good.
    let stale = TaskRecord(id: "stale", run: "old/1", title: "Interrupted", state: "active", started: start, mode: "guide")
    var tasks = [stale] + (1...199).map { number in
        TaskRecord(id: String(number), title: "Finished", state: "done", started: start, ended: start, mode: "guide")
    }
    TaskBook.update(TaskUpdated(taskID: "a", state: "done", title: "A"), session: "new", mode: "guide", in: &tasks, now: start)
    #expect(tasks.count == 200 && tasks.contains { $0.id == "stale" })
    TaskBook.update(TaskUpdated(taskID: "b", state: "active", title: "B"), session: "new", mode: "guide", in: &tasks, now: start)
    #expect(tasks.count == 201)  // this session's active run is outside the limit
    TaskBook.update(TaskUpdated(taskID: "c", state: "done", title: "C"), session: "new", mode: "guide", in: &tasks, now: start)
    #expect(tasks.count == 201 && tasks.contains { $0.title == "B" })
    #expect(!tasks.contains { $0.id == "199" })
    for n in 0..<200 {
        TaskBook.update(TaskUpdated(taskID: "d\(n)", state: "done", title: "D"), session: "new", mode: "guide", in: &tasks, now: start)
    }
    #expect(!tasks.contains { $0.id == "stale" })
    #expect(tasks.contains { $0.title == "B" && $0.state == "active" })
}

@Test func taskReceiptSurvivesHistoryAndClearsOnReactivation() throws {
    var tasks: [TaskRecord] = []
    let report = "任务状态：超时停止\n阶段结果：已查询，未核实。"
    let event = Data(#"{"task_id":12,"title":"天气","state":"stopped","report":"任务状态：超时停止\n阶段结果：已查询，未核实。"}"#.utf8)
    let update = try JSONDecoder().decode(TaskUpdated.self, from: event)
    #expect(update.report == report)
    TaskBook.update(update, session: "report", mode: "background", in: &tasks)
    #expect(tasks[0].report == report)
    let stored = try JSONDecoder().decode([TaskRecord].self, from: JSONEncoder().encode(tasks))
    #expect(stored[0].report == report)
    TaskBook.update(TaskUpdated(taskID: "12", state: "active", title: "天气"), session: "report", mode: "background", in: &tasks)
    #expect(tasks[0].report == nil)
}

@MainActor @Test func taskReceiptRendersInLightAndDark() throws {
    let text = "任务状态：超时停止\n执行模式：后台\n\n已有答复／阶段结果（未确认完成）：\n示例：当地晴，20°C。此数据仅供界面测试。\n\n已记录派发（不等于实际生效）：点击 2 次、输入文字 1 次。\n\n停止或反馈原因：已达到任务执行时间上限。\n核验：不能视为任务已完成；请核对阶段结果，不自动重复执行。"
    for scheme in [ColorScheme.light, .dark] {
        for compact in [true, false] {
            let table = "\n\n| 方案 | 去程 | 价格 |\n| --- | --- | --- |\n| 样本巴士 | 08:40 | 1000 日元 |\n| 样本出租车 | 未查明 | 估算 |"
            let view = TaskReportCard(report: text + (compact ? "" : table), compact: compact, openHistory: compact ? {} : nil)
                .frame(width: compact ? 332 : 500).padding(12).background(P.surface)
                .environment(\.colorScheme, scheme)
            let renderer = ImageRenderer(content: view)
            renderer.scale = 2
            let appearance = NSAppearance(named: scheme == .dark ? .darkAqua : .aqua)!
            var image: CGImage?
            appearance.performAsCurrentDrawingAppearance { image = renderer.cgImage }
            let actual = try #require(image)
            #expect(actual.width > 300 && actual.height > 150)
            if let dir = ProcessInfo.processInfo.environment["FREEFALL_REPORT_RENDER_DIR"] {
                let name = "task-report-\(scheme == .dark ? "dark" : "light")-\(compact ? "compact" : "full").png"
                let data = try #require(NSBitmapImageRep(cgImage: actual).representation(using: .png, properties: [:]))
                try data.write(to: URL(fileURLWithPath: dir).appendingPathComponent(name))
            }
        }
    }
}

@Test func fastTaskOutcomeAndSpeed() throws {
    var tasks = [TaskRecord(id:"legacy", title:"旧任务", state:"done", started:Date(), mode:"background", report:"任务状态：等待你的补充\n请问城市？")]
    #expect(tasks[0].needsInput && !tasks[0].landed)
    let data = Data(#"{"task_id":12,"title":"天气","state":"done","outcome":"needs_input","report":"任务状态：等待你的补充"}"#.utf8)
    let update = try JSONDecoder().decode(TaskUpdated.self, from: data)
    TaskBook.update(update, session:"fast", mode:"background", in:&tasks)
    #expect(tasks[0].needsInput && !tasks[0].landed)
    TaskBook.update(TaskUpdated(taskID:"12", state:"done", title:"天气", report:"任务状态：已完成", outcome:"completed"), session:"fast", mode:"background", in:&tasks)
    #expect(tasks[0].landed && !tasks[0].needsInput)
    var client = ClientState(held:[], frontmostApp:"Safari", pointerX:0, pointerY:0)
    client.task_speed = 1
    let decoded = try JSONDecoder().decode(ClientState.self, from: JSONEncoder().encode(client))
    #expect(decoded.task_speed == 1)
}

@Test func historyFileKeepsTypedTextOnlyAsItsLength() throws {
    // A password, a card number and plain text, typed by line and by element:
    // the saved bytes hold none of them, only their lengths.
    let values = ["hunter2-Secret", "4111 1111 1111 1111", "lunch at noon"]
    var steps = [Step(id: "c_1", line: "type \"\(values[0])\"", text: Step.words(for: "type \"\(values[0])\""), status: .done)]
    steps.append(Step(id: "c_2", line: "type #4 \"\(values[1])\"", text: Step.words(for: "type #4 \"\(values[1])\""), status: .done))
    steps.append(Step(id: "c_3", line: "type \"\(values[2])\"", text: Step.words(for: "type \"\(values[2])\""), status: .done))
    steps.append(step("c_4", "click 10 10"))
    #expect(steps[0].text.contains(values[0]))  // on screen while the app runs
    // The brain's notes arrive as written (a done summary quoting the password).
    let record = TaskRecord(id: "r", run: "s/1", title: "sign in", state: "done", started: Date(timeIntervalSince1970: 0),
                            mode: "background", notes: ["signed in with \(values[0])"], report: "书面反馈 \(values[0])", steps: steps)
    // The instant `type hello world`: the request is itself the typed value.
    let instant = TaskRecord(id: "i", run: "s/2", title: "type hello world", state: "done", started: Date(timeIntervalSince1970: 0),
                             mode: "background", notes: ["instant: type \"hello world\""],
                             steps: [Step(id: "c_5", line: "type \"hello world\"", text: "Typed \"hello world\"", status: .done)])
    let data = try #require(HistoryStore.encoded([record, instant], session: "s"))
    let saved = String(decoding: data, as: UTF8.self)
    for v in values + ["hello world"] { #expect(!saved.contains(v)) }
    let back = try JSONDecoder().decode([TaskRecord].self, from: data)
    #expect(back[0].steps.map(\.line) == ["type [typed 14 chars]", "type #4 [typed 19 chars]", "type [typed 13 chars]", "click 10 10"])
    #expect(back[0].steps.map(\.text).prefix(3) == ["Typed 14 chars", "Typed 19 chars", "Typed 13 chars"])
    #expect(back[0].notes == ["signed in with [typed 14 chars]"])
    #expect(back[0].report == "书面反馈 [typed 14 chars]")
    #expect(back[0].title == "sign in" && !back[0].titleIsRedacted)
    #expect(back[1].title == "type [typed 11 chars]" && back[1].titleIsRedacted)  // Replay is off for it
}

@Test func aTitleThatOnlyMentionsATypedValueStaysAsAsked() throws {
    // The request is not itself typing: kept whole, so Replay runs it again.
    let title = "email Priya: lunch with Priya at noon is confirmed"
    let record = TaskRecord(id: "r", run: "s/1", title: title, state: "done", started: Date(timeIntervalSince1970: 0),
                            mode: "background", steps: [Step(id: "c_1", line: "type \"lunch with Priya at noon\"", text: "", status: .done)])
    let back = try JSONDecoder().decode([TaskRecord].self, from: try #require(HistoryStore.encoded([record], session: "s")))
    #expect(back[0].title == title && !back[0].titleIsRedacted)
}
