import SwiftUI
import UniformTypeIdentifiers

struct AndroidTarget: Identifiable {
    let id: String
    let state: String
    let model: String
    var ready: Bool { state == "device" }
    var wireless: Bool { id.contains(":") || id.contains("._adb-tls-connect.") }
    var caption: String {
        switch state {
        case "device": return t("Готово", "Ready")
        case "unauthorized": return t("Разрешите отладку на устройстве", "Allow debugging on device")
        case "offline": return t("Нет связи", "Offline")
        default: return state
        }
    }

    static func parse(_ output: String) -> [AndroidTarget] {
        let lines = output.split(whereSeparator: { $0.isNewline })
        guard let header = lines.firstIndex(where: { $0.hasPrefix("List of devices attached") }) else { return [] }
        return lines.suffix(from: header + 1).compactMap { line in
            let fields = line.split(whereSeparator: { $0.isWhitespace }).map(String.init)
            guard fields.count >= 2, fields[0] != "*", !fields[0].hasPrefix("adb:") else { return nil }
            let name = fields.first { $0.hasPrefix("model:") }?.dropFirst(6)
            return AndroidTarget(id: fields[0], state: fields[1],
                model: name.map { String($0).replacingOccurrences(of: "_", with: " ") } ?? "Android")
        }
    }
}

final class BuildSetup: ObservableObject {
    @Published var devices: [AndroidTarget] = []
    @Published var selected = ""
    @Published var local = false
    @Published var game = ""
    @Published var output = ""
    @Published var scanning = false
    @Published var error = ""
    @Published var busy = false
    @Published var log = ""
    @Published var phase = ""
    @Published var showLog = false
    @Published var adb: String?
    var serial: String { local ? "" : selected }
    var canStart: Bool {
        !busy && missing == "" && !game.isEmpty && !output.isEmpty &&
        (local || devices.contains { $0.ready && $0.id == selected })
    }
    func makeView(back: @escaping () -> Void) -> NSView {
        NSHostingView(rootView: DeviceScreen(setup: self, back: back))
    }
    func replaceDevices(_ text: String) {
        devices = AndroidTarget.parse(text)
        if !devices.contains(where: { $0.ready && $0.id == selected }) { selected = "" }
    }
    static func selfTest() {
        let setup = BuildSetup()
        setup.missing = ""; setup.game = "/game"; setup.output = "/out"
        precondition(!setup.canStart)
        setup.replaceDevices("* daemon started *\nList of devices attached\nABC device model:Pixel_8\nXYZ unauthorized\n10.0.0.2:4567 device model:Tablet")
        precondition(setup.devices.count == 3 && setup.devices[0].model == "Pixel 8")
        setup.selected = "XYZ"
        precondition(!setup.canStart)
        setup.selected = "10.0.0.2:4567"
        precondition(setup.canStart && setup.devices[2].wireless)
        setup.replaceDevices("List of devices attached\nABC device\n10.0.0.2:4567 offline")
        precondition(!setup.canStart && setup.selected.isEmpty)
        setup.local = true
        precondition(setup.canStart && setup.serial.isEmpty)
    }

    private static let brewBins = ["/opt/homebrew/bin", "/usr/local/bin"]
    private static func findADB() -> String? {
        let sdk = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Library/Android/sdk").path
        let paths = brewBins + [sdk + "/platform-tools"]
            + ["ANDROID_HOME", "ANDROID_SDK_ROOT"].compactMap { ProcessInfo.processInfo.environment[$0].map { $0 + "/platform-tools" } }
        return paths.map { $0 + "/adb" }.first { FileManager.default.isExecutableFile(atPath: $0) }
    }

    func scan() {
        guard !busy, !scanning, !local, !showLog else { return }
        adb = Self.findADB()
        guard let path = adb else { replaceDevices(""); return }
        scanning = true
        run(path, ["devices", "-l"], timeout: 10) { [weak self] code, text in
            guard let self = self else { return }
            self.scanning = false
            self.error = code == 0 ? "" : text
            self.replaceDevices(code == 0 ? text : "")
        }
    }

