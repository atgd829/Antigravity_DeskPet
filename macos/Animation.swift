import AppKit

final class Animation {
    static let actions: [(String, String)] = [
        ("idle", "待机呼吸"), ("running_left", "向左小跑"),
        ("running_right", "向右小跑"), ("working", "专注工作"),
        ("waiting", "拍屏求关注"), ("failed", "跌倒爬起"),
        ("idle_random_1", "打盹惊醒"), ("idle_random_2", "打哈欠伸懒腰")
    ]

    private struct Config: Decodable {
        let frameSize: [Int]
        let baselineOffset: CGFloat
        let states: [String: State]
    }

    private struct State: Decodable {
        let frameDir: String
        let fps: Double
        let minLoops, maxLoops: Int
        let speedX: CGFloat
        let weight: Int
    }

    private struct Clip {
        let key: String
        let info: State
        let images: [NSImage]
    }

    private struct AssetError: LocalizedError {
        let path: String
        var errorDescription: String? { "桌宠动画资源缺失或格式错误（\(path)）" }
    }

    let frameSize: CGSize
    let baseline: CGFloat
    let frameCount: Int
    private let clips: [String: Clip]
    private var current: Clip
    private var index = 0
    private var elapsed: TimeInterval = 0
    private var loopsLeft = 2
    private var mode = "auto"
    private var manualState = "idle"

    var image: NSImage { current.images[index] }
    var state: String { current.key }
    var speed: CGFloat { current.info.speedX }

    init(resources: URL) throws {
        let url = resources.appendingPathComponent("config/animations.json")
        let decoder = JSONDecoder()
        decoder.keyDecodingStrategy = .convertFromSnakeCase
        let config = try decoder.decode(Config.self, from: Data(contentsOf: url))
        let size = config.frameSize
        guard size.count == 2, size[0] > 0, size[1] > 0,
              config.baselineOffset >= 0, config.baselineOffset < CGFloat(size[1]) else {
            throw AssetError(path: url.lastPathComponent)
        }
        let dimensions = CGSize(width: CGFloat(size[0]), height: CGFloat(size[1]))
        var loaded: [String: Clip] = [:]
        for (key, _) in Self.actions {
            guard let info = config.states[key], info.frameDir == "frames/\(key)",
                  info.fps > 0, info.fps <= 240, info.minLoops > 0,
                  info.maxLoops >= info.minLoops, (0...1_000_000).contains(info.weight) else {
                throw AssetError(path: "animations.json / \(key)")
            }
            let dir = resources.appendingPathComponent(info.frameDir, isDirectory: true)
            let files = try FileManager.default.contentsOfDirectory(
                at: dir, includingPropertiesForKeys: nil, options: .skipsHiddenFiles
            ).filter { $0.pathExtension.lowercased() == "png" }
             .sorted { $0.lastPathComponent < $1.lastPathComponent }
            guard !files.isEmpty else { throw AssetError(path: info.frameDir) }
            let frames = try files.map { file -> NSImage in
                let data = try Data(contentsOf: file)
                guard let bitmap = NSBitmapImageRep(data: data),
                      bitmap.pixelsWide == size[0], bitmap.pixelsHigh == size[1],
                      bitmap.hasAlpha, let pixels = bitmap.cgImage else {
                    throw AssetError(path: "\(info.frameDir)/\(file.lastPathComponent)")
                }
                return NSImage(cgImage: pixels, size: dimensions)
            }
            loaded[key] = Clip(key: key, info: info, images: frames)
        }
        guard let idle = loaded["idle"] else { throw AssetError(path: "frames/idle") }
        frameSize = dimensions
        baseline = config.baselineOffset
        frameCount = loaded.values.reduce(0) { $0 + $1.images.count }
        clips = loaded
        current = idle
    }

    func setMode(_ mode: String, manual: String) {
        self.mode = mode
        manualState = clips[manual] == nil ? "idle" : manual
        switch mode {
        case "manual": play(manualState, loops: .max)
        case "companion_work": play("working", loops: 3)
        case "rest": play("idle", loops: 3)
        default: play("idle", loops: 2)
        }
    }

    // Temporary actions return to the selected mode after their last frame.
    func play(_ key: String, loops: Int = 1) {
        guard let clip = clips[key] ?? clips["idle"] else { return }
        current = clip
        loopsLeft = max(1, loops)
        elapsed = 0
        index = 0
    }

    func turnAround() {
        switch state {
        case "running_left": play("running_right", loops: loopsLeft)
        case "running_right": play("running_left", loops: loopsLeft)
        default: break
        }
    }

    func advance(_ dt: TimeInterval) {
        guard dt > 0, dt.isFinite else { return }
        let duration = 1.0 / current.info.fps
        elapsed += min(dt, 60)
        while elapsed >= duration {
            elapsed -= duration
            index += 1
            if index == current.images.count {
                index = 0
                loopsLeft -= 1
                if loopsLeft == 0 {
                    chooseNext()
                    return
                }
            }
        }
    }

    private func chooseNext() {
        let options: [(String, Int)]
        switch mode {
        case "manual":
            play(manualState, loops: .max)
            return
        case "companion_work":
            options = [("working", 65), ("idle", 20), ("idle_random_2", 10), ("waiting", 5)]
        case "rest":
            options = [("idle", 55), ("idle_random_1", 28), ("idle_random_2", 17)]
        default:
            if state == "running_left" || state == "running_right" {
                options = [("idle", 1)]
            } else {
                options = clips.values.map { ($0.key, $0.info.weight) }
            }
        }
        let total = options.reduce(0) { $0 + $1.1 }
        var draw = Int.random(in: 0..<max(1, total))
        for (key, weight) in options {
            draw -= weight
            if draw < 0, let info = clips[key]?.info {
                play(key, loops: Int.random(in: info.minLoops...info.maxLoops))
                return
            }
        }
        play("idle")
    }

    private static let phrases = [
        "greet": ["啾~ 我来陪你啦！", "今天也要元气满满哦~", "啾啾！随时喊我！"],
        "working": ["认真搬砖中...", "加油加油！啾~", "我在帮你盯着屏幕~"],
        "waiting": ["看我看我！(拍屏幕)", "啾~ 在忙吗？", "摸摸头嘛~"],
        "failed": ["哎呀！摔了个跟头...", "呜哇好晕~ 爬起来！", "没事没事，我滚回来了~"],
        "idle_random_1": ["呼...呼... 哎呀惊醒了！", "差点睡着了啾..."],
        "idle_random_2": ["哈啊—— 伸个大懒腰~", "舒展一下翅膀！"],
        "companion_work": ["开启陪你工作模式！"],
        "rest": ["进入安静休息模式~"],
        "auto": ["恢复自由漫步模式~"]
    ]

    static func phrase(_ key: String) -> String? {
        phrases[key]?.randomElement()
    }
}
