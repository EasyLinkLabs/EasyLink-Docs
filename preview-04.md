# EasyLink v0.4.0 · Windows 摄像头测试版

安卓手机可以把画面交给 Windows 11 x64 的虚拟摄像头 **EasyLink Camera**。这个版本提供完整的安装、授权、开关和卸载流程。Windows 11 真机和具体会议应用仍待实测。麦克风仅可在易连内试听。

[下载与使用指引](https://easylinklabs.github.io/EasyLink-Web/#camera) · [独自检查画面](tools/windows/camera-check.md) · [真机验收表](acceptance.md) · [路线图](roadmap.md)

## 第一次开视频

1. 两端安装易连，连接同一个可信局域网。仅传文件和应用内预览可跳过摄像头组件。升级前先将安卓收件箱的重要文件另存到其他位置并核实能打开。
2. 在 Windows 的「音视频预览」点「安装虚拟摄像头」，确认来源和管理员提示。测试组件未签名，若系统阻止请保留原有安全设置。
3. 电脑点「允许手机配对」，手机点「查找电脑」或扫码。核对两端配对码。在手机上选择「摄像头」，勾选「允许用作电脑摄像头」，再点「提交预览请求」。
4. 电脑允许预览，手机点「配对码一致，开始共享」。等电脑显示画面，手动点「开启虚拟摄像头」。此时其他有相机权限的应用也能访问画面。
5. 在会议应用里选 **EasyLink Camera**。可以换到会议窗口或在易连内传文件，手机请保持易连在前台。先试 720p，画面稳定后再按需试 1080p 预览。系统输出为 1280 × 720，目标 30 帧，实际有效帧率取决于手机、网络和负载。

## 退出、撤销与排查

| 现场情况 | 如何处理 |
| --- | --- |
| 电脑看到了画面，无法开启虚拟摄像头 | 检查是否安装组件及双方版本。手机没有勾选单独授权，或已撤销时，须重新配对。 |
| Windows 拒绝相机访问 | 查看「设置 → 隐私和安全性 → 相机」中相机访问和桌面应用权限。设备由组织管理时遵循组织策略。 |
| 会议应用找不到设备 | 先在易连里开启输出，再重新打开会议应用。Windows 有时会在名称后附加虚拟相机字样。 |
| 黑屏、卡住或方向不对 | 先看易连中的预览是否正常。核对镜像与手机方向。用手势或带方向的文字核对接收端。仍有问题时先停用输出，再用[离线自检](tools/windows/camera-check.md)分开检查浏览器与会议应用。 |
| 只想继续预览 | 在电脑点「关闭虚拟摄像头」。手机点「撤销摄像头授权」能阻止本次会话再次开启。 |
| 结束或移除 | 手机点「停止共享」或电脑停止预览。断开后不会自动恢复。关闭会议软件，回到配对前的「音视频预览」，点「卸载组件」。卸载主程序会保留供整台电脑使用的独立组件。 |

## 已验证的范围

| 检查 | 结果与证据 |
| --- | --- |
| Flutter 和本机通信 | 静态分析无问题。本地 103 项测试通过，启用本机 Rust 核心与组播测试。覆盖文件收发、配对、授权与撤销、旧版兼容、镜头控制、启动中撤权、进程退出与断流。平台接口部分使用模拟实现。 |
| Windows 解码和传帧 | [原生 WebRTC 测试](https://github.com/EasyLinkLabs/EasyLink-Drivers/actions/runs/50738282537/job/156567383988)用两个真实 libwebrtc 端点传递合成视频，经过 NV12 转换和隔离测试管道，检查镜像、停止和清屏。另有拒绝非授权进程读取的检查。 |
| Windows 媒体源 | [Windows Server 2022 和 2025](https://github.com/EasyLinkLabs/EasyLink-Drivers/actions/runs/50738282630)直接加载媒体源 DLL，经 IMFSourceReader 逐字节检查初始黑帧、1280 × 720 合成帧及断流黑帧。 |
| 浏览器自检 | [Chromium 合成视频回环](https://github.com/EasyLinkLabs/EasyLink-Docs/actions/runs/50737890657)验证同页两个 WebRTC 端点、画面变化、静帧、黑帧、授权取消和退出。此测试未打开物理相机。 |

**系统设备验证尚未通过。** [补充探测](https://github.com/EasyLinkLabs/EasyLink-Drivers/actions/runs/50739194206/job/156570241903)显示 Windows Server 2025 托管环境支持虚拟摄像头 API，但在启动系统摄像头会话时返回 `ERROR ACCESS_DENIED 0x80070005`。正式系统服务读取视频和设备回收环节未执行，已清理临时 COM 注册和文件，未修改相机隐私设置。上表中分段通过的测试不能证明 Windows 11 实机能选择设备或会议对端能收到画面。

下一步在真实 Windows 11 x64 电脑和安卓手机上验证管理员授权、安装更新、前后镜头、旋转、镜像、补光灯、断流、撤权、退出、卸载和多账户隔离。分别记录腾讯会议、Zoom、Chrome 接收端在 30 分钟通话并发 1 GB 文件时的延时、帧率和画面连续性。

## 构建与分发

[build-10](https://github.com/EasyLinkLabs/EasyLink/releases/tag/build-10) 对应[客户端 d9a9de8](https://github.com/EasyLinkLabs/EasyLink/tree/d9a9de8bd495c69cd8609f3d2741c8caad2d6fc4)、[Windows 组件 ebf2655](https://github.com/EasyLinkLabs/EasyLink-Drivers/tree/ebf2655fb597c5ec04fabc13f033ca4d40678d6d)及[通信核心 2575f76](https://github.com/EasyLinkLabs/EasyLink-Core/tree/2575f76da82bf7572cf3fd15f20548b7a8177f63)。[同一次工作流](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50738398590)构建两个测试包，独立的[发布任务](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50740209759)负责核对附件与校验值。以下摘要只适用于本次构建。

| 文件 | 字节数 | SHA-256 |
| --- | ---: | --- |
| EasyLink-Android.apk | 95,452,235 | `2fa89cfa932734a740fa9dc427c6f8f0dc545fbe9e2bb170d513cf9c349788bd` |
| EasyLink-Setup-x64.exe | 21,994,209 | `2da49e165041c5096688ca6c70b4ea3724d1030c1157bbcfbe02af40f717ecaf` |
| Windows 组件安装包，已内含 | 2,284,361 | `61ebb6af99b1ad6ee262bfba53bee96e1a34651cf6b27bcdd1184646ec3ec1e4` |

- [Windows 主程序安装](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50738398590/job/156567748307)核对客户端内嵌的组件摘要、组件安装包及默认未注册状态。[组件测试](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50738398590/job/156571737223)在一次性 Server 2025 环境静默验证固定安装路径、注册、覆盖更新、拒绝冲突及独立卸载。真实 Windows 11 的用户交互确认还需验收。
- [发布后复测](https://github.com/EasyLinkLabs/EasyLink-Docs/actions/runs/50740287574)下载公开 EXE，核对摘要后完成全新安装、首次启动、窗口响应、正常退出、同版本覆盖、设置保留和卸载清理。
- [Android 15 模拟器](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50738398590/job/156571738104)用同一份 APK 接收并导出 1 MiB 文件，重新计算 SHA-256 一致，强制停止并重启后设备身份和收件记录均保留。此项未使用手机相机。
- [Apple 构建检查](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50738398623)通过 Mac、iOS 设备及模拟器开发构建。本次没有发布 Mac 或 iPhone 安装包。
- [官网部署](https://github.com/EasyLinkLabs/EasyLink-Web/actions/runs/50740282219)后，从两个下载按钮实际获取 APK 和 EXE，文件长度、GitHub 附件摘要及发布校验表全部相符。下载的离线自检页与通过 Chromium 测试的版本逐字节一致。

安卓为临时签名，可能无法覆盖已有安装。Windows 主程序与摄像头组件未做发布者签名。请从官方入口下载，安装前核对来源和校验值，遇到系统拦截时请保留防护设置。
