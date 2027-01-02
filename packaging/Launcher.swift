import Cocoa

let current = "0.6.2-1"
let releases = "https://github.com/singlemate/RunnerRecompiled/releases"
let interfaceLanguage: String = {
    let code = Locale.preferredLanguages.first?.prefix(2).lowercased() ?? "en"
    return ["ru","de","fr","es","pt","pl","zh"].contains(code) ? code : "en"
}()
let translations: [String:String] = {
    guard interfaceLanguage != "ru", let root = Bundle.main.resourceURL,
          let table = try? String(contentsOf: root.appendingPathComponent(
            "RunnerBuilder/pc/tools/builder-gui/i18n/\(interfaceLanguage).txt"), encoding: .utf8) else { return [:] }
    var result = [String:String]()
    table.enumerateLines { line, _ in
        let pair = line.components(separatedBy: "\t")
        if pair.count == 2 {
            result[pair[0].replacingOccurrences(of: "\\n", with: "\n")] =
                pair[1].replacingOccurrences(of: "\\n", with: "\n")
        }
    }
    return result
}()
func t(_ ru: String, _ en: String) -> String {
    interfaceLanguage == "ru" ? ru : (translations[ru] ?? en)
}

final class SkylineHeader: NSView {
    let image = NSImage(contentsOf: Bundle.main.resourceURL!.appendingPathComponent("Skyline.png"))!
    override func draw(_ dirtyRect: NSRect) {
        let height = image.size.width * bounds.height / bounds.width
        let crop = NSRect(x: 0, y: image.size.height - height, width: image.size.width, height: height)
        image.draw(in: bounds, from: crop, operation: .copy, fraction: 1)
    }
}