    // Drain stdout and stderr together off the UI thread, including long compiler logs.
    private func run(_ path: String, _ args: [String], input: String? = nil,
                     timeout: Double? = nil, stream: Bool = false,
                     done: @escaping (Int32, String) -> Void) {
        let task = Process()
        task.executableURL = URL(fileURLWithPath: path)
        task.arguments = args
        var env = ProcessInfo.processInfo.environment
        env["PATH"] = (Self.brewBins + ["/usr/bin","/bin","/usr/sbin","/sbin"]).joined(separator: ":")
        if let adb = adb { env["RUNNER_ADB_DIR"] = URL(fileURLWithPath: adb).deletingLastPathComponent().path }
        task.environment = env
        let pipe = Pipe()
        task.standardOutput = pipe
        task.standardError = pipe
        let stdin = Pipe()
        task.standardInput = stdin
        do { try task.run() } catch { done(-1, error.localizedDescription); return }
        if let input = input { stdin.fileHandleForWriting.write(Data((input + "\n").utf8)) }
        stdin.fileHandleForWriting.closeFile()
        if let timeout = timeout {
            DispatchQueue.main.asyncAfter(deadline: .now() + timeout) {
                if task.isRunning { task.terminate() }
            }
        }
        DispatchQueue.global(qos: .userInitiated).async {
            var pending = Data()
            while true {
                let bytes = pipe.fileHandleForReading.availableData
                pending.append(bytes)
                if stream, let end = pending.lastIndex(of: 10) {
                    let chunk = String(decoding: pending[...end], as: UTF8.self)
                    pending.removeSubrange(...end)
                    DispatchQueue.main.async {
                        self.log = String((self.log + chunk).suffix(24000))
                        if let stage = chunk.split(separator: "\n").last(where: { $0.hasPrefix("== ") }) {
                            self.phase = String(stage.dropFirst(3))
                        }
                    }
                }
                if bytes.isEmpty { break }
            }
            task.waitUntilExit()
            let text = String(decoding: pending, as: UTF8.self).trimmingCharacters(in: .whitespacesAndNewlines)
            DispatchQueue.main.async { done(task.terminationStatus, text) }
        }
    }

    private func begin(_ title: String) {
        busy = true
        NSApp.keyWindow?.standardWindowButton(.closeButton)?.isEnabled = false
        log = ""
        phase = title
        showLog = true
    }
    private func finish(_ message: String, _ tail: String) {
        busy = false
        NSApp.windows.first(where: { $0.title.hasPrefix("RunnerBuilder ") })?.standardWindowButton(.closeButton)?.isEnabled = true
        phase = message
        log += tail
    }
    func build() {
        guard canStart else { return }
        let target = serial
        begin(t("Подготовка сборки…", "Preparing build…"))
        run("/bin/bash", [scriptPath, "--gui", game, output, target, russian ? "ru" : "en"], stream: true) { code, tail in
            let message: String
            if code == 0 {
                message = target.isEmpty ? t("APK и ZIP готовы", "APK and ZIP ready") : t("Установка завершена", "Installed")
            } else if code == 130 {
                message = t("Отменено", "Cancelled")
            } else if self.log.contains("APK_READY ") {
                message = t("APK готов, установка не удалась", "APK ready, installation failed")
            } else {
                message = t("Ошибка. Проверьте журнал", "Failed. Check the log")
            }
            self.finish(message, tail)
        }
    }

