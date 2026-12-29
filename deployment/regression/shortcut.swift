import Foundation
import FreefallCore
final class MemoryDefaults: UserDefaults {
    private var values: [String: Any] = [:]
    init() { super.init(suiteName: "freefall.tests.memory")! }
    override func object(forKey key: String) -> Any? { values[key] }
    override func set(_ value: Any?, forKey key: String) { values[key] = value }
    override func set(_ value: Bool, forKey key: String) { values[key] = value }
    override func removeObject(forKey key: String) { values[key] = nil }
    override func data(forKey key: String) -> Data? { values[key] as? Data }
    override func bool(forKey key: String) -> Bool { values[key] as? Bool ?? false }
    override func string(forKey key: String) -> String? { values[key] as? String }
}


var checks=0
func require(_ ok: Bool) { precondition(ok); checks += 1 }
let cold=MemoryDefaults()
let first=CompanionSettings.load(from:cold,symbolicHotKeys:nil,keyboardSources:2)
require(first.settings.talk == SystemShortcuts.fallbackTalk && !first.moved)
require(CompanionSettings.load(from:cold).talk == SystemShortcuts.fallbackTalk)
let broken=MemoryDefaults()
broken.set(true,forKey:CompanionSettings.talkMovedKey)
require(CompanionSettings.load(from:broken,symbolicHotKeys:nil,keyboardSources:2).settings.talk == SystemShortcuts.fallbackTalk)
require(CompanionSettings.load(from:broken).talk == SystemShortcuts.fallbackTalk)
var deliberate=CompanionSettings()
deliberate.talk = Shortcut.defaultTalk
deliberate.save(to:broken)
require(CompanionSettings.load(from:broken,symbolicHotKeys:nil,keyboardSources:2).settings.talk == Shortcut.defaultTalk)
let one=MemoryDefaults()
require(CompanionSettings.load(from:one,symbolicHotKeys:nil,keyboardSources:1).settings.talk == Shortcut.defaultTalk)
print("Shortcut migration:",checks,"/ 6 passed")
