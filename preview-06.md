# EasyLink v0.6.0 · 苹果设备开发验证

**Android 和 Windows 继续提供公开测试包。iPhone 和 Mac 只有开发构建。** 这轮重点是 iPhone 与 Mac 双向传文件，以及让安卓手机充当 Mac 的摄像头和麦克风。用 iPhone 和 Mac 开会时，优先使用苹果的连续互通相机。

[官网下载](https://easylinklabs.github.io/EasyLink-Web/) · [苹果设备使用指南](apple.md) · [验收清单](acceptance.md#v06-苹果设备专项) · [下一步](roadmap.md#下一步与验收顺序)

## 新增功能

- **找设备。** iPhone 和 Mac 增加 Bonjour 发现。搜索与接收各自独立，接收开关关闭时停止发布。已有的 LocalSend 搜索和扫码流程保留。网络名称与图标只作提示，发送仍需核对设备指纹，收件仍需同意。
- **iPhone 发送。** iOS 14 起可以直接选择照片或视频。系统分享扩展可显示进度、取消及报告超限。正在操作其他文件时延后导入。每次只加入清单，让用户确认文件和接收方。
- **iPhone 收件。** 在收件箱预览、另存或分享。系统界面使用临时副本。Mac 收件可以通过 Finder 定位文件。
- **安卓手机连接 Mac。** 手机分别授予摄像头和麦克风输出权限，Mac 单独开启。共享可在会议窗口前台时继续，隐藏或最小化时停止。系统摄像头扩展和麦克风插件需要签名与相应系统批准。临时签名应用只能预览或试听，无法开启系统输出。
- **iPhone 连接 Mac。** Mac 配对页新增「想用 iPhone 开会？」与苹果官方指引，无需为此安装易连或单独的虚拟设备。

## 已验证的范围

| 检查 | 环境和结果 |
| --- | --- |
| 客户端 | Flutter 3.41.9 静态分析通过。本地启用原生库与组播，165 项测试通过，包含 Bonjour 消息筛选、跨渠道去重、过期回调、Mac 独立授权和撤销、iPhone 收件操作和旧平台回归。部分测试使用模拟平台调用。 |
| 大文件 | Linux 上用两个独立进程在回环地址同时收发各 1 GiB 合成文件，双方 SHA-256 和进度检查通过。使用 [duplex.py](tools/duplex.py) 的 `--loopback --stable --mib 1024 --reverse-mib 1024`，此项未测试无线局域网或视频通话。 |
| 摄像头和麦克风组件 | [Mac 摄像头扩展](https://github.com/EasyLinkLabs/EasyLink-Drivers/actions/runs/50749180809)与 [HAL 和组件包](https://github.com/EasyLinkLabs/EasyLink-Drivers/actions/runs/50749180852)均完成 Intel 和 Apple 芯片编译检查。测试使用合成画面与音频，未向系统安装或激活组件。 |
| WebRTC 插件 | [双插件构建与合成画面](https://github.com/EasyLinkLabs/EasyLink-Drivers/actions/runs/50748819909)、[合成音频回调](https://github.com/EasyLinkLabs/EasyLink-Drivers/actions/runs/50748819912)检查了临时签名、视频转换、镜像、音频静音和恢复、过期和关闭。独立插件验证使用固定的客户端基准版本。 |
| Mac 主程序 | [临时签名的通用应用](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50751696520/job/156609891768)启动后存活 12 秒。独立测试入口调用真实插件，确认发现与独立音频已注册，临时签名不能激活系统设备，无远端轨道时不能输出画面、声音或试听。 |
| iPhone 模拟器 | [安装、启动、原生测试和卸载](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50751696520/job/156609891554)通过。RunnerTests 覆盖收件副本、文件路径、重名、配额和缓存清理等场景。调试包将 Flutter 调试服务插到数组首位，构建检查已改为核对列表中包含易连服务。下载模拟器包后复查 SHA-256、分享扩展和两项服务声明，均符合预期。 |
| 苹果开发包 | 已下载并核对上述 Mac 包、[未签名 iPhone 真机包](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50751696520/job/156609891942)及 CocoaPods 依赖清单的 SHA-256。主程序与分享扩展均为 0.6.0，iOS 最低版本 13，macOS 最低版本 11。Mac 主程序、核心和两项插件均含 arm64、x86_64 架构。两次构建的 CocoaPods 依赖清单一致，两项 Mac 插件使用同一 WebRTC-SDK 150.7871.09。 |

## iPhone 模拟器与 Mac 双向传输

[实测记录](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50751024434/job/156607950758)使用 macOS 15 和新建的 iPhone 17 Pro 模拟器（iOS 26.2）。两个独立的 Flutter 进程均加载实际的 Rust 通信核心，各自生成身份和一份不同的测试文件。协调程序只传递测试元数据，文件通过 HTTPS 在两个应用之间直接传输。

| 发送方向 | 字节数 | 收发两端一致的 SHA-256 |
| --- | ---: | --- |
| iPhone 模拟器 → Mac | 1,048,576 | `5b2021031c4a25f1636aba080d453cc549920683a5d16ee5ab4d27d4476d8a36` |
| Mac → iPhone 模拟器 | 1,048,576 | `1ab133f486cc377332615d54a34136b30239b1f07ab8b6cdc591eb3ee13bc997` |

两个方向均核对设备指纹、中文文件名、接收前文件不可见、接收后实际文件和发送方确认。测试程序还从模拟器的 `Documents/EasyLink` 目录重新读取文件并独立比较大小和摘要。

[测试入口](https://github.com/EasyLinkLabs/EasyLink/tree/2900b5ef90a23d49f69aed9e64f398380b8636dc/integration/apple)在一次性调试构建中运行。它用本机回环地址、预先交换的端口和指纹代替附近设备列表，在代码中确认接收。没有测试实体手机、路由器、Bonjour、扫码和交互式文件选择。真机验收表保留未测。

## Android 和 Windows 回归检查

- [本次构建的 APK](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50749422856/job/156606349726) 在 Android 15 模拟器没有授予相机和麦克风权限时，从 Linux 经 ADB 转发接收 1 MiB 文件。导出到系统文件夹后，SHA-256 一致。强制停止并重新打开，收件记录与设备身份仍在，默认关闭接收。[发布后独立复测](https://github.com/EasyLinkLabs/EasyLink-Docs/actions/runs/50751460759)下载公开版并再次通过上述操作。
- [单独使用安卓麦克风](https://github.com/EasyLinkLabs/EasyLink-Docs/actions/runs/50752763616)用同一份客户端源码和临时调试入口，Android 15 模拟器只授予麦克风权限。两个 WebRTC 端点在同一进程内交换信令，完成仅音频协商、静音、恢复、撤权和会话结束。Android AppOps 确认已访问并释放麦克风，相机未授权且没有访问记录。本项禁用了宿主机声音输入，未验证实际声音、跨设备配对或会议软件。
- [首轮音频测试](https://github.com/EasyLinkLabs/EasyLink-Docs/actions/runs/50751082431/attempts/1)未能完成建链，早期阶段标记无法确定故障原因。第二次运行遇到依赖仓库限流。随后给测试增加分步记录、等待私有 IPv4 地址和实时核对本机网络地址，在同一客户端版本上复测通过。后续仍需观察冷启动时的稳定性。
- [Windows 安装包内的插件](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50749422856/job/156602759186)通过能力查询，未连接手机时拒绝试听和音视频输出。[独立组件检查](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50749422856/job/156606348772)在 Windows Server 2025 验证摄像头组件的安装、更新、路径与注册冲突、独立卸载。
- [Windows 公开安装包](https://github.com/EasyLinkLabs/EasyLink-Docs/actions/runs/50751461428) 在 Windows Server 2022 上完成首次安装、窗口响应、正常关闭和同版本覆盖安装。两次程序版本均为 `0.6.0+14`，插件摘要一致，配置存储文件的大小和修改时间保持不变，卸载后安装目录及卸载注册项已清理。

## 构建与官网下载

[客户端 078e8f0](https://github.com/EasyLinkLabs/EasyLink/tree/078e8f055481068e2350fe87a2dcb7282a6389f8)使用[通信核心 2575f76](https://github.com/EasyLinkLabs/EasyLink-Core/tree/2575f76da82bf7572cf3fd15f20548b7a8177f63)、[Windows 组件 880c448](https://github.com/EasyLinkLabs/EasyLink-Drivers/tree/880c4483eefbff8baa7328d15f138980fba9f9bf)和 [Mac 组件 4c4b567](https://github.com/EasyLinkLabs/EasyLink-Drivers/tree/4c4b567e6d94235fd3051960157e423cff85a67b)。[三项苹果构建检查](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50751696520)在修正打包检查后通过。苹果开发包未随 APK、EXE 公开分发。

[build-14](https://github.com/EasyLinkLabs/EasyLink/releases/tag/build-14) 的 APK 和 EXE 来自[同一次构建](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50749422856)。创建发布草稿时 GitHub 返回 403。核对构建号与提交后，维护者在同一提交创建了标签和空草稿。[发布任务](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50751171900/attempts/3)重新校验、上传并成对公开两个文件和[校验清单](https://github.com/EasyLinkLabs/EasyLink/releases/download/build-14/SHA256SUMS.txt)。

[官网部署](https://github.com/EasyLinkLabs/EasyLink-Web/actions/runs/50751461306)后已从线上两个直接下载按钮取回文件，核对实际字节数、SHA-256、GitHub 附件摘要和校验清单。两份离线自检页与审阅过的文件一致。本地浏览器在 320 至 1600 像素的八档宽度打开所有折叠项，检查了下载入口、苹果设备说明和页面宽度。

| 文件 | 字节数 | SHA-256 |
| --- | ---: | --- |
| EasyLink-Android.apk | 95,452,907 | `495ba25aee6a3c9c07ba1d801c8e78c624e902c78ad00dbbe5f3d0778f153048` |
| EasyLink-Setup-x64.exe | 22,029,518 | `17cfa244923fb4a0b80e4de3c8b1c2cf56d425b8445e2338c13603437532415f` |

## 仍待完成

- iPhone 真机需要匹配团队、共享容器与签名。须实测照片、文件、分享菜单、后台恢复、系统权限、Bonjour 与扫码，以及与安卓、Windows、Mac 之间的全部收发方向。
- Mac 需要 Developer ID、主程序与扩展描述文件、用户批准及公证。已提供[本地签名打包步骤](https://github.com/EasyLinkLabs/EasyLink/blob/main/SIGNING.md)，本轮未使用真实发布证书签名、激活系统设备或完成远端会议验收。
- 安卓临时签名可能使覆盖安装失败，升级前务必另存收件箱文件。Windows 安装包和摄像头组件尚未签名。Windows 系统麦克风仍需另装非开源标准版 VB-CABLE。[摄像头系统启动限制](preview-04.md)与[麦克风实机验收项](preview-05.md)仍保留。
