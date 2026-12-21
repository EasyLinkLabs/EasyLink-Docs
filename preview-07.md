# EasyLink v0.7.0 · 稳定性与易用性测试版

[官网](https://easylinklabs.github.io/EasyLink-Web/) · [开发顺序](roadmap.md#v07-实施顺序) · [实机验收](acceptance.md) · [苹果开发版安装要求](apple.md)

## 可以试用的功能

- **文件夹。** 在电脑点「添加文件夹（ZIP）」，确认后在后台打包，不会自动发送。包含隐藏文件和子目录，先核对有无私密内容。打包需要临时磁盘空间。每次最多 2 万个条目，遇到空的根目录或符号链接会停止。移除清单项时清理临时包。接收端收到一个 ZIP，按需另存并解压。
- **保存位置。** 电脑可为本次运行指定保存文件夹，目录失效时重新选择。仍需同意每次请求。安卓和 iPhone 保持系统收件箱机制。
- **查找设备。** 已信任设备优先。安卓和 iPhone 从后台恢复时，在不影响已有任务的情况下刷新查找。接收端组播监听失效时延迟重试，最长间隔 30 秒。原有 HTTPS 服务独立运行，发现失败不应中断已批准的传输。
- **断线后重试。** 重新查找后，只有完整指纹相同的设备可以更新原来的地址。先跟对方核对文件，再重传尚未确认的项目。扫码会话需要重新扫码。单个未完成文件仍需从头发送。
- **手机摄像头与麦克风。** 首页增加两个快捷入口。在安卓手机上点其中一个，会预选对应来源。请核对配对码并确认共享。仅用麦克风可不授予相机权限。电脑端供会议程序使用的输出仍要单独授权。
- **画质和网络。** 开始共享前选择 480p、720p 或 1080p，默认 720p。相机实际分辨率由设备决定，虚拟摄像头最高 720p。插件提供网络往返时间时显示毫秒数。单路编码器支持设置参数时，持续高延迟下调码率上限，网络稳定后逐步恢复。往返时间不代表从镜头到屏幕的端到端延迟。

## 验证记录

[客户端 32dc82a](https://github.com/EasyLinkLabs/EasyLink/tree/32dc82a5845181558c08b6eb8afb3615ef82340a) · [核心 50b9025](https://github.com/EasyLinkLabs/EasyLink-Core/tree/50b9025a3d1b1e2246cd5beaa08740b86362c6ae)

- Flutter 3.41.9 静态检查通过，启用 Rust 核心和组播的 170 项测试通过，部分使用模拟平台调用。[核心工作流](https://github.com/EasyLinkLabs/EasyLink-Core/actions/runs/50763964843)通过，本地 23 项 Rust 测试通过。
- Linux 本机两个独立进程使用 [duplex.py](tools/duplex.py) 和固定身份，经实际组播发现后同时双向传输各 128 MiB，再各传 1 GiB。两端均未列出自己，进度与 SHA-256 检查通过。
- [跨平台双进程传输](https://github.com/EasyLinkLabs/EasyLink-Docs/actions/runs/50764092525)分别在 Linux、Windows Server 2022、macOS 15 上测试，每方向 64 MiB。三个系统的本机 HTTPS 回环均通过。Linux 和 Windows 在同机组播查找后完成双向传输。Mac 构建机中两个进程都没能通过组播发现对方，独立的 Python UDP 对照测试返回 `EHOSTUNREACH`。这项未通过，仍需实测苹果设备的 Bonjour、扫码与不同网络下的组播。

## 苹果端验证

[Mac、iOS 真机与模拟器构建](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50763981540)均通过。[双向 HTTPS 测试](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50763981614)使用 Mac 和 iOS 26.2 的 iPhone 17 Pro 模拟器，两个方向各传一份不同的 1 MiB 文件。收发摘要一致，额外从模拟器文档目录核对了收件。该项使用回环地址，没有走 Bonjour 或真实无线网络。

## 安卓音视频独立测试

[Android 15 模拟器](https://github.com/EasyLinkLabs/EasyLink-Docs/actions/runs/50764297347)使用相同客户端提交、临时调试入口和真实 WebRTC 插件。两个端点在同一进程中交换信令。两项任务使用不同模拟器，分别检查 Android AppOps 的访问记录与资源释放。

- [仅相机](https://github.com/EasyLinkLabs/EasyLink-Docs/actions/runs/50764297347/job/156651081770)使用模拟前置摄像头，请求 480p。接收端收到首帧并解码多帧，切换镜像、撤销输出权限和结束会话均通过。麦克风未授权。未验证实际 480p 分辨率或会议软件。
- [仅麦克风](https://github.com/EasyLinkLabs/EasyLink-Docs/actions/runs/50764297347/job/156651082284)验证仅音频协商、默认关闭监听、静音与恢复、撤权后结束会话。相机未授权。禁用了宿主机音频输入，不能据此判断音质。

## 未完成的验证与功能

- 单文件按字节续传、跨网络的传输恢复、跨次启动记忆授权目录仍待开发。不会自动同意收件、恢复已撤销的摄像头或麦克风授权。
- 实体设备的发现耗时、热点与 Wi-Fi 切换、弱网视频码率和实际音画同步、真实通话以及新用户计时尚未验收。Windows 11 的系统摄像头和第三方 VB-CABLE 音频路由仍需真机测试。
- Android 临时签名可能影响覆盖安装，请先另存收件箱文件。Windows 安装包未签名。Mac 仅临时签名、未经公证，系统可能阻止打开。iOS IPA 需要开发者签名。

## 公开下载

- [build-15](https://github.com/EasyLinkLabs/EasyLink/releases/tag/build-15) 由[同一构建](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50763981602)生成 APK 和 EXE，经 [Actions 自动发布](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50766465461)。该 APK 在 Android 15 模拟器中接收 1 MiB 测试文件，另存到系统文件夹后校验通过，强制停止并重启后核对了设备身份与记录。Windows 摄像头组件通过安装、升级和独立卸载测试。
- [苹果开发版 1](https://github.com/EasyLinkLabs/EasyLink/releases/tag/apple-v0.7.0-dev.1)由[独立流程](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50766249400)发布，使用相同提交。未签名的 IPA 供开发者重新签名，无 TestFlight 分发。
- [Windows 公开安装包检查](https://github.com/EasyLinkLabs/EasyLink-Docs/actions/runs/50766538174)验证了首次安装、窗口响应、关闭、同版本覆盖安装、配置保留和卸载。

[官网部署](https://github.com/EasyLinkLabs/EasyLink-Web/actions/runs/50766540112)后，从四个公开按钮下载并对照 GitHub 发布附件和各自的校验清单。Mac 应用与 iOS 真机应用的版本均为 0.7.0。两个离线自检页与仓库文件一致。

| 文件 | 字节 | SHA-256 |
| --- | ---: | --- |
| EasyLink-Android.apk | 95,718,079 | `98337b4941bc1d38449dc8a06a151ba4d1ff25917fa8f929b22399e36ec4e29b` |
| EasyLink-Setup-x64.exe | 22,212,471 | `209d07690784f26777ea1a8205df62c8ff00a560c9447498cc7fdb832001fb07` |
| EasyLink-macOS.zip | 40,752,310 | `fb0c5462b1710c778ed6c297697eef8dcf1c02bac4b9ae766701ce4a08c85168` |
| EasyLink-iOS-unsigned.ipa | 19,449,348 | `ab1454467269e869bc51ffed35890fba127a5b9b907f5bb0a150636691070bdc` |