    private var scriptPath: String {
        Bundle.main.resourceURL!.appendingPathComponent("RunnerBuilder/RunnerBuilder.command").path
    }
    private var toolMode: String { local ? "local" : "ADB" }
    private var probeID = 0
    @Published var missing: String?
    @Published var probeFailed = false
    var names: String {
        let titles = ["android-platform-tools":"ADB", "android-ndk":"Android NDK", "python":"Python 3", "llvm":"LLVM"]
        return (missing ?? "").split(separator: " ").map { titles[String($0)] ?? String($0) }.joined(separator: ", ")
    }
    func probe() {
        guard !busy else { return }
        probeID += 1
        let request = probeID
        missing = nil
        probeFailed = false
        adb = Self.findADB()
        run("/bin/bash", [scriptPath, "--probe", game, toolMode], timeout: 15) { code, text in
            guard request == self.probeID else { return }
            guard code == 0, let result = text.split(separator: "\n").last,
                  result == "TOOLS" || result.hasPrefix("TOOLS ") else {
                self.probeFailed = true
                return
            }
            self.missing = String(result.dropFirst(5)).trimmingCharacters(in: .whitespaces)
        }
    }

    private static var brewInstalled: Bool {
        brewBins.contains { FileManager.default.isExecutableFile(atPath: $0 + "/brew") }
    }
    @Published private(set) var waitingForBrew = false
    private var cancelMarker: URL?

    func stopWaiting() {
        guard let marker = cancelMarker else { return }
        do {
            try Data().write(to: marker, options: .atomic)
            phase = t("Остановка настройки…", "Stopping setup…")
        } catch { log += "\n" + error.localizedDescription }
    }

    func installTools() {
        guard !busy, let packages = missing, !packages.isEmpty else { return }
        let alert = NSAlert()
        let needsBrew = !Self.brewInstalled
        if needsBrew {
            #if arch(arm64)
            alert.messageText = t("Установить Homebrew и компоненты?", "Install Homebrew and tools?")
            alert.informativeText = t(
                "Сначала macOS предложит установить Command Line Tools, если их нет, и Homebrew (169 МБ). Может потребоваться пароль администратора. Закройте установщик после завершения. Затем RunnerBuilder установит следующие пакеты.",
                "macOS will ask to install Command Line Tools if needed and Homebrew (169 MB). Administrator approval may be required. Close Installer when finished. RunnerBuilder will then install the following packages.")
            #else
            alert.messageText = t("Нужен Homebrew", "Homebrew required")
            alert.informativeText = t("Новый установщик Homebrew доступен только на Apple Silicon. На Intel можно использовать ранее установленный Homebrew или указать готовые инструменты.",
                                      "The new Homebrew installer requires Apple Silicon. On Intel, use an existing Homebrew installation or preinstalled tools.")
            alert.runModal()
            return
            #endif
        } else {
            alert.messageText = t("Установить компоненты через Homebrew?", "Install tools with Homebrew?")
        }
        alert.informativeText += "\n\n" + names + "\n\nAndroid SDK Terms\nhttps://developer.android.com/studio/terms"
        alert.addButton(withTitle: t("Принимаю, установить", "Accept and install"))
        alert.addButton(withTitle: t("Отмена", "Cancel"))
        alert.addButton(withTitle: t("Условия", "Terms"))
        let choice = alert.runModal()
        if choice == .alertThirdButtonReturn { NSWorkspace.shared.open(URL(string:"https://developer.android.com/studio/terms")!) }
        guard choice == .alertFirstButtonReturn else { return }
        begin(t("Установка компонентов…", "Installing tools…"))
        guard needsBrew else { installPackages(packages); return }

        let script = Bundle.main.resourceURL!.appendingPathComponent("Homebrew.sh")
        let marker = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        cancelMarker = marker
        waitingForBrew = true
        run("/bin/bash", [script.path, russian ? "ru" : "en", marker.path], stream: true) { code, tail in
            self.waitingForBrew = false
            self.cancelMarker = nil
            let stopped = FileManager.default.fileExists(atPath: marker.path)
            if stopped { try? FileManager.default.removeItem(at: marker) }
            guard code == 0, !stopped, Self.brewInstalled else {
                let cancelled = code == 130 || stopped
                self.finish(cancelled ? t("Настройка остановлена", "Setup stopped") :
                    t("Не удалось установить Homebrew", "Homebrew installation failed"), tail)
                return
            }
            self.log += tail
            self.installPackages(packages)
        }
    }

