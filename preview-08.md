# v0.8.0 安装、更新与分发

[官网直接下载](https://easylinklabs.github.io/EasyLink-Web/) · [安卓和 Windows 测试版](https://github.com/EasyLinkLabs/EasyLink/releases/tag/v0.8.0) · [苹果开发版](https://github.com/EasyLinkLabs/EasyLink/releases/tag/apple-v0.8.0-dev.1)

## 第一次使用

1. 手机和电脑各打开一次官网。页面会提示适合本机的下载项，也可以手动选择其他平台。安卓请先把旧版收件另存到应用外，并确认副本能打开。Windows 传文件只装易连主程序。
2. 两端连接同一个可信网络，打开「文件互传 → 新手指南与自检」。先看本机网络和文件传输组件，再试发一张照片。看到本机地址后仍找不到对方，请检查路由器是否限制设备互访、系统局域网权限及防火墙。无需关闭系统防护。
3. 接收端打开「允许接收文件」。发送端选照片、点设备名，双方核对四组字符再确认发送和接收。指南可关闭，之后从「本机设置」重新打开。
4. 只想在电脑看画面或试听时，直接打开「音视频预览」。要在会议软件中使用安卓手机，才需要设置电脑的可选组件。指南可按需检查本机组件，检查不会打开手机相机或麦克风。

## 升级与卸载

**官网安卓 v0.7.0 和 v0.8.0 的签名不同，不能覆盖安装。** 请在旧版「收件箱」点「另存为」，用系统文件管理器打开副本。没有其他副本时，切勿卸载或清除数据。确认重要文件都有副本后，再卸载旧版并安装新版。重装后请重新核对设备指纹。

从 **v0.8** 起，在「本机设置 → 版本与更新」手动检查，或自行开启「启动时检查更新」。以前的版本需从官网下载本次升级。检查会请求 GitHub 公开发布信息，默认关闭，断网不影响局域网传输。「跳过此版本」只影响启动提醒。手动检查仍可查看更新内容。不会自动安装。

| 平台 | 当前做法 | 仍需验证 |
| --- | --- | --- |
| Android 7.0+，64 位 | 在应用内下载更新时校验长度、SHA-256、应用包名、版本和签名，校验通过后让用户选择保存位置。临时签名不匹配时停止升级。卸载会清空应用内收件，先另存并确认副本可读。 | 固定证书连续签发两版后，真机验证覆盖安装、收件及身份保持。 |
| Windows x64 | 安装向导区分首次安装和升级。当前公开版无发布者签名，从官网手动下载。卸载主程序时保留独立的摄像头组件和第三方 VB-CABLE。 | 正式发布者签名、系统信任链、组件签名及 Windows 11 会议软件实测。 |
| Mac | 开发版可下载 DMG，打开后把应用拖到「应用程序」。保留 ZIP 备用。临时签名、未经公证，系统可能阻止打开，请保留系统保护。 | Developer ID、正式公证和真实系统扩展批准。 |
| iPhone | 仅提供未签名 IPA。主应用与分享扩展需要同一团队、匹配的 App Group 和各自的描述文件。普通用户无法直接安装。 | 完成签名、上传和 TestFlight 邀请后再验证真实安装、分享和升级。 |

[安装与移除说明](https://github.com/EasyLinkLabs/EasyLink/blob/main/BUILDS.md) · [签名工具及要求](https://github.com/EasyLinkLabs/EasyLink/blob/main/SIGNING.md) · [苹果设备指南](apple.md)

## 验证记录

[客户端 8a9b5bf](https://github.com/EasyLinkLabs/EasyLink/tree/8a9b5bfd7f253737adba8a4d125b4f40081a8324) · [核心 50b9025](https://github.com/EasyLinkLabs/EasyLink-Core/tree/50b9025a3d1b1e2246cd5beaa08740b86362c6ae)

- Flutter 3.41.9 静态分析和启用通信核心、组播的 185 项测试通过。覆盖新手指南、窄屏、组件状态、更新偏好、跨版本排序、下载地址、摘要、截断和超长文件。部分系统调用通过测试替身验证。
- Android 本地 Kotlin 编译和 8 项 JUnit 测试通过。覆盖版本递增、包名、签名不一致、缓存路径及外部分享。17 项签名和 Apple 打包工具单元测试通过，未使用生产证书。
- 官网在 Chromium 下检查 14 种屏宽、7 类设备、历史排序、下载按钮、无脚本和发布接口异常等场景。
- [Apple 构建](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50778182928)通过 Mac 启动和本机接口检查、iPhone 模拟器启动和原生测试，以及未签名真机应用的元数据检查。Mac 打包后重新挂载 DMG，验证应用签名、应用程序目录快捷方式、主程序和核心文件等内容。[独立发布](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50780163970)核对 Mac 和 iPhone 包后保留苹果预发布通道。
- [Windows 托管测试](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50778182949/job/156703981880)通过可选摄像头的安装、忙碌状态保护、更新、修复、路径和注册冲突检测、单独卸载。没有启动真实摄像头或会议软件。
- [Android 15 摄像头测试](https://github.com/EasyLinkLabs/EasyLink-Docs/actions/runs/50778351875/job/156698055631)只授予相机权限。两个 WebRTC 端点运行在同一模拟器内，验证视频帧、镜像和撤销授权。测试使用本次源码与专用调试入口，不代表真实手机与电脑的通话质量。

- [Android 15 麦克风测试第一次运行](https://github.com/EasyLinkLabs/EasyLink-Docs/actions/runs/50778351875/job/156698056079)停在筛选局域网音频连接信息阶段（`FAILED_FILTER_LAN_SDP`）。[同一提交重新运行](https://github.com/EasyLinkLabs/EasyLink-Docs/actions/runs/50778351875/job/156702879257)通过音频协商、静音与恢复、撤权和释放检查。相机权限始终关闭。首次失败原因未定位，需继续观察。模拟器关闭了宿主机音频输入，无法验证真实声音质量。
- [Android 发布前接收](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50778182949/job/156703982733)在 Android 15 模拟器中未授权摄像头及麦克风，通过 ADB 转发的 HTTPS 连接接收 1 MiB，使用系统保存界面导出，导出文件的 SHA-256 与原件一致。强制停止后重启，设备指纹和接收记录保留。
- [Android 15 公开包复测](https://github.com/EasyLinkLabs/EasyLink-Docs/actions/runs/50783452164)下载正式发布页上的 APK，验证签名、包名、版本和内容。测试使用 720 × 1600 的无界面模拟器，启动时指定 Flutter 软件渲染。打开新手指南、重新检查局域网、返回首页、打开预览、收件及另存、重启检查全部通过。未授予相机或麦克风权限。重启后首次提示仍隐藏，设备身份及收件记录保留。
- 复测限制见[首次运行和重试](https://github.com/EasyLinkLabs/EasyLink-Docs/actions/runs/50780876966)、[关闭模拟器 Vulkan 后](https://github.com/EasyLinkLabs/EasyLink-Docs/actions/runs/50782220038)和[延迟检查后](https://github.com/EasyLinkLabs/EasyLink-Docs/actions/runs/50782852787)。这些运行在打开指南或返回首页时出现 ADB 超时。降低模拟器分辨率并改用软件渲染后通过，未改 APK。无法据此确定超时根因，仍需真机验证默认渲染下的页面切换。
- [Windows 发布后升级](https://github.com/EasyLinkLabs/EasyLink-Docs/actions/runs/50780876863)在 Windows Server 2022 先安装固定摘要的 build-15，再不指定路径升级到 v0.8.0 build-16、同版本重新安装和卸载。三次启动窗口均响应正常，安装位置、设置文件和身份存储文件的大小及修改时间保留，未自动安装系统摄像头。未检视受保护的密钥或用户文件内容。
- [自动发布](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50780779132)使用标签 `v0.8.0`，构建号保留在标题里。[官网部署](https://github.com/EasyLinkLabs/EasyLink-Web/actions/runs/50780882047)后，分别以 Windows、安卓设备配置访问线上页面，两路版本、推荐项和历史排序正确。四个平台的客户端更新解析器读取实际发布数据后均能匹配对应附件。

## 官网下载核对

从线上按钮下载的五个文件均与各通道的 SHA-256 清单、GitHub 资源摘要、文件长度一致。另核对了两个离线自检页。摘要用于检查文件内容，无法代替系统签名。

| 文件 | 字节 | SHA-256 |
| --- | ---: | --- |
| `EasyLink-Android.apk` | 96,242,667 | `7f05777a229713c50dddaf3131fc083ce7c56c79ed78a19eb1e512b5b36581a2` |
| `EasyLink-Setup-x64.exe` | 22,302,100 | `c53dc76a0a24ce268817c03dc344cd0840726fa7eca51fbcb29a005c9562aeaf` |
| `EasyLink-macOS.dmg` | 45,630,306 | `fbfdc2aee7c9e36a283c3cf992571c741f42d047519f7776c54b79f2c92c80aa` |
| `EasyLink-macOS.zip` | 40,987,168 | `1c6550a2bb19c02343f2b24a3e09dc773107895ac9283026cf70638f04661374` |
| `EasyLink-iOS-unsigned.ipa` | 19,554,416 | `75cfa0d77cca95d9d8c49cdd36794d0dc8bfc06774239eaa36f1efd5c51c1e2b` |

## 未完成项

上述记录不包括真实签名发布、普通用户计时、四平台热点实测和真实会议通话。请按[验收表](acceptance.md)分别记录。v0.7 未完成的单文件按字节续传、跨网络恢复和跨重启保存目录继续暂缓，已确认的文件仍可按[原有方式](preview-07.md)保留并重试。
