# EasyLink 0.2 开发预览验证记录

**当前可公开试用 Android 与 Windows 上的文件互传和易连内音视频预览。** 四端安装与真机互传尚未验收。会议软件的系统输入仍在实验阶段，不能按完整 1.0 发布。

- [官网与下载](https://easylinklabs.github.io/EasyLink-Web/) · [客户端 e4c403a](https://github.com/EasyLinkLabs/EasyLink/tree/e4c403a6bb034c1122d49ab9bb77271035b8d707) · [核心 aeaa308](https://github.com/EasyLinkLabs/EasyLink-Core/tree/aeaa30842f97706dac5579115399207baf0f0a26)
- [两端安装包构建](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50650827484) · [Apple 构建](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50650827449) · [安装和更新说明](https://github.com/EasyLinkLabs/EasyLink/blob/main/BUILDS.md)
- 实验客户端单独固定 [87f4a93](https://github.com/EasyLinkLabs/EasyLink/tree/87f4a930b41a4f222918d02fcd00a4e59ba60b03)。其额外授权开关和系统设备尚未并入官网安装包。

## 安装与分发

[build-6](https://github.com/EasyLinkLabs/EasyLink/releases/tag/build-6) 由[自动发布任务](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50652229357)从同一次构建提取两个安装包及校验清单。通过[官网部署](https://github.com/EasyLinkLabs/EasyLink-Web/actions/runs/50652329014)的页面直链下载，字节数和 SHA-256 同时与发布记录及清单匹配。以下数值只对应 build-6，官网会继续指向最新成对发布。

| 文件 | 字节数 | SHA-256 |
| --- | --- | --- |
| EasyLink-Android.apk | 93,876,495 | `8518e590a0f1b8e6708c6118fef1f7f5df7531fba945e042f14f9a192d54b80b` |
| EasyLink-Setup-x64.exe | 20,061,820 | `a1aa7bdf8749df1d188eae85e9a8c62278568772a004645c38e65a8a8ceecf32` |

- 官网 HTML 与提交版本一致，在 320～1440 像素的十种宽度下核对了按钮、展开后的帮助和页内链接。APK 含两套 64 位核心和 WebRTC 库，核对五种启动图标及自适应图标。Windows 安装程序核对了七种图标尺寸。
- [Windows Server 2022](https://github.com/EasyLinkLabs/EasyLink-Docs/actions/runs/50652795660) 安装公开 EXE、同版本覆盖安装各一次，两次都显示可响应的主窗口并正常关闭。卸载后测试目录内不留程序文件，无对应的安装注册项。未测试跨版本升级。
- [安卓 build-6 发布前验证](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50650827484/job/156294648634)在独立 Android 15 模拟器上安装本次 APK。首次打开文件页和预览入口无需相机或录音授权。经 ADB 端口转发进行 HTTPS 收件，安卓点接收，从收件箱调用系统「另存为」，核对下载目录内文件的全部 1,048,576 字节，SHA-256 一致。ADB 仅用于自动化测试，日常使用无需开启调试。随后[从公开 Release 重新下载](https://github.com/EasyLinkLabs/EasyLink-Docs/actions/runs/50652328810)，用同一摘要的 APK 独立复跑全程通过。此项未验证无线网络自动发现。
- [安卓 build-5 复测](https://github.com/EasyLinkLabs/EasyLink-Docs/actions/runs/50650286792)在 Android 15 x86_64 模拟器中成功接收了 1 MiB 合成文件，打开文件页和音视频预览入口无需授权相机或录音。收件箱的「另存为」在打开系统选择器之前失败。build-6 只在平台接口传递文件名，在应用内定位并校验文件，新增根目录别名与符号链接测试，5 项 Android JVM 用例通过。若旧版中有唯一副本，请勿卸载或清除数据。
- [Apple 工作流](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50650827449)通过 Mac 临时签名启动、iPhone 模拟器安装运行与卸载、iPhone 真机目标未签名编译。三个构建都检查了原生接口，iOS 额外检查分享扩展。没有测试跨设备、实际相机和系统签名授权。

## 文件与连接

| 检查 | 结果及适用范围 |
| --- | --- |
| [Rust 格式、测试和 Clippy](https://github.com/EasyLinkLabs/EasyLink-Core/actions/runs/50649452183) | Linux 核心 19 项单元测试和 6 项集成测试通过。包括校验失败、同名保存、取消、空间检查和接口行为。 |
| Flutter 分析及测试 | Flutter 3.41.9，Linux 调用真实 Rust 动态库并启用组播检查，43 项通过。包含二维码过期、指纹不符、一次性邀请、用户拒收、传输、后台停止和控件操作测试。未指定原生库时有 4 项原生测试跳过。 |
| [官方 LocalSend 1.19.1](localsend-check.md) | 隔离的 Linux 网络内与官方 CLI 互发单文件和三文件批量，四组通过。未覆盖官方移动端和桌面图形界面。 |
| [Windows、macOS、Ubuntu 同机双进程](https://github.com/EasyLinkLabs/EasyLink-Docs/actions/runs/50648808203) | 三者通过回环 HTTPS 双向各 64 MiB 的完整性和进度终值核验。Windows 和 Ubuntu 还通过组播发现后双向互传。**macOS 多轮均未互相发现**，工作流明确记录警告。[另一次独立试验](https://github.com/EasyLinkLabs/EasyLink-Docs/actions/runs/50651017893/job/156292359597)在同一构建机使用标准库测本机 IPv4 组播回送，返回 EHOSTUNREACH。未确定是路由、权限还是其他环境因素，不能推断真实 Mac 的结果。 |
| 手机扫码发送 | 用完整指纹绑定设备信息请求，核对后仍需确认发送。实际相机和跨网卡选择尚待真机验证。 |
| 电脑发件，手机扫码接收 | 本机对真实原生接收器完成短期 TLS 邀请、双向 TLS 探测和匹配。同一邀请重复使用、错误口令、错误证书、过期和非私网地址均被拒绝。验证期间没有发送文件或自动批准收件。 |

## 并发验证

使用两对局部端点。两个独立进程经真实核心同时发送和接收 1 GiB 合成文件，另两个 aiortc 端点使用客户端 Dart 的实际 SDP 筛选函数，在本机传输生成的 720p 视频和 440 Hz 音调。没有打开摄像头或麦克风。WebRTC 环节未使用 Flutter 平台插件。

| 观察项 | 本轮 Linux 测量 |
| --- | --- |
| 文件 | 两向 SHA-256 和三个阶段的最终字节数一致。含准备、发现、传输及复核共 104.63 秒。 |
| 视频 | 120.01 秒解码 3,603 帧，1280 × 720，平均 30.02 fps。最长接收间隔 346.0 ms。 |
| 音频 | 120.01 秒解码 6,001 块，每声道 5,760,960 个采样，48 kHz，最长接收间隔 323.4 ms。 |

接收间隔包含测试机调度和解码时间，不能当作单向网络延迟。平均帧率未反映瞬间停顿，尚未完成 30 分钟通话、回声与音画同步检查。另见[Chromium 与 Windows 原生回调实测](https://github.com/EasyLinkLabs/EasyLink-Drivers/blob/main/docs/media.md)。

### 复现并发验证

在可信的 Linux 测试网络使用固定的三个仓库版本和 Python 3.13，确保没有禁用 Python 断言。要求配置 Dart 3.11.5、Rust 和至少 5 GiB 的临时空间。原生接收器会在网络上通告，测试只接受本轮生成的随机文件清单。在本仓库根目录执行以下步骤。

```sh
(cd ../EasyLink-Core && sh prepare.sh && cargo build --locked)
python3 -m venv ../easylink-test-venv
../easylink-test-venv/bin/python -m pip install aiortc==1.17.2 av==19.1.0
../easylink-test-venv/bin/python tools/media_load.py \
  ../EasyLink-Core/target/debug/libeasylink_core.so ../EasyLink/app/lib --seconds 120
```

可单独运行 [duplex.py](tools/duplex.py)。默认要求组播发现，双方都未发现对方时退出码为 77。传入 `--loopback` 直接检查 HTTPS，不能用其结论替代发现测试。[media_load.py](tools/media_load.py) 仅适用于受信任且版本匹配的 Dart 源码。

## 系统设备

[原生 WebRTC 双端测试](https://github.com/EasyLinkLabs/EasyLink-Drivers/tree/main/docs/rtc-loopback)另外覆盖本地 Linux 上的 SDK 接收路径和与 Windows 共用的图像、声音转换代码。

| 检查 | 证据与边界 |
| --- | --- |
| Windows 实验版 | [Android 伴侣和 Windows x64 集成检查](https://github.com/EasyLinkLabs/EasyLink-Drivers/actions/runs/50649256298)通过，包含双方单独授权、原生管道和打包后的动态库配对测试。仅测试独立实验客户端。 |
| Windows 摄像头 | [未注册 COM 激活和管道测试](https://github.com/EasyLinkLabs/EasyLink-Drivers/actions/runs/50647877968)检查 NV12 媒体描述、分片和用户身份。未注册到真实系统。 |
| Windows 麦克风 | [WDK 与 WASAPI 构建](https://github.com/EasyLinkLabs/EasyLink-Drivers/actions/runs/50648209241)通过 x64 SYS 编译和队列检查。尚需解决专用播放端的其他进程访问、跨用户隔离和正式驱动签名。 |
| Mac 联合实验版 | [Xcode 无签名构建与授权验证](https://github.com/EasyLinkLabs/EasyLink-Drivers/actions/runs/50650223136)加载了视频、音频和 arm64 核心。12 项授权和预览测试、安装目录内动态库的一次性 TLS 配对与双向消息通过。视频使用合成 NV12 输入，测试写入端只用内存。 |
| Mac 摄像头 | [CMIO 构建及像素测试](https://github.com/EasyLinkLabs/EasyLink-Drivers/actions/runs/50647893750)覆盖 BGRA、时间戳、黑帧与过期帧。未授权或安装扩展。 |
| Mac 麦克风 | [双架构 HAL 构建](https://github.com/EasyLinkLabs/EasyLink-Drivers/actions/runs/50647983998)及[真实 SDK 合成 PCM 测试](https://github.com/EasyLinkLabs/EasyLink-Drivers/actions/runs/50649044455)通过。尚需验证签名进程、沙盒身份查询和真实收音。 |

## 正式发布前剩余工作

1. 按[真机验收表](acceptance.md)复测四平台 12 个传输方向，记录离线、弱网、取消、重名、空间不足和权限恢复。Mac 重点复查组播与防火墙。需 Apple 开发团队配置、App Group、分发签名和本地网络授权。
2. 按[组件分发检查表](https://github.com/EasyLinkLabs/EasyLink-Drivers/blob/main/docs/distribution.md)验证签名、系统授权、安装和卸载。需要微软驱动分发资格与测试、Mac Developer ID、系统扩展权限和公证。公开测试 APK 临时签名可能改变，升级前须另存重要文件。Windows 安装器尚无发布者签名。
3. Windows 11 和 Mac 在腾讯会议、Zoom、Chrome 中分别进行真实 30 分钟通话、并发 1 GB 文件、断网、锁屏、静音、撤销及退出测试。由另一端确认画面和声音。
4. 执行[开发计划](EasyLink-plan.md)中的新用户观察测试。记录安装、首次传输和开会时实际遇到的问题，保留匿名的耗时和结果。自动化测试不计入用户人数。
