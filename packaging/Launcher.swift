import Cocoa

let current = "0.5.4-1"
let releases = "https://github.com/singlemate/RunnerRecompiled/releases"
let russian = Locale.preferredLanguages.first?.hasPrefix("ru") == true
func t(_ ru: String, _ en: String) -> String { russian ? ru : en }

final class Launcher: NSObject, NSApplicationDelegate {
    let window = NSWindow(contentRect: NSRect(x:0,y:0,width:560,height:310),
                          styleMask:[.titled,.closable,.miniaturizable], backing:.buffered, defer:false)
    let status = NSTextField(labelWithString: "")
    let link = NSButton(title:"GitHub ↗", target:nil, action:#selector(openPage))
    let check = NSButton(title:t("Проверить обновления","Check for updates"),target:nil,action:#selector(refresh))
    let channel = NSPopUpButton()
    let mode = NSPopUpButton()
    let start = NSButton(title:t("Запустить сборщик","Launch builder"),target:nil,action:#selector(launch))
    var page = URL(string: releases)!

    func applicationDidFinishLaunching(_ notification: Notification) {
        window.title = "RunnerBuilder " + current
        window.isReleasedWhenClosed = false
        let title = NSTextField(labelWithString:"RunnerBuilder")
        title.font = .boldSystemFont(ofSize:25)
        let subtitle = NSTextField(labelWithString:"Mirror’s Edge   /   GOG PC   →   Android ARM64")
        subtitle.textColor = .secondaryLabelColor
        start.target = self
        channel.addItems(withTitles:["Stable", "Pre-release"])
        mode.addItems(withTitles:["Notify", "Auto-download", "Auto-install"])
        let prefs = UserDefaults.standard
        prefs.register(defaults:["mode":1, "channel":0])
        for (control,key) in [(channel,"channel"), (mode,"mode")] {
            control.selectItem(at:prefs.integer(forKey:key))
            control.target = self
            control.action = #selector(save)
        }
        start.keyEquivalent = "\r"
        link.target = self
        check.target = self
        let row = NSStackView(views:[link,check])
        row.spacing = 12
        let stack = NSStackView(views:[title,subtitle,start,NSStackView(views:[channel,mode]),status,row])
        stack.orientation = .vertical
        stack.spacing = 13
        stack.translatesAutoresizingMaskIntoConstraints = false
        let view = window.contentView!
        view.addSubview(stack)
        NSLayoutConstraint.activate([stack.centerXAnchor.constraint(equalTo:view.centerXAnchor),
                                     stack.centerYAnchor.constraint(equalTo:view.centerYAnchor)])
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
        let paths = ["/opt/homebrew/bin/python3", "/usr/local/bin/python3", "/usr/bin/python3"]
        guard let python = paths.first(where: { FileManager.default.isExecutableFile(atPath:$0) }) else {
            status.stringValue = "Install Python 3 to check updates"
            return
        }
        let script = Bundle.main.resourceURL!.appendingPathComponent("RunnerBuilder/updates/client.py")
        task.executableURL = URL(fileURLWithPath:python)
        task.arguments = ["-I", script.path, channel.indexOfSelectedItem == 1 ? "prerelease" : "stable",
                          ["notify","download","install"][mode.indexOfSelectedItem]]
        let pipe = Pipe()
        task.standardOutput = pipe
        status.stringValue = t("Проверка обновлений…","Checking for updates…")
        check.isEnabled = false
        start.isEnabled = mode.indexOfSelectedItem != 2
        task.terminationHandler = { process in
            let bytes = pipe.fileHandleForReading.readDataToEndOfFile()
            let text = String(decoding: bytes, as: UTF8.self).trimmingCharacters(in:.whitespacesAndNewlines)
            DispatchQueue.main.async {
                self.status.stringValue = text.isEmpty ? "Update check failed" : text
                self.check.isEnabled = true
                self.start.isEnabled = true
            }
        }
        do { try task.run() } catch {
            check.isEnabled = true
            start.isEnabled = true
            status.stringValue = error.localizedDescription
        }
    }
    @objc func openPage() { NSWorkspace.shared.open(page) }
    @objc func launch() {
        let brew = ["/opt/homebrew/bin/brew","/usr/local/bin/brew"]
        if !brew.contains(where: { FileManager.default.isExecutableFile(atPath:$0) }) {
            let alert = NSAlert()
            alert.messageText = t("Для установки недостающих инструментов нужен Homebrew.",
                                  "Homebrew is needed to install missing tools.")
            alert.addButton(withTitle:"Homebrew")
            alert.addButton(withTitle:t("Продолжить","Continue"))
            alert.addButton(withTitle:t("Отмена","Cancel"))
            switch alert.runModal() {
            case .alertFirstButtonReturn: NSWorkspace.shared.open(URL(string:"https://brew.sh/")!); return
            case .alertSecondButtonReturn: break
            default: return
            }
        }
        let task = Process()
        task.executableURL = URL(fileURLWithPath:"/usr/bin/open")
        task.arguments = ["-a","Terminal", Bundle.main.resourceURL!.appendingPathComponent("RunnerBuilder/RunnerBuilder.command").path]
        do { try task.run() } catch { NSAlert(error:error).runModal() }
    }
    func applicationShouldTerminateAfterLastWindowClosed(_ sender:NSApplication) -> Bool { true }
}

if CommandLine.arguments.contains("--self-test") {
    let path = Bundle.main.resourceURL!.appendingPathComponent("RunnerBuilder/updates/client.py")
    precondition(FileManager.default.fileExists(atPath:path.path))
    print("macOS updater installed")
} else {
    let app = NSApplication.shared
    let launcher = Launcher()
    app.setActivationPolicy(.regular)
    app.delegate = launcher
    app.run()
}
