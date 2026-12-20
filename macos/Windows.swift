import AppKit

final class Overlay: NSPanel {
    init(view: NSView) {
        super.init(contentRect: view.bounds, styleMask: [.borderless, .nonactivatingPanel],
                   backing: .buffered, defer: false)
        contentView = view
        backgroundColor = .clear
        isOpaque = false
        hasShadow = false
        hidesOnDeactivate = false
        isMovable = false
        isReleasedWhenClosed = false
        level = .floating
        collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary, .ignoresCycle]
    }
}

final class PetView: NSImageView {
    weak var owner: PetController?
    private var start: CGPoint?
    private var offset = CGPoint.zero
    private var samples: [(time: TimeInterval, point: CGPoint)] = []

    override func acceptsFirstMouse(for event: NSEvent?) -> Bool { true }

    override func mouseDown(with event: NSEvent) {
        if event.modifierFlags.contains(.control) {
            rightMouseDown(with: event)
            return
        }
        if event.clickCount == 2 {
            owner?.interact()
            return
        }
        guard let window = window else { return }
        let point = window.convertPoint(toScreen: event.locationInWindow)
        start = point
        offset = event.locationInWindow
        samples = [(event.timestamp, point)]
    }

    override func mouseDragged(with event: NSEvent) {
        guard let start = start else { return }
        let point = NSEvent.mouseLocation
        if owner?.dragging == false && hypot(start.x - point.x, start.y - point.y) < 3 { return }
        owner?.drag(to: CGPoint(x: point.x - offset.x, y: point.y - offset.y))
        samples.append((event.timestamp, point))
        samples.removeAll { event.timestamp - $0.time > 0.10 }
    }

    override func mouseUp(with event: NSEvent) {
        start = nil
        guard owner?.dragging == true else { return }
        let end = NSEvent.mouseLocation
        var speed = CGPoint.zero
        if let first = samples.first, event.timestamp - first.time <= 0.16 {
            let factor = 0.45 / CGFloat(max(0.016, event.timestamp - first.time))
            speed = CGPoint(x: (end.x - first.point.x) * factor, y: (end.y - first.point.y) * factor)
        }
        owner?.releasePet(speed: speed)
    }

    override func rightMouseDown(with event: NSEvent) {
        if let menu = owner?.makeMenu() {
            NSMenu.popUpContextMenu(menu, with: event, for: self)
        }
    }
}

@MainActor
final class SpeechBubble {
    private let text = NSTextField(labelWithString: "")
    let panel: Overlay
    private var deadline: TimeInterval = 0

    init() {
        let background = NSView(frame: NSRect(x: 0, y: 0, width: 180, height: 32))
        background.wantsLayer = true
        background.layer?.cornerRadius = 14
        background.layer?.backgroundColor = NSColor(calibratedRed: 1, green: 0.98, blue: 0.93, alpha: 0.98).cgColor
        background.layer?.borderColor = NSColor(calibratedRed: 0.85, green: 0.76, blue: 0.67, alpha: 1).cgColor
        background.layer?.borderWidth = 1
        panel = Overlay(view: background)
        panel.ignoresMouseEvents = true
        text.font = .systemFont(ofSize: 13, weight: .medium)
        text.textColor = NSColor(calibratedRed: 0.27, green: 0.19, blue: 0.14, alpha: 1)
        background.addSubview(text)
    }

    func show(_ message: String, near pet: Motion) {
        text.stringValue = message
        text.sizeToFit()
        let size = text.frame.size
        panel.setContentSize(NSSize(width: size.width + 24, height: size.height + 14))
        text.setFrameOrigin(NSPoint(x: 12, y: 7))
        deadline = ProcessInfo.processInfo.systemUptime + 2.6
        reposition(near: pet)
        panel.orderFrontRegardless()
    }

    func update(near pet: Motion, now: TimeInterval) {
        guard panel.isVisible else { return }
        if now >= deadline { panel.orderOut(nil) }
        else { reposition(near: pet) }
    }

    private func reposition(near pet: Motion) {
        let size = panel.frame.size
        let above = pet.origin.y + pet.size.height + 2
        let below = pet.origin.y - size.height - 2
        let y = above + size.height <= pet.area.maxY ? above : below
        let x = min(pet.center.x - size.width / 2, pet.area.maxX - size.width)
        let point = NSPoint(x: max(pet.area.minX, x.rounded()), y: max(pet.area.minY, y.rounded()))
        if panel.frame.origin != point { panel.setFrameOrigin(point) }
    }
}
