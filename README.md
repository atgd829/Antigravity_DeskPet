# 蓝帽小鸡桌面宠物

![蓝帽小鸡待机](previews/idle.gif) ![小鸡向右跑](previews/running_right.gif) ![小鸡陪你工作](previews/working.gif)

戴着蓝色蕾丝帽、系着粉色蝴蝶结的毛绒小鸡，会沿着桌面底边散步。双击和它打个招呼，或者把它拎起来，看看它落地时的反应。

## Mac 下载安装

**[下载 Mac 版（ZIP）](https://github.com/atgd829/Antigravity_DeskPet/releases/latest/download/ChickDeskPet-macOS.zip)** · [查看各版本](https://github.com/atgd829/Antigravity_DeskPet/releases)

支持 macOS 12 及以上版本。Apple 芯片和 Intel Mac 使用同一个安装包，无需安装 Python。

1. 下载 `ChickDeskPet-macOS.zip` 和同一版本的 [SHA-256 校验文件](https://github.com/atgd829/Antigravity_DeskPet/releases/latest/download/ChickDeskPet-macOS.zip.sha256)，放在「下载」文件夹。
2. 打开「终端」，运行以下命令。看到 `ChickDeskPet-macOS.zip: OK` 表示文件与发布的校验值一致。若校验失败，请勿打开。
   ```bash
   cd ~/Downloads
   shasum -a 256 -c ChickDeskPet-macOS.zip.sha256
   ```
3. 解压 ZIP，把「蓝帽小鸡.app」拖进「应用程序」文件夹，双击打开。

Mac 版采用本地签名（ad hoc），未经 Developer ID 签名或 Apple 公证。如果 macOS 提示无法验证开发者，请先确认你信任下载来源且文件校验通过，再参考 [Apple 关于安全打开 App 的说明](https://support.apple.com/zh-cn/102445)。

## Windows 运行方法

Windows 10 / 11 需要 Python 3.9 或更高版本。[下载项目源码](https://github.com/atgd829/Antigravity_DeskPet/archive/refs/heads/main.zip)并解压，在包含 `main.py` 的目录打开终端，首次运行前安装依赖。

```powershell
python -m pip install -r requirements.txt
```

双击 `启动桌宠.bat` 即可启动，也可以在终端运行 `python main.py`。

## 和小鸡互动

- **拖动和抛起**　按住小鸡拖动，松手时它会顺着抛出的方向落下。从高处摔下来，它还会跌倒再爬起。
- **双击**　触发随机动作和气泡台词。
- **右键**　切换自由漫步、陪你工作、安静休息或手动指定动作，也可以调整大小或退出。
- **鼠标穿透**　开启后，可以直接点击小鸡背后的窗口。要恢复互动，请点按 Mac 菜单栏中的小鸡图标，或右键单击 Windows 系统托盘中的小鸡图标，再关闭「鼠标穿透」。

两个版本共用 62 帧透明 PNG，组成待机、向左跑、向右跑、工作、等待、跌倒爬起、打盹惊醒和打哈欠伸懒腰 8 组动作。[查看全部 GIF 预览](previews/)

## 在 Mac 上自行构建

安装 Xcode 命令行工具后，在项目根目录执行以下命令。

```bash
bash macos/build.sh
bash macos/test.sh
```

第一条命令用 Swift 和 AppKit 构建通用应用，输出 `dist/ChickDeskPet-macOS.zip`。第二条命令解压并检查签名、两种处理器架构和应用启动流程。

## 项目目录

| 路径 | 内容 |
| --- | --- |
| `macos/` | Mac 版 Swift 源码、应用配置、构建和测试脚本 |
| `main.py`、`pet/` | Windows 版入口、Win32 透明窗口、托盘菜单和动画逻辑 |
| `config/animations.json`、`frames/` | 两个平台共用的动作配置和逐帧图片 |
| `boards/`、`manifest.json` | 动作图板与单帧索引 |
| `previews/`、`references/` | GIF 动画和毛绒小鸡参考照片 |
