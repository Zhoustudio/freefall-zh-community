import Foundation
import Testing
@testable import FreefallCore

/// `open "name"`: the line instant commands send for "open Safari" and
/// "open the Downloads folder" (src/freefall/instant.py).
@Suite struct OpenCommandTests {
    @Test func parses() throws {
        #expect(CommandParser.parse("open \"Safari\"")?.command == .open(target: "Safari"))
        #expect(CommandParser.parse("open \"~/Projects\"")?.command == .open(target: "~/Projects"))
        #expect(CommandParser.parse("open \"\"")?.command == nil)
        #expect(CommandParser.parse("Open the app and click Send") == nil)  // prose
        let c = Command.open(target: "Safari")
        #expect(c.verb == "open" && c.isMutating && c.point == nil)
        var held = HeldState()
        #expect(try EventPlanner.plan(c, mapping: nil, held: &held).isEmpty)  // no input events
    }

    @Test func internationalWebPathsKeepStrictSafety() throws {
        let addresses = [
            ("https://transit.yahoo.co.jp/search/result?from=架空空港&to=架空駅&y=2031&m=06&d=08&hh=10&m1=0&m2=0&type=1",
             "https://transit.yahoo.co.jp/search/result?from=%E6%9E%B6%E7%A9%BA%E7%A9%BA%E6%B8%AF&to=%E6%9E%B6%E7%A9%BA%E9%A7%85&y=2031&m=06&d=08&hh=10&m1=0&m2=0&type=1"),
            ("https://example.org/中文?q=雪%20板#日本",
             "https://example.org/%E4%B8%AD%E6%96%87?q=%E9%9B%AA%20%E6%9D%BF#%E6%97%A5%E6%9C%AC"),
            ("https://example.org/a?x=%E6%97%A5&y=1+2", "https://example.org/a?x=%E6%97%A5&y=1+2"),
        ]
        for (raw, expected) in addresses {
            #expect(try OpenTarget.linkURL(raw)?.absoluteString == expected)
        }
        for bad in ["https://user:secret@example.org/中文", "https://example.org/%00中文",
                    "https://example.org/%E2%80%AE中文", "https://example.org/%zz中文",
                    "https://example.org/a b中文", "https://example.org:99999/中文",
                    "https:///中文", "mailto:a@example.org?cc=b@example.org&subject=中文"] {
            #expect(throws: OpenTarget.LinkError.invalid) { try OpenTarget.linkURL(bad) }
        }
        for bad in ["file:///tmp/中文", "javascript:alert(1)", "custom:中文"] {
            #expect(throws: OpenTarget.LinkError.scheme) { try OpenTarget.linkURL(bad) }
        }
    }

    let home = "/Homes/me"
    let folders: Set<String> = ["/Homes/me", "/Homes/me/Downloads", "/Homes/me/Desktop", "/Homes/me/Projects", "/Applications"]
    let apps: [String: [String]] = [
        "/Applications": ["Safari.app", "Visual Studio Code.app", "Notes.txt"],
        "/System/Applications": ["System Settings.app", "Notes.app"],
        "/System/Applications/Utilities": ["Terminal.app"],
    ]

    func resolve(_ name: String) -> OpenTarget? {
        OpenTarget.resolve(name, home: home, isFolder: { folders.contains($0) }, list: { apps[$0] ?? [] })
    }

    @Test func resolvesFoldersAndApps() {
        #expect(resolve("downloads") == .folder(path: "/Homes/me/Downloads"))
        #expect(resolve("Desktop") == .folder(path: "/Homes/me/Desktop"))
        #expect(resolve("home") == .folder(path: "/Homes/me"))
        #expect(resolve("applications") == .folder(path: "/Applications"))
        #expect(resolve("~/Projects") == .folder(path: "/Homes/me/Projects"))
        #expect(resolve("~") == .folder(path: "/Homes/me"))
        #expect(resolve("safari") == .app(path: "/Applications/Safari.app"))
        #expect(resolve("visual studio code") == .app(path: "/Applications/Visual Studio Code.app"))
        #expect(resolve("System Settings") == .app(path: "/System/Applications/System Settings.app"))
        #expect(resolve("terminal.app") == .app(path: "/System/Applications/Utilities/Terminal.app"))
        #expect(resolve("Notes") == .app(path: "/System/Applications/Notes.app"))  // never Notes.txt
    }

    /// Case real-404: open "Music" showed ~/Music in Finder. A name that is
    /// both an app and a home folder opens the app; the folder opens when
    /// the line says "folder" or gives a path. "home" keeps opening the home
    /// folder; Home.app opens with "Home app" or "Home.app".
    @Test func anAppWinsOverAHomeFolderOfTheSameName() {
        let folders = self.folders.union(["/Homes/me/Music"])
        var apps = self.apps
        apps["/System/Applications", default: []] += ["Music.app", "Home.app"]
        func resolve(_ name: String) -> OpenTarget? {
            OpenTarget.resolve(name, home: home, isFolder: { folders.contains($0) }, list: { apps[$0] ?? [] })
        }
        #expect(resolve("Music") == .app(path: "/System/Applications/Music.app"))
        #expect(resolve("music") == .app(path: "/System/Applications/Music.app"))
        #expect(resolve("Home") == .folder(path: "/Homes/me"))
        #expect(resolve("home") == .folder(path: "/Homes/me"))
        #expect(resolve("Home app") == .app(path: "/System/Applications/Home.app"))
        #expect(resolve("Home.app") == .app(path: "/System/Applications/Home.app"))
        #expect(resolve("Music app") == .app(path: "/System/Applications/Music.app"))
        #expect(resolve("Safari app") == .app(path: "/Applications/Safari.app"))
        #expect(resolve("Music folder") == .folder(path: "/Homes/me/Music"))
        #expect(resolve("home folder") == .folder(path: "/Homes/me"))
        #expect(resolve("~/Music") == .folder(path: "/Homes/me/Music"))
        #expect(resolve("~") == .folder(path: "/Homes/me"))
        #expect(resolve("Downloads") == .folder(path: "/Homes/me/Downloads"))  // a folder-only name
        #expect(resolve("Downloads folder") == .folder(path: "/Homes/me/Downloads"))
        // Without the app installed, the name still opens the folder.
        #expect(self.resolve("home") == .folder(path: "/Homes/me"))
    }

    @Test func refusesFilesMissingThingsAndTraversal() {
        #expect(resolve("Nonexistent") == nil)
        #expect(resolve("") == nil)
        #expect(resolve("~/Projects/../../../etc") == nil)  // standardized, not a known folder
        #expect(resolve("/etc/passwd") == nil)  // only plain folders, never files
        #expect(resolve("~/Downloads/../Desktop") == .folder(path: "/Homes/me/Desktop"))
        #expect(resolve("Utilities/Terminal") == nil)  // app names have no slash
        #expect(resolve("~someone") == nil)
    }
}
