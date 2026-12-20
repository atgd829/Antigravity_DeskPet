import Foundation

// AppKit uses points and a bottom-left origin. Keep the feet aligned to the
// visible work area as the pet is resized or moved between displays.
struct Motion {
    enum Contact { case none, wall, landed, hardLanding }

    var origin = CGPoint.zero
    var size = CGSize.zero
    var baseline: CGFloat = 0
    var area: CGRect
    private var velocity = CGPoint.zero
    private(set) var falling = false

    init(area: CGRect) { self.area = area }

    var floorY: CGFloat { area.minY - baseline }
    var center: CGPoint {
        CGPoint(x: origin.x + size.width / 2, y: origin.y + size.height / 2)
    }
    private var right: CGFloat { area.maxX - size.width }
    private var top: CGFloat { area.maxY - size.height }

    mutating func resize(_ frame: CGSize, baseline offset: CGFloat, scale: CGFloat) {
        let oldCenterX = center.x
        let feet = origin.y + baseline
        size = CGSize(width: (frame.width * scale).rounded(), height: (frame.height * scale).rounded())
        baseline = (offset * scale).rounded()
        origin = CGPoint(x: oldCenterX - size.width / 2, y: feet - baseline)
        clamp()
    }

    mutating func clamp() {
        origin.x = max(area.minX, min(right, origin.x))
        origin.y = max(floorY, min(top, origin.y))
    }

    mutating func stop() {
        velocity = .zero
        falling = false
    }

    mutating func drop() {
        stop()
        origin.y = floorY
        clamp()
    }

    mutating func launch(_ speed: CGPoint = .zero) {
        clamp()
        velocity.x = max(-900, min(900, speed.x))
        velocity.y = max(-900, min(900, speed.y))
        falling = origin.y > floorY || velocity.y > 0
    }

    mutating func step(_ seconds: TimeInterval, walk: CGFloat) -> Contact {
        let dt = CGFloat(seconds)
        if !falling {
            origin.x += walk * dt
            let hit = (walk < 0 && origin.x <= area.minX) || (walk > 0 && origin.x >= right)
            clamp()
            return hit ? .wall : .none
        }
        velocity.y -= 1900 * dt
        origin.x += velocity.x * dt
        origin.y += velocity.y * dt
        velocity.x *= pow(0.985, dt * 60)
        if origin.x < area.minX || origin.x > right { velocity.x *= -0.55 }
        if origin.y > top { velocity.y = -abs(velocity.y) * 0.35 }
        if origin.y <= floorY {
            let hard = velocity.y <= -620
            drop()
            return hard ? .hardLanding : .landed
        }
        clamp()
        return .none
    }
}
