import AppKit

private struct Preferences: Codable {
    var scale: CGFloat = 0.85
    var mode = "auto"
    var manual = "idle"
    var topmost = true
    var clickThrough = false
    var gravity = true
    var bubbles = true
    var position: CGPoint?
}

@MainActor
final class PetController: NSObject, NSMenuDelegate {
    let animation: Animation
    let panel: Overlay
    let bubble = SpeechBubble()
    private let sprite: PetView
    private let status = NSStatusBar.system.statusItem(withLength: NSStatusItem.squareLength)
    private let testing: Bool
    private var prefs = Preferences()
    private var motion: Motion
    private var lastTick = ProcessInfo.processInfo.systemUptime
    private var clock: Timer?
    private(set) var dragging = false

    init(resources: URL, screen: NSScreen, testing: Bool) throws {
        self.testing = testing
        animation = try Animation(resources: resources)
        motion = Motion(area: screen.visibleFrame)
        let view = PetView(frame: NSRect(origin: .zero, size: animation.frameSize))
        view.imageScaling = .scaleProportionallyUpOrDown
        view.image = animation.image
        sprite = view
        panel = Overlay(view: view)
        super.init()
        sprite.owner = self
        if !testing, let data = UserDefaults.standard.data(forKey: "preferences"),
           let saved = try? JSONDecoder().decode(Preferences.self, from: data) {
            prefs = saved
        }
        let icon = animation.image.copy() as? NSImage
        icon?.size = NSSize(width: 20, height: 20)
        status.button?.image = icon
        status.button?.toolTip = "蓝帽小鸡"
        let menu = NSMenu()
        menu.delegate = self
        status.menu = menu
        panel.title = "蓝帽小鸡"
        applyWindowOptions()
        resumeMode()
        resize()
        motion.origin = prefs.position ?? CGPoint(x: motion.area.maxX - motion.size.width - 110,
                                                  y: motion.floorY)
        screensChanged()
        show()
    }

    private func resumeMode() {
        animation.setMode(prefs.mode, manual: prefs.manual)
    }

    private func resize() {
        motion.resize(animation.frameSize, baseline: animation.baseline, scale: prefs.scale)
        panel.setContentSize(motion.size)
    }

    private func applyWindowOptions() {
        panel.level = prefs.topmost ? .floating : .normal
        panel.ignoresMouseEvents = prefs.clickThrough
        bubble.panel.level = panel.level
    }

    func screensChanged() {
        let oldFloor = motion.floorY
        let standing = motion.origin.y == oldFloor
        let screens = NSScreen.screens
        if let screen = screens.first(where: { $0.frame.contains(motion.center) }) ?? NSScreen.main {
            motion.area = screen.visibleFrame
        }
        if standing { motion.origin.y = motion.floorY }
        motion.clamp()
        if prefs.gravity && !dragging && !motion.falling && motion.origin.y > motion.floorY {
            motion.launch()
        }
        render()
    }

    func show() {
        render()
        panel.orderFrontRegardless()
        say("greet")
        if clock == nil {
            lastTick = ProcessInfo.processInfo.systemUptime
            let timer = Timer(timeInterval: 1.0 / 60, target: self, selector: #selector(tick),
                              userInfo: nil, repeats: true)
            timer.tolerance = 0.002
            RunLoop.main.add(timer, forMode: .common)
            clock = timer
        }
    }

    private func hide() {
        clock?.invalidate()
        clock = nil
        panel.orderOut(nil)
        bubble.panel.orderOut(nil)
    }

    func save() {
        guard !testing else { return }
        prefs.position = motion.origin
        if let data = try? JSONEncoder().encode(prefs) {
            UserDefaults.standard.set(data, forKey: "preferences")
        }
    }

    private func say(_ key: String) {
        guard prefs.bubbles, panel.isVisible, let text = Animation.phrase(key) else { return }
        bubble.show(text, near: motion)
    }

    func interact() {
        let action = ["waiting", "idle_random_2", "working", "idle_random_1"].randomElement()!
        animation.play(action)
        say(action)
    }

    func drag(to origin: CGPoint) {
        if !dragging {
            motion.stop()
            dragging = true
            animation.play("waiting", loops: .max)
        }
        motion.origin = origin
        if let screen = NSScreen.screens.first(where: { $0.frame.contains(motion.center) }) {
            motion.area = screen.visibleFrame
        }
        render()
    }