    private func installPackages(_ packages: String) {
        phase = t("Установка компонентов…", "Installing tools…")
        run("/bin/bash", [scriptPath, "--install-tools", game, toolMode, packages], stream: true) { code, tail in
            self.finish(code == 0 ? t("Установка завершена", "Installation finished") : t("Ошибка установки", "Installation failed"), tail)
            self.probe()
            if code == 0 { self.showLog = false; self.scan() }
        }
    }

    func wireless(_ address: String, code: String) {
        guard let path = adb, !busy else { return }
        let pairing = !code.isEmpty
        begin(pairing ? t("Сопряжение…", "Pairing…") : t("Подключение…", "Connecting…"))
        run(path, [pairing ? "pair" : "connect", address], input: pairing ? code : nil, timeout: 30) { status, text in
            let ok = status == 0 && text.contains(pairing ? "Successfully paired" : "connected to")
            self.finish(ok ? t("Готово", "Done") : t("Проверьте адрес и порт", "Check the address and port"), text)
            if ok && !pairing { self.showLog = false; self.scan() }
            if ok && pairing { self.phase = t("Сопряжено. Подключитесь по порту отладки.", "Paired. Connect using the debugging port.") }
        }
    }
}

private struct DeviceScreen: View {
    @ObservedObject var setup: BuildSetup
    let back: () -> Void
    @State private var wifi = false
    @State private var address = ""
    @State private var code = ""
    private let timer = Timer.publish(every: 3, on: .main, in: .common).autoconnect()
    private let accent = Color(red: 0.88, green: 0.1, blue: 0.18)

    var body: some View {
        VStack(spacing: 0) {
            HStack {
                Button(action: back) { Image(systemName: "chevron.left") }
                    .disabled(setup.busy).help(t("Назад", "Back"))
                Text(t("Устройства и сборка", "Devices and build")).font(.title2.bold())
                Spacer()
                Text("RunnerBuilder").font(.headline).foregroundColor(accent)
            }.padding(.horizontal, 24).frame(height: 62)
            Divider()
            if setup.showLog { progress } else { configuration }
        }
        .frame(width: 640, height: 582)
        .onAppear { setup.probe(); setup.scan() }
        .onReceive(timer) { _ in if !wifi { setup.scan() } }
        .sheet(isPresented: $wifi) { connectForm }
    }

    private var configuration: some View {
        VStack(alignment: .leading, spacing: 14) {
            Picker("", selection: $setup.local) {
                Text(t("Установить через ADB", "Install via ADB")).tag(false)
                Text(t("Только APK + ZIP", "APK + ZIP only")).tag(true)
            }.labelsHidden().pickerStyle(.segmented)
                .onChange(of: setup.local) { _ in setup.probe(); setup.scan() }
                .onChange(of: setup.game) { _ in setup.probe() }
            if setup.local {
                VStack(spacing: 12) {
                    Image(systemName: "archivebox").font(.system(size: 36)).foregroundColor(accent)
                    Text(t("Сохранить на Mac", "Save to this Mac")).font(.headline)
                    Text(t("APK и архив игры можно перенести позже. Подключать устройство не нужно.",
                           "Transfer the APK and game archive later. No connected device required."))
                        .foregroundColor(.secondary).multilineTextAlignment(.center).frame(maxWidth: 380)
                }.frame(maxWidth: .infinity, maxHeight: .infinity)
            } else {
                deviceList
            }
            HStack {
                if let missing = setup.missing {
                    if missing.isEmpty {
                        Label(t("Компоненты готовы", "Tools ready"), systemImage: "checkmark.circle.fill")
                            .foregroundColor(.green)
                    } else {
                        Text(t("Нужны ", "Missing ") + setup.names).lineLimit(2)
                        Button(t("Установить…", "Install…"), action: setup.installTools)
                    }
                } else {
                    Text(setup.probeFailed ? t("Проверка не удалась", "Check failed") : t("Проверка компонентов…", "Checking tools…"))
                }
                Spacer()
                Button(t("Проверить", "Check")) { setup.probe(); setup.scan() }
            }.font(.callout)
            Divider()
            pathRow(t("Игра", "Game"), setup.game, false)
            pathRow(t("Результат", "Output"), setup.output, true)
            Divider()
            HStack {
                Text(hint).font(.callout).foregroundColor(.secondary).lineLimit(2)
                Spacer()
                Button(setup.local ? t("Собрать APK + ZIP", "Build APK + ZIP") :
                       t("Собрать и установить", "Build and install")) { setup.build() }
                    .buttonStyle(.borderedProminent).tint(accent).controlSize(.large)
                    .disabled(!setup.canStart)
            }.frame(height: 42)
        }.padding(24)
    }

