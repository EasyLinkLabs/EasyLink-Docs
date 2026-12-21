# EasyLink v0.5.0 · Windows 麦克风测试版

在安卓手机上只开麦，或同时共享声音和画面。在 Windows 11 x64 上，易连内试听无需额外软件。**想在会议软件里用手机麦克风，需要另装标准版 VB-CABLE。** 这是 VB-Audio 的非开源第三方软件，使用前请查看[厂商许可](https://vb-audio.com/Services/licensing.htm)。易连未打包这个驱动，自研 WaveRT 驱动仍在实验阶段。

[官网下载与使用说明](https://easylinklabs.github.io/EasyLink-Web/#microphone) · [离线自检指南](tools/windows/microphone-check.md) · [实机验收清单](acceptance.md) · [开发路线图](roadmap.md)

## 第一次开麦

1. 手机和电脑都安装新版易连，连接同一个可信局域网。旧版安卓用户先把易连收件箱中的重要文件另存到应用外，确认副本能打开。测试包使用临时签名，覆盖安装可能失败。
2. 电脑打开「音视频预览 → 虚拟麦克风 → 查看安装步骤」。按 [VB-Audio 官网](https://vb-audio.com/Cable/) 的说明安装 Windows 标准版并重启。检查 Windows 默认播放、默认通信播放和会议扬声器都使用耳机或音箱。关闭虚拟线的「侦听此设备」，回到易连点「重新检测」。
3. 电脑点「允许手机配对」，手机点「查找电脑」。核对配对码，选「麦克风」，勾选「允许用作电脑麦克风」。只用麦克风无需相机权限。可在「声音处理」中分别调整降噪、回声消除和自动增益，再点「提交预览请求」。
4. 电脑确认预览，手机点「配对码一致，开始共享」并同意系统权限。手机保持易连在前台。电脑关闭「在电脑上试听」，点「开启虚拟麦克风」。
5. 会议软件的麦克风选 **CABLE Output (VB-Audio Virtual Cable)**。易连会把声音送入 CABLE Input。其他有录音权限的应用也可能听到声音。结束时手机点「停止共享」。

## 常见问题

| 现象 | 怎么处理 |
| --- | --- |
| 电脑可以试听，会议软件没有声音 | 关掉易连内的试听。核对手机已单独授权、电脑已开启输出、会议麦克风已选 CABLE Output。从[官网](https://easylinklabs.github.io/EasyLink-Web/#microphone)下载离线自检页，双击打开，检查说话、静音和恢复时电平的变化。 |
| 电脑检测不到兼容的音频线 | 核对是否为 Windows 11 x64、厂商标准版以及播放和录音两端都已启用。当前适配 Pack46 的 3.5.2.0 与 Pack45 的 3.3.1.7。[设备识别和格式要求](https://github.com/EasyLinkLabs/EasyLink-Drivers/blob/main/windows/audio/README.md) |
| 易连提示设备占用、格式或默认播放问题 | 退出占用虚拟线的程序。恢复正常耳机或音箱作为默认播放和通信播放。确认 CABLE Input 支持 48 kHz、双声道、16 位独占播放，勿选 16 声道端口。 |
| 暂停说话或结束通话 | 手机「静音」后可以取消静音。电脑「关闭虚拟麦克风」只停止会议输出。手机「撤销麦克风授权」停止采集声音，只开麦时会结束会话。断开后需要重新配对。 |
| 想移除组件 | 关闭易连和相关应用。VB-CABLE 由厂商安装程序独立移除。卸载易连会保留这条虚拟音频线，以及另行安装的摄像头组件。 |

## 验证记录

| 检查 | 结果与边界 |
| --- | --- |
| 客户端 | 本地 Flutter 静态分析通过，启用本机 Rust 核心和组播的 135 项测试通过。覆盖独立授权、旧端兼容、静音和撤权、试听与输出互斥、设备变更和断开等，部分平台调用使用模拟实现。 |
| 公开 APK | [Android 15 收件测试](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50745047191/job/156592636730)安装本次 APK。在相机和麦克风权限都未授予时，经过 ADB 转发从 Linux 发送 1 MiB 合成文件。通过系统文件选择器导出并核对 SHA-256，强制停止、重启后核对收件身份和记录。 |
| 安卓只开麦 | [Android 15 x86_64 模拟器](https://github.com/EasyLinkLabs/EasyLink-Docs/actions/runs/50745589241)只授予麦克风权限。真实 WebRTC 通过单音轨协商、静音与恢复、撤权和会话结束检查。Android AppOps 显示麦克风有访问记录且已释放，相机未获授权也无访问记录。此项使用[同一客户端源码](https://github.com/EasyLinkLabs/EasyLink/compare/2af65de...51abf60)的临时调试入口，同一进程内在两端间传递信令，无宿主机音频输入，未验证物理收声、跨设备配对或公开 APK 的麦克风权限弹窗。 |
| Windows 音频 | [Windows Server 2022 和 2025](https://github.com/EasyLinkLabs/EasyLink-Drivers/actions/runs/50743742277)编译音频组件，检查设备匹配、默认播放路由、音频队列和只读探测。服务器系统返回不支持，未安装虚拟音频线。实验驱动仅验证编译。 |
| WebRTC | [原生桥接测试](https://github.com/EasyLinkLabs/EasyLink-Drivers/actions/runs/50743742342)包含 Windows 原生测试、完整 Flutter 插件编译、安卓实验构建。Linux 上用两个真实 libwebrtc 端点和合成音画检查静音、恢复、试听、默认播放隔离及断开。 |
| 安装包内的插件 | [Windows 安装和接口测试](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50745047191/job/156588924127)在安装目录的临时副本里替换 Dart 入口，使用实际安装的 EXE 和 DLL 调用插件。独立音频能力、只读状态检测、没有接收轨道时拒绝试听、麦克风及摄像头输出五项均通过。 |
| 本机浏览器 | [Chromium 自检测试](https://github.com/EasyLinkLabs/EasyLink-Docs/actions/runs/50743797867)覆盖双击本地 HTML 和本机服务两种入口。两个浏览器端点收发合成音频，用 Opus 解码读数核对声音、静音、恢复和退出。不读取真人麦克风。 |

**仍待真机验收。** 还需用真实安卓手机和 Windows 11 x64 验证 VB-CABLE 识别和独占写入、耳机切换、实际降噪效果、静音和撤权的延迟，以及腾讯会议、Zoom、Chrome 的对端声音。音画同时开启时还需验证 30 分钟通话并发传输 1 GB 文件的同步情况。[v0.4 摄像头验证](preview-04.md)中，Windows Server 启动系统摄像头会话曾返回 `0x80070005`。本次分段测试不能证明 Windows 11 系统摄像头或完整通话已通过。

## 构建与分发

[客户端 51abf60](https://github.com/EasyLinkLabs/EasyLink/tree/51abf608a09a6fc135747f4636dcb323db4a313d)锁定[原生组件 880c448](https://github.com/EasyLinkLabs/EasyLink-Drivers/tree/880c4483eefbff8baa7328d15f138980fba9f9bf)和[通信核心 2575f76](https://github.com/EasyLinkLabs/EasyLink-Core/tree/2575f76da82bf7572cf3fd15f20548b7a8177f63)。[Windows Server 2025 组件测试](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50745047191/job/156592635734)通过安装、更新、冲突处理与独立卸载检查，未启动系统摄像头会话。[Apple 工作流](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50745047150)通过 Mac、iPhone 模拟器和未签名 iOS 构建检查。

[build-12](https://github.com/EasyLinkLabs/EasyLink/releases/tag/build-12) 的 APK 与 EXE 由[同一次构建](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50745047191)生成。[发布任务](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50746819835)把两个安装包及[校验清单](https://github.com/EasyLinkLabs/EasyLink/releases/download/build-12/SHA256SUMS.txt)一起发布。下表仅适用于本次测试版。

| 文件 | 字节数 | SHA-256 |
| --- | ---: | --- |
| EasyLink-Android.apk | 95,452,575 | `3c749caff4c8f97a6bd175022bbf2cedc19e0d129fd1d22a02b41ea7d9c5278b` |
| EasyLink-Setup-x64.exe | 22,016,404 | `e53b7804c892a4f2a61700b90ecc3b78ae4b91656afa7ea11774e327d837d37d` |

[发布后复测](https://github.com/EasyLinkLabs/EasyLink-Docs/actions/runs/50746907813)重新下载公开 EXE，通过全新安装、窗口响应、正常退出、同版本覆盖、设置保留和卸载清理检查。两次安装均检查了组件摘要和文件清单，未发现随包的音频驱动或第三方驱动安装器。两次安装的 WebRTC 插件 SHA-256 均为 `9aafe316bf1bf1ac5cb27e7289f5ce1d4a9700993895bb15b8797f4d5cd4a3e8`，与构建阶段实际调用的插件一致。

[官网部署](https://github.com/EasyLinkLabs/EasyLink-Web/actions/runs/50746907407)后从线上两个下载按钮获取安装包，复核大小、GitHub 附件摘要和校验清单。摄像头和麦克风两份离线自检页与经过测试的文件逐字节一致。

Windows 主程序和摄像头组件尚未签名。遇到系统阻止请保留保护设置。Mac 和 iPhone 目前只进行开发构建。