    func releasePet(speed: CGPoint) {
        dragging = false
        motion.clamp()
        if prefs.gravity { motion.launch(speed) }
        if !motion.falling {
            resumeMode()
            save()
        }
    }

    @objc private func tick() {
        let now = ProcessInfo.processInfo.systemUptime
        let dt = min(0.05, max(0, now - lastTick))
        lastTick = now
        if !dragging {
            switch motion.step(dt, walk: animation.speed) {
            case .none: break
            case .wall: animation.turnAround()
            case .landed:
                resumeMode()
                save()
            case .hardLanding:
                animation.play("failed")
                say("failed")
                save()
            }
        }
        animation.advance(dt)
        render()
    }

    private func render() {
        let point = NSPoint(x: motion.origin.x.rounded(), y: motion.origin.y.rounded())
        if panel.frame.origin != point { panel.setFrameOrigin(point) }
        if sprite.image !== animation.image { sprite.image = animation.image }
        bubble.update(near: motion, now: ProcessInfo.processInfo.systemUptime)
    }

    private enum Command {
        case visible, mode(String), action(String), scale(CGFloat)
        case drop, topmost, clickThrough, gravity, bubbles, quit
    }

    func makeMenu() -> NSMenu {
        let menu = NSMenu()
        menuNeedsUpdate(menu)
        return menu
    }

    func menuNeedsUpdate(_ menu: NSMenu) {
        menu.removeAllItems()
        func item(_ title: String, _ command: Command, _ checked: Bool = false, in parent: NSMenu) {
            let row = NSMenuItem(title: title, action: #selector(performCommand(_:)), keyEquivalent: "")
            row.representedObject = command
            row.target = self
            row.state = checked ? .on : .off
            parent.addItem(row)
        }
        func submenu(_ title: String) -> NSMenu {
            let child = NSMenu(title: title)
            let row = menu.addItem(withTitle: title, action: nil, keyEquivalent: "")
            row.submenu = child
            return child
        }
        item(panel.isVisible ? "隐藏小鸡" : "显示小鸡", .visible, in: menu)
        menu.addItem(.separator())
        for (name, title) in [("auto", "自由漫步"), ("companion_work", "陪你工作"), ("rest", "安静休息")] {
            item(title, .mode(name), prefs.mode == name, in: menu)
        }
        let actions = submenu("指定动作")
        for (key, title) in Animation.actions {
            item(title, .action(key), prefs.mode == "manual" && prefs.manual == key, in: actions)
        }
        let sizes = submenu("大小")
        for percent in [65, 85, 100, 125] {
            let scale = CGFloat(percent) / 100
            item("\(percent)%", .scale(scale), prefs.scale == scale, in: sizes)
        }
        menu.addItem(.separator())
        item("始终置顶", .topmost, prefs.topmost, in: menu)
        item("鼠标穿透", .clickThrough, prefs.clickThrough, in: menu)
        item("重力", .gravity, prefs.gravity, in: menu)
        item("气泡台词", .bubbles, prefs.bubbles, in: menu)
        item("回到屏幕底部", .drop, in: menu)
        menu.addItem(.separator())
        item("退出蓝帽小鸡", .quit, in: menu)
    }

    @objc private func performCommand(_ sender: NSMenuItem) {
        guard let command = sender.representedObject as? Command else { return }
        switch command {
        case .visible:
            if panel.isVisible { hide() } else { show() }
        case .mode(let mode):
            prefs.mode = mode
            resumeMode()
            say(mode)
        case .action(let key):
            prefs.mode = "manual"
            prefs.manual = key
            resumeMode()
            say(key)
        case .scale(let scale):
            prefs.scale = scale
            resize()
        case .topmost:
            prefs.topmost.toggle()
            applyWindowOptions()
        case .clickThrough:
            prefs.clickThrough.toggle()
            applyWindowOptions()
            if prefs.clickThrough && prefs.bubbles && panel.isVisible {
                bubble.show("可在菜单栏的小鸡图标关闭鼠标穿透", near: motion)
            }
        case .bubbles:
            prefs.bubbles.toggle()
            if !prefs.bubbles { bubble.panel.orderOut(nil) }
        case .gravity:
            prefs.gravity.toggle()
            if prefs.gravity { motion.launch() }
            else if motion.falling { motion.stop(); resumeMode() }
        case .drop:
            motion.drop()
            resumeMode()
        case .quit:
            NSApp.terminate(nil)
            return
        }
        render()
        save()
    }
}
