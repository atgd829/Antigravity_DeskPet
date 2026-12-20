import AppKit

// Run only under --smoke-test. Exercise the actual bundle, event loop and menus
// without reading or writing the user's preferences.
@MainActor
func smokeTest(_ pet: PetController) {
    precondition(pet.panel.isVisible && !pet.panel.isOpaque && pet.bubble.panel.isVisible)
    precondition(pet.animation.frameCount == 62)
    let menu = pet.makeMenu()
    let actions = menu.item(withTitle: "指定动作")!.submenu!
    precondition(actions.numberOfItems == 8)
    for (index, pair) in Animation.actions.enumerated() {
        actions.performActionForItem(at: index)
        precondition(pet.animation.state == pair.0)
        let initial = pet.animation.image
        pet.animation.advance(0.18)
        precondition(initial !== pet.animation.image)
        pet.animation.advance(2)
        precondition(pet.animation.state == pair.0)
    }
    pet.animation.play("running_left")
    pet.animation.turnAround()
    precondition(pet.animation.speed > 0)
    pet.animation.advance(2)
    precondition(pet.animation.state == "idle_random_2")

    func select(_ title: String) {
        let current = pet.makeMenu()
        current.performActionForItem(at: current.indexOfItem(withTitle: title))
    }
    select("陪你工作")
    precondition(pet.animation.state == "working")
    select("安静休息")
    precondition(pet.animation.state == "idle")
    select("自由漫步")
    select("鼠标穿透")
    precondition(pet.panel.ignoresMouseEvents)
    select("鼠标穿透")
    precondition(!pet.panel.ignoresMouseEvents)
    select("隐藏小鸡")
    precondition(!pet.panel.isVisible && !pet.bubble.panel.isVisible)
    select("显示小鸡")
    precondition(pet.panel.isVisible)
    pet.drag(to: CGPoint(x: 150, y: 350))
    precondition(pet.dragging && pet.animation.state == "waiting")
    pet.releasePet(speed: CGPoint(x: 100, y: 200))
    precondition(!pet.dragging)

    var motion = Motion(area: CGRect(x: -800, y: 50, width: 800, height: 650))
    motion.resize(pet.animation.frameSize, baseline: pet.animation.baseline, scale: 1)
    motion.origin = CGPoint(x: -200, y: 450)
    motion.launch(CGPoint(x: 800, y: 0))
    var impact = Motion.Contact.none
    for _ in 0..<150 where motion.falling {
        impact = motion.step(1.0 / 60, walk: 0)
    }
    precondition(impact == .hardLanding && motion.origin.y == motion.floorY)
    precondition(motion.origin.x < -200)
    motion.resize(pet.animation.frameSize, baseline: pet.animation.baseline, scale: 0.65)
    precondition(motion.origin.y == motion.floorY)
    print("OK: launched app, 62 frames, 8 actions, modes, menu, click-through, drag, bounce and landing")
}
