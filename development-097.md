# EasyLink v0.9.7 测试版验收记录

[路线图](roadmap-v1.md) · [上次验收](development-092.md) · [客户端构建](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50974198783) · [核心库验证](https://github.com/EasyLinkLabs/EasyLink-Core/actions/runs/50972950787)

本轮按 v0.9.2 修订、v0.9.3、v0.9.4、v0.9.5 和 v0.9.7 分次提交，在 main 合并为一次测试版发布。暂缓 v0.9.6 和自研虚拟麦克风，继续使用标准版 VB-CABLE。现有苹果平台的构建检查保留。

| 范围 | 这次可以试什么 | 仍需验证或继续开发 |
| --- | --- | --- |
| [文件传输](https://github.com/EasyLinkLabs/EasyLink/commit/b33fca4) | 在本机设置展开未完成接收，根据时间和大小选择性清理。安卓等 Unix 平台同卷校验后移动文件，减少完整副本。 | Windows 仍保留复制路径。中断后继续需要重新批准，重启后重新选文件。断网自动重连、精确剩余空间估算和锁屏真机验证未完成。 |
| [音视频](https://github.com/EasyLinkLabs/EasyLink/commit/1f120fd) | 安卓轻点预览对焦，尝试 1、1.5、2 倍变焦。选择 480p15、720p24、1080p30 采集目标，查看电平历史和有数据时的近期丢包率。可手动调暗窗口。系统报告严重发热时尝试限制发送码率。 | 目标帧率受硬件限制。需验证机型、蓝牙、手动增益、回声、设备占用、音画同步、断线恢复、温控和两小时连续运行。 |
| [快捷操作](https://github.com/EasyLinkLabs/EasyLink/commit/3495959) | 修改已信任设备的本地备注。Windows 托盘恢复窗口、发送到菜单添加本地文件、安装时可选登录启动。安卓长按图标进入配对。 | 关闭窗口仍退出应用。一次最多选 512 项。仍需手动批准收件。检查 Windows 快捷方式、重装、卸载与多实例行为。 |
| [会议设备](https://github.com/EasyLinkLabs/EasyLink/commit/a5057be) | 配对授权后检查手机输入电平、虚拟设备状态和系统权限。会议中选 EasyLink Camera 和 CABLE Output，电脑播放保留耳机。 | 电平来自 WebRTC，无法代替实际会议录音。标准端口与 16ch 共存需要真机复测。未新增驱动或修改默认播放设备。 |
| [交互](https://github.com/EasyLinkLabs/EasyLink/commit/de2dfef) | 首页提供发文件、手机摄像头和手机麦克风入口，窄屏大字布局垂直排列。中英文说明同步。 | 全页面大字号、多显示器与缩放、真实设备操作步数仍需验证。 |

## 文件传输复测

使用临时目录中的合成数据。仅允许本次生成的发送方身份和文件清单，使用本机 HTTPS 回环，接收端写盘后逐文件核对 SHA-256。大文件模式需要支持稀疏文件的文件系统和至少 10 GB 加 1 GiB 的可用空间，建议使用 Linux。以下命令从两个仓库的共同上级目录运行。

```sh
cd EasyLink-Core
sh prepare.sh
cargo build --locked --release --lib
cd ../EasyLink-Docs
python3 -B tools/transfer_stress.py ../EasyLink-Core/target/release/libeasylink_core.so --large
```

本机回环无法验证手机热点、Wi-Fi 漫游、省电策略或存储授权。真机优先复测安卓到 Windows 的收发、暂停、锁屏和腾讯会议通话。发生异常时记录两端系统版本和操作时间，导出本机诊断，避免提交私人文件、配对信息和音视频内容。

### 本轮结果

- 发布模式核心库 5d7dd1f 通过两批各 500 个小文件和一个 10,000,000,000 字节单文件的 HTTPS 回环传输。单文件源采用稀疏文件，接收端实际写入全部字节。三组 SHA-256 比对均通过。
- Flutter 本地测试 219 项通过，核心库测试 34 项通过，打包工具单元测试 23 项通过。另在 Linux 编译运行音频端口选择与 PCM 抖动缓冲策略测试，通过。
- [v0.9.7 build-32](https://github.com/EasyLinkLabs/EasyLink/releases/tag/v0.9.7) 已发布。安卓固定签名、模拟器接收和覆盖升级、Windows 安装和虚拟摄像头组件检查通过。Windows 安装包未签名。[苹果原有构建检查](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50974198640)通过，未新增苹果平台功能或发布苹果安装包。