final class Launcher: NSObject, NSApplicationDelegate {
    let window = NSWindow(contentRect: NSRect(x:0,y:0,width:620,height:424),
                          styleMask:[.titled,.closable,.miniaturizable], backing:.buffered, defer:false)
    let status = NSTextField(labelWithString: "")
    let link = NSButton(title:"GitHub ↗", target:nil, action:#selector(openPage))
    let check = NSButton(title:t("Проверить обновления","Check for updates"),target:nil,action:#selector(refresh))
    let channel = NSPopUpButton()
    let mode = NSPopUpButton()
    let start = NSButton(title:t("Устройства и сборка","Devices and build"),target:nil,action:#selector(launch))
    var page = URL(string: releases)!

    func applicationDidFinishLaunching(_ notification: Notification) {
        window.title = "RunnerBuilder " + current
        window.isReleasedWhenClosed = false
        let view = window.contentView!
        let header = SkylineHeader(frame: NSRect(x: 0, y: 274, width: 620, height: 150))
        view.addSubview(header)
        let ink = NSColor(srgbRed: 0.075, green: 0.20, blue: 0.30, alpha: 1)
        let red = NSColor(srgbRed: 0.89, green: 0.10, blue: 0.18, alpha: 1)
        func label(_ text: String, _ parent: NSView, _ x: CGFloat, _ y: CGFloat,
                   _ font: NSFont, _ color: NSColor) {
            let field = NSTextField(labelWithString: text)
            field.font = font
            field.textColor = color
            field.sizeToFit()
            field.setFrameOrigin(NSPoint(x: x, y: y))
            parent.addSubview(field)
        }
        label("RUNNER  /  " + current, header, 29, 109, .monospacedSystemFont(ofSize: 12, weight: .bold), red)
        label("RunnerBuilder", header, 27, 55, .systemFont(ofSize: 38, weight: .heavy), ink)
        label("Mirror’s Edge    ·    GOG PC   →   Android ARM64", header, 29, 30,
              .systemFont(ofSize: 15, weight: .medium), ink)
        start.target = self
        start.keyEquivalent = "\r"
        start.bezelStyle = .rounded
        start.controlSize = .large
        start.bezelColor = red
        start.image = NSImage(systemSymbolName: "arrow.right", accessibilityDescription: nil)
        start.imagePosition = .imageTrailing
        start.frame = NSRect(x: 23, y: 211, width: 574, height: 48)
        view.addSubview(start)

        let prefs = UserDefaults.standard
        prefs.register(defaults:["mode":1, "channel":0])
        channel.addItems(withTitles:[t("Стабильный","Stable"), t("Предварительный","Pre-release")])
        mode.addItems(withTitles:[t("Уведомлять","Notify"), t("Скачивать","Auto-download"), t("Устанавливать","Auto-install")])
        let columns: [(NSPopUpButton, String, String, CGFloat)] = [
            (channel, "channel", t("Канал обновлений","Update channel"), 30),
            (mode, "mode", t("При выходе версии","When an update is available"), 320)
        ]
        for (control, key, caption, x) in columns {
            label(caption, view, x, 173, .systemFont(ofSize: 13, weight: .semibold), .labelColor)
            control.selectItem(at: prefs.integer(forKey: key))
            control.target = self
            control.action = #selector(save)
            control.frame = NSRect(x: x - 3, y: 137, width: 276, height: 30)
            control.setAccessibilityLabel(caption)
            view.addSubview(control)
        }
        status.frame = NSRect(x: 30, y: 77, width: 560, height: 50)
        status.textColor = .secondaryLabelColor
        status.lineBreakMode = .byWordWrapping
        status.maximumNumberOfLines = 3
        status.isSelectable = true
        view.addSubview(status)
        let divider = NSBox(frame: NSRect(x: 30, y: 69, width: 560, height: 1))
        divider.boxType = .separator
        view.addSubview(divider)
        link.target = self
        link.isBordered = false
        link.contentTintColor = .linkColor
        link.frame = NSRect(x: 28, y: 18, width: 82, height: 30)
        check.target = self
        check.bezelStyle = .rounded
        check.sizeToFit()
        check.setFrameOrigin(NSPoint(x: 596 - check.frame.width, y: 16))
        view.addSubview(link)
        view.addSubview(check)
        window.center()
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps:true)
        refresh()
    }

    @objc func save() {
        UserDefaults.standard.set(channel.indexOfSelectedItem, forKey:"channel")
        UserDefaults.standard.set(mode.indexOfSelectedItem, forKey:"mode")
    }
    @objc func refresh() {
        let task = Process()
        // Apple's Python shim can prompt for developer tools on first launch.
        var paths = ["/opt/homebrew/bin/python3", "/usr/local/bin/python3"]
        if FileManager.default.isExecutableFile(atPath: "/Library/Developer/CommandLineTools/usr/bin/python3") ||
            FileManager.default.isExecutableFile(atPath: "/Applications/Xcode.app/Contents/Developer/usr/bin/python3") {
            paths.append("/usr/bin/python3")
        }
        guard let python = paths.first(where: { FileManager.default.isExecutableFile(atPath:$0) }) else {
            status.stringValue = t("Установите Python 3 в разделе «Устройства и сборка»", "Install Python 3 in Devices and build to check updates")
            return
        }
        let script = Bundle.main.resourceURL!.appendingPathComponent("RunnerBuilder/updates/client.py")
        task.executableURL = URL(fileURLWithPath:python)
        task.arguments = ["-I", script.path, channel.indexOfSelectedItem == 1 ? "prerelease" : "stable",
                          ["notify","download","install"][mode.indexOfSelectedItem], "--lang", interfaceLanguage]
        let pipe = Pipe()
        task.standardOutput = pipe
        status.stringValue = t("Проверка обновлений…","Checking for updates…")
        channel.isEnabled = false
        mode.isEnabled = false
        check.isEnabled = false
        start.isEnabled = mode.indexOfSelectedItem != 2
        task.terminationHandler = { process in
            let bytes = pipe.fileHandleForReading.readDataToEndOfFile()
            let text = String(decoding: bytes, as: UTF8.self).trimmingCharacters(in:.whitespacesAndNewlines)
            DispatchQueue.main.async {
                self.status.stringValue = text.isEmpty ? t("Не удалось проверить обновления", "Update check failed") : text
                self.status.toolTip = self.status.stringValue
                self.channel.isEnabled = true
                self.mode.isEnabled = true
                self.check.isEnabled = true
                self.start.isEnabled = true
            }
        }
        do { try task.run() } catch {
            channel.isEnabled = true
            mode.isEnabled = true
            check.isEnabled = true
            start.isEnabled = true
            status.stringValue = error.localizedDescription
        }
    }
    @objc func openPage() { NSWorkspace.shared.open(page) }
    private var setup: BuildSetup?
    @objc func launch() {
        let home = window.contentView!
        let setup = BuildSetup()
        self.setup = setup
        window.contentView = setup.makeView { [weak self] in
            guard let self = self else { return }
            self.window.contentView = home
            self.window.setContentSize(NSSize(width: 620, height: 424))
            self.setup = nil
        }
        window.setContentSize(NSSize(width: 640, height: 582))
        window.center()
    }
    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        if setup?.busy == true { NSSound.beep(); return .terminateCancel }
        return .terminateNow
    }
    func applicationShouldTerminateAfterLastWindowClosed(_ sender:NSApplication) -> Bool { true }
}

if CommandLine.arguments.contains("--self-test") {
    let path = Bundle.main.resourceURL!.appendingPathComponent("RunnerBuilder/updates/client.py")
    precondition(FileManager.default.fileExists(atPath:path.path))
    precondition(NSImage(contentsOf: Bundle.main.resourceURL!.appendingPathComponent("Skyline.png")) != nil)
    BuildSetup.selfTest()
    print("macOS updater installed")
} else {
    let app = NSApplication.shared
    let launcher = Launcher()
    app.setActivationPolicy(.regular)
    app.delegate = launcher
    app.run()
}
