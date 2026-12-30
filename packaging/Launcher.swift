import Cocoa

let current = "0.3.7-2"
let releases = "https://github.com/singlemate/RunnerRecompiled/releases"
let endpoint = URL(string: "https://api.github.com/repos/singlemate/RunnerRecompiled/releases?per_page=100")!

struct Release: Decodable {
    struct Asset: Decodable { let name, state: String }
    let tag_name: String
    let draft: Bool
    let assets: [Asset]
}

struct Package {
    let version: String
    let tag: String
    var page: URL { URL(string: releases + "/tag/" + tag)! }
    var newer: Bool { current.compare(version, options: .numeric) == .orderedAscending }
}

func latest(_ data: Data) -> Package? {
    guard let list = try? JSONDecoder().decode([Release].self, from: data) else { return nil }
    var best: Package?
    for entry in list where !entry.draft {
        for asset in entry.assets where asset.state == "uploaded" {
            let name = asset.name
            guard name.range(of: #"^RunnerBuilder-[0-9]+\.[0-9]+\.[0-9]+(-[0-9]+)?-macOS\.pkg$"#,
                             options: .regularExpression) != nil else { continue }
            let version = String(name.dropFirst("RunnerBuilder-".count).dropLast("-macOS.pkg".count))
            let base = String(version.prefix { $0 != "-" })
            guard entry.tag_name == "builder-" + base else { continue }
            if let previous = best, previous.version.compare(version, options: .numeric) != .orderedAscending { continue }
            best = Package(version: version, tag: entry.tag_name)
        }
    }
    return best
}

let russian = Locale.preferredLanguages.first?.hasPrefix("ru") == true
func t(_ ru: String, _ en: String) -> String { russian ? ru : en }

final class Launcher: NSObject, NSApplicationDelegate {
    let window = NSWindow(contentRect: NSRect(x:0,y:0,width:500,height:234),
                          styleMask:[.titled,.closable,.miniaturizable], backing:.buffered, defer:false)
    let status = NSTextField(labelWithString: "")
    let link = NSButton(title:"GitHub ↗", target:nil, action:#selector(openPage))
    let check = NSButton(title:t("Проверить обновления","Check for updates"),target:nil,action:#selector(refresh))
    var page = URL(string: releases)!

    func applicationDidFinishLaunching(_ notification: Notification) {
        window.title = "RunnerBuilder " + current
        window.isReleasedWhenClosed = false
        let title = NSTextField(labelWithString:"RunnerBuilder")
        title.font = .boldSystemFont(ofSize:25)
        let subtitle = NSTextField(labelWithString:"Mirror’s Edge   /   GOG PC   →   Android ARM64")
        subtitle.textColor = .secondaryLabelColor
        let start = NSButton(title:t("Запустить сборщик","Launch builder"),target:self,action:#selector(launch))
        start.keyEquivalent = "\r"
        link.target = self
        check.target = self
        let row = NSStackView(views:[link,check])
        row.spacing = 12
        let stack = NSStackView(views:[title,subtitle,start,status,row])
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

    @objc func refresh() {
        check.isEnabled = false
        status.stringValue = t("Проверка обновлений…","Checking for updates…")
        var request = URLRequest(url:endpoint,cachePolicy:.reloadIgnoringLocalCacheData,timeoutInterval:12)
        request.setValue("RunnerBuilder-macOS",forHTTPHeaderField:"User-Agent")
        URLSession.shared.dataTask(with:request) { data,response,_ in
            let found = (response as? HTTPURLResponse)?.statusCode == 200 ? data.flatMap(latest) : nil
            DispatchQueue.main.async {
                self.check.isEnabled = true
                guard let package = found else {
                    self.status.stringValue = t("Не удалось проверить версию","Update check failed")
                    return
                }
                self.page = package.page
                self.link.title = t("Выпуск ","Release ") + package.version + " ↗"
                self.status.stringValue = package.newer ? t("Доступно обновление","Update available") :
                    t("Установлена актуальная версия","Up to date")
            }
        }.resume()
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
    let sample = #"""
    [{"tag_name":"builder-0.3.9","draft":false,"assets":[{"state":"uploaded","name":"RunnerBuilder.exe"}]},
     {"tag_name":"builder-0.3.7","draft":false,"assets":[
      {"state":"uploaded","name":"RunnerBuilder-0.3.7-macOS.pkg"},
      {"state":"uploaded","name":"RunnerBuilder-0.3.7-10-macOS.pkg"},
      {"state":"uploaded","name":"RunnerBuilder-0.3.7-9-macOS.pkg"}]}]
    """#
    let found = latest(Data(sample.utf8))!
    precondition(found.version == "0.3.7-10" && found.newer)
    precondition(found.page.absoluteString == releases + "/tag/builder-0.3.7")
    precondition(latest(Data()) == nil)
    print("macOS update tests passed")
} else {
    let app = NSApplication.shared
    let launcher = Launcher()
    app.setActivationPolicy(.regular)
    app.delegate = launcher
    app.run()
}