    private var hint: String {
        if !setup.local && setup.selected.isEmpty { return t("Выберите доступное устройство", "Select a ready device") }
        if setup.game.isEmpty || setup.output.isEmpty { return t("Укажите источник игры и папку результата", "Choose a game source and output folder") }
        return setup.local ? t("Без установки", "No installation") : setup.selected
    }

    private var deviceList: some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack {
                Text(t("Устройства ADB", "ADB devices")).font(.headline)
                if setup.scanning { ProgressView().controlSize(.small) }
                Spacer()
                Button("Wi-Fi…") { wifi = true }.disabled(setup.adb == nil)
                Button(action: setup.scan) { Label(t("Обновить", "Refresh"), systemImage: "arrow.clockwise") }
                    .disabled(setup.scanning)
            }
            GroupBox {
                if setup.devices.isEmpty {
                    VStack(spacing: 9) {
                        Image(systemName: "ipad").font(.system(size: 31)).foregroundColor(.secondary)
                        if setup.adb == nil {
                            Text(t("ADB не найден", "ADB not found")).font(.headline)
                            Text(t("Установите компоненты ниже или выберите «Только APK + ZIP».",
                                   "Install the tools below or select APK + ZIP only."))
                        } else {
                            Text(t("Нет подключённых устройств", "No devices connected")).font(.headline)
                            Text(setup.error.isEmpty ?
                                t("Включите отладку по USB, подключите планшет и подтвердите доступ на его экране. Можно подключиться по Wi-Fi.",
                                  "Enable USB debugging, connect your device and allow this Mac on its screen. You can also use Wi-Fi.") : setup.error)
                        }
                    }.multilineTextAlignment(.center).foregroundColor(.secondary)
                        .padding(.horizontal, 38).frame(maxWidth: .infinity, maxHeight: .infinity)
                } else {
                    ScrollView {
                        VStack(spacing: 4) {
                            ForEach(setup.devices) { item in deviceRow(item) }
                        }.padding(4)
                    }.frame(maxWidth: .infinity, maxHeight: .infinity)
                }
            }
        }
    }

    private func deviceRow(_ item: AndroidTarget) -> some View {
        let picked = setup.selected == item.id
        return Button(action: { setup.selected = item.id }) {
            HStack(spacing: 12) {
                Image(systemName: picked ? "checkmark.circle.fill" : "circle")
                    .foregroundColor(picked ? accent : .secondary).font(.title2)
                VStack(alignment: .leading, spacing: 4) {
                    Text(item.model).font(.headline).lineLimit(1)
                    Text(item.id).font(.system(.caption, design: .monospaced)).lineLimit(1)
                        .truncationMode(.middle).foregroundColor(.secondary)
                }
                Spacer()
                Image(systemName: item.wireless ? "wifi" : "cable.connector")
                Text(item.caption).foregroundColor(item.ready ? .green : .orange).fixedSize()
            }.padding(10).background(picked ? accent.opacity(0.09) : Color.clear)
                .cornerRadius(7).contentShape(Rectangle())
        }.buttonStyle(.plain).disabled(!item.ready).help(item.id)
    }

    private func pathRow(_ title: String, _ path: String, _ output: Bool) -> some View {
        HStack {
            Text(title).font(.headline).frame(width: 94, alignment: .leading)
            Text(path.isEmpty ? (output ? t("Папка на Mac", "Folder on Mac") : t("Папка GOG, установщик или ZIP", "GOG folder, setup folder or ZIP")) : path)
                .lineLimit(1).truncationMode(.middle).foregroundColor(.secondary).help(path)
            Spacer()
            Button(t("Выбрать…", "Choose…")) {
                let panel = NSOpenPanel()
                panel.canChooseDirectories = true
                panel.canChooseFiles = !output
                panel.canCreateDirectories = output
                if !output { panel.allowedContentTypes = [.zip] }
                panel.title = title
                if panel.runModal() == .OK, let url = panel.url {
                    if output { setup.output = url.path } else { setup.game = url.path }
                }
            }
        }.frame(height: 30)
    }

    private var progress: some View {
        VStack(alignment: .leading, spacing: 14) {
            HStack {
                if setup.busy { ProgressView().controlSize(.small) }
                Text(setup.phase).font(.headline).lineLimit(2)
            }
            ScrollViewReader { reader in
                ScrollView {
                    Text(setup.log).font(.system(.caption, design: .monospaced)).textSelection(.enabled)
                        .frame(maxWidth: .infinity, alignment: .leading).padding(10)
                    Color.clear.frame(height: 1).id("end")
                }.background(Color(nsColor: .textBackgroundColor)).cornerRadius(8)
                    .onChange(of: setup.log) { _ in reader.scrollTo("end") }
            }
            HStack {
                Button(t("К настройкам сборки", "Back to setup")) {
                    setup.showLog = false
                    setup.probe()
                    setup.scan()
                }.disabled(setup.busy)
                Spacer()
                if setup.waitingForBrew {
                    Button(t("Не продолжать", "Stop setup"), action: setup.stopWaiting)
                        .help(t("Не устанавливать следующие пакеты. Закройте системный установщик отдельно.",
                                "Skip remaining packages. Close the system installer separately."))
                } else if !setup.output.isEmpty {
                    Button(t("Открыть папку", "Open folder")) {
                        NSWorkspace.shared.open(URL(fileURLWithPath: setup.output))
                    }
                }
            }
        }.padding(24)
    }

    private var connectForm: some View {
        VStack(alignment: .leading, spacing: 14) {
            Text(t("Отладка по Wi-Fi", "Wireless debugging")).font(.title2.bold())
            Text(t("Для сопряжения введите адрес с портом и код из окна сопряжения. Затем подключитесь по адресу с основного экрана отладки, оставив код пустым.",
                   "Pair using the address, port and code from the pairing dialog. Then connect using the address and port on the main debugging screen with the code blank."))
                .fixedSize(horizontal: false, vertical: true)
            TextField("IP:port", text: $address)
            SecureField(t("Код сопряжения", "Pairing code"), text: $code)
            HStack {
                Button(t("Отмена", "Cancel")) { code = ""; wifi = false }
                Spacer()
                Button(code.isEmpty ? t("Подключить", "Connect") : t("Сопрячь", "Pair")) {
                    wifi = false
                    setup.wireless(address, code: code)
                    code = ""; address = ""
                }.disabled(!address.contains(":") || address.hasPrefix("-") || address.contains(" "))
            }
        }.padding(24).frame(width: 420)
    }
}
