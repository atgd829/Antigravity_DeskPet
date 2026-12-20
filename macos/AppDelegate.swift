import AppKit

@main
@MainActor
final class AppDelegate: NSObject, NSApplicationDelegate {
    static func main() {
        let app = NSApplication.shared
        let delegate = AppDelegate()
        app.setActivationPolicy(.accessory)
        app.delegate = delegate
        withExtendedLifetime(delegate) { app.run() }
    }

    private var pet: PetController?
    private let testing = CommandLine.arguments.contains("--smoke-test")

    func applicationDidFinishLaunching(_ notification: Notification) {
        do {
            guard let resources = Bundle.main.resourceURL, let screen = NSScreen.main else {
                throw NSError(domain: "ChickDeskPet", code: 1, userInfo: [
                    NSLocalizedDescriptionKey: "没有找到桌面或应用资源。"
                ])
            }
            let controller = try PetController(resources: resources, screen: screen, testing: testing)
            pet = controller
            if testing {
                DispatchQueue.main.asyncAfter(deadline: .now() + 0.5) {
                    smokeTest(controller)
                    exit(EXIT_SUCCESS)
                }
            }
        } catch {
            if testing {
                fputs("Launch failed: \(error)\n", stderr)
            } else {
                let alert = NSAlert(error: error)
                alert.messageText = "蓝帽小鸡无法启动"
                alert.runModal()
            }
            exit(EXIT_FAILURE)
        }
    }

    func applicationDidChangeScreenParameters(_ notification: Notification) {
        pet?.screensChanged()
    }

    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows flag: Bool) -> Bool {
        pet?.show()
        return true
    }

    func applicationWillTerminate(_ notification: Notification) {
        pet?.save()
    }
}
