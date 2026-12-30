import Foundation
import Testing
@testable import FreefallCore

@Suite struct CommunityAnswerTableTests {
    @Test func comparisonTablePreservesAllCellsAndRawCopy() throws {
        let raw = "行程\n| 方案 | 去程 | 价格 |\n| --- | :---: | ---: |\n| 巴士 | 08:40 | 1000 日元 |\n| 出租车 | 未查明 | 估算 |\n来源：虚构"
        let blocks = AnswerBlock.parse(raw)
        #expect(blocks.count == 3)
        guard case .table(let table) = blocks[1] else { Issue.record("table not parsed"); return }
        #expect(table.headers == ["方案", "去程", "价格"])
        #expect(table.rows == [["巴士", "08:40", "1000 日元"], ["出租车", "未查明", "估算"]])
        #expect(AnswerBlock.plain(raw) == raw)
        #expect(table.columnGroups == [[0, 1, 2]])
        let wide = "| a | b | c | d | e | f | g |\n| --- | --- | --- | --- | --- | --- | --- |\n| 1 | 2 | 3 | 4 | 5 | 6 | 7 |"
        guard case .table(let wideTable) = AnswerTable.sections(wide).first else { Issue.record("wide table"); return }
        #expect(wideTable.columnGroups == [[0,1,2,3],[0,4,5,6]])
    }

    @Test func malformedAndFencedTablesRemainText() {
        for text in ["| a | b |\n| --- | --- |\n| missing |",
                     "```\n| a | b |\n| --- | --- |\n| 1 | 2 |\n```"] {
            #expect(AnswerTable.sections(text) == [.text(text)])
        }
        let raw = "| a | b |\n| --- | --- |\n| a\\|b | 2 |"
        guard case .table(let table) = AnswerTable.sections(raw).first else { Issue.record("escaped pipe"); return }
        #expect(table.rows == [["a|b", "2"]])
    }

}
