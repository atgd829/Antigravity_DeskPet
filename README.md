# 蓝帽小鸡桌面宠物 (Chick Plush Desk Pet)

一只穿戴蓝帽白蕾丝花边、粉色小蝴蝶结的毛绒小鸡桌面宠物，包含完整的 62 帧动作素材与基于 Win32 原生透明分层窗口构建的桌面宠物程序。

---

## 系统兼容性说明（Windows & 苹果电脑 macOS）

### 1. Windows（Windows 10 / 11）— 原生支持，开箱即用
- 本程序专为 Windows 桌面环境开发，已适配高 DPI 屏幕与任务栏工作区。
- 依赖环境：Python 3.9+、`pillow`、`numpy`、`pywin32`。

### 2. 苹果电脑（macOS，Intel / Apple Silicon）— **当前程序代码不能直接运行**
> **结论：当前版本的代码仅支持 Windows，无法在 macOS 上直接启动运行。**

#### 为什么苹果电脑不能直接运行？
为了追求接近商业桌面宠物的顺滑抗锯齿、不占任务栏、原生系统托盘与低开销效果，本项目的底层窗口和系统集成直接使用了 Windows 原生 Win32 API（不依赖大型跨平台 GUI 框架）：
- `pet/win32_window.py`：调用 `UpdateLayeredWindow`、`CreateDIBSection`、`WS_EX_LAYERED` 实现 32-bit 逐像素透明窗口与气泡窗；
- `pet/tray.py`：调用 `Shell_NotifyIcon` 实现 Windows 右下角系统托盘图标与原生弹出菜单；
- `pet/physics.py`：调用 `win32api.MonitorFromPoint` 检测 Windows 任务栏工作区边界；
- `main.py`：调用 `CreateMutexW` 实现单实例防双开，并使用 Win32 消息循环（`PeekMessage` / `DispatchMessage`）。

以上模块依赖 `pywin32` 与 Windows DLL（`user32.dll`、`gdi32.dll`、`kernel32.dll`），在 macOS 上不存在对应接口，因此在 Mac 上执行 `python main.py` 会直接报错（找不到 `win32api` / `win32gui`）。

#### macOS 用户如何使用本项目？
1. **素材完全通用（Mac 可直接使用）**：
   - `boards/` 中的两张 4×8 透明动作图板、`frames/` 中的 62 帧 184×184 透明 PNG 序列、`previews/` 中的 GIF 动图，以及 `config/animations.json` 均为跨平台通用标准格式，可直接用于任何 macOS 桌宠工具（如 Shimeji、Electron / Tauri / Swift / PySide6 项目）。
2. **如果要移植为 macOS 可运行版**：
   - 架构上已将核心逻辑解耦：`pet/state_machine.py`（状态机）和 `config/animations.json`（动作配置）是纯 Python 逻辑，**无需修改即可在 macOS 复用**；
   - 只需新增一套 macOS 适配层（例如用 **PySide6 / PyQt6** 的 `Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint` + `Qt.WA_TranslucentBackground` + `QSystemTrayIcon`，或用 **PyObjC / Swift** 的 `NSWindow` + `NSStatusBar`）替代 `pet/win32_window.py`、`pet/tray.py` 和 `pet/physics.py` 中的屏幕底栏检测即可。

---

## 功能特性

- **32-bit 真 Alpha 逐像素透明渲染**：基于 Win32 `UpdateLayeredWindow` + 预乘 BGRA 位图缓存，毛绒边缘与白色蕾丝柔滑无黑边、无锯齿。
- **不占任务栏 / Alt+Tab**：使用 `WS_EX_TOOLWINDOW` 工具窗口属性，仅驻留系统托盘。
- **物理与交互系统**：
  - 自动识别 Windows 任务栏高度，小鸡双脚精准站在任务栏上方；
  - 支持鼠标左键拎起拖拽与抛投，受重力落回地面；高空重摔落地时自动触发 `failed`（跌倒爬起）动画；
  - 支持双击随机互动、透明气泡台词提示，以及可随时开关的**鼠标穿透模式**（工作时不挡鼠标点击）。
- **4 种行为模式 & 8 组动作（共 62 帧）**：
  - 模式：**自由漫步** / **陪你工作** / **安静休息** / **手动指定动作**
  - 动作：`idle`（8 帧）、`running_left`（8 帧）、`running_right`（8 帧）、`working`（7 帧）、`waiting`（8 帧）、`failed`（8 帧）、`idle_random_1`（打盹惊醒 8 帧）、`idle_random_2`（打哈欠伸懒腰 7 帧）
- **配置持久化 & 多尺寸缩放**：支持 65% / 85% / 100% / 125% 缩放，窗口位置与偏好自动保存至 `config/user_settings.json`。

---

## 目录结构

```text
Antigravity_DeskPet/
├── main.py                     # 主程序入口（DPI 适配、单实例互斥锁、60Hz 主循环）
├── 启动桌宠.bat                 # Windows 一键后台启动脚本（pythonw main.py）
├── requirements.txt            # Python 依赖列表（Windows）
├── manifest.json               # 切分后的单帧索引
├── config/
│   ├── animations.json         # 各动作帧率、移动速度、循环次数与切换权重
│   └── chick.ico               # 系统托盘图标
├── pet/
│   ├── assets.py               # 动画帧加载、缩放与预乘 BGRA 位图缓存
│   ├── config.py               # 用户设置加载与持久化
│   ├── physics.py              # 任务栏工作区检测、重力与抛投物理
│   ├── state_machine.py        # 数据驱动有限状态机与气泡台词
│   ├── win32_window.py         # Win32 分层窗口渲染器与透明气泡窗
│   └── tray.py                 # Windows 系统托盘与原生右键菜单
├── boards/                     # 原始 4×8 透明动作图板（两张）
├── frames/                     # 切分对齐后的 62 帧透明 PNG 序列
├── previews/                   # 8 组动作 GIF 动图预览
└── references/                 # 角色原始三视角参考图
```

---

## Windows 运行方法

1. 安装 Python 3.9 或更高版本，并安装依赖：
   ```bash
   pip install -r requirements.txt
   ```
2. 双击 `启动桌宠.bat`，或在终端中运行：
   ```bash
   python main.py
   ```
3. **交互操作**：
   - **左键拖拽**：拎起小鸡移动或抛投；
   - **左键双击**：触发随机互动动作与气泡台词；
   - **右键小鸡 / 系统托盘图标**：切换模式、指定动作、缩放尺寸、开启鼠标穿透、落回任务栏或退出。
