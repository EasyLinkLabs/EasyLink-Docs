# EasyLink v0.3.0 文件互传测试版

本次只更新文件传输和安装包发布流程。摄像头和麦克风仍在易连内预览。系统虚拟设备按[开发路线图](roadmap.md)另行交付。

[官网下载](https://easylinklabs.github.io/EasyLink-Web/) · [收发指引](https://github.com/EasyLinkLabs/EasyLink/blob/main/README.zh-CN.md#第一次传文件) · [升级说明](https://github.com/EasyLinkLabs/EasyLink/blob/main/BUILDS.md) · [真机验收](acceptance.md)

## 用户可以做什么

| 场景 | 操作和结果 |
| --- | --- |
| 第一次发文件 | 两端打开易连，收件方打开「允许接收文件」。发送方可以先选文件，也可以先点附近的设备。确认核对码和文件后再发。 |
| 找不到对方 | 点「找不到设备？」检查网络，按提示核对权限并重新查找。可以改用扫码。网络禁止互访时需换网络。 |
| 多台设备重名 | 点本机名称改名和图标。成功传输后可核对完整指纹、手动添加信任。遇到同名但不同指纹的设备会有提示。在「本机设置」可移除信任。 |
| 大文件或弱网 | 传输中根据最近的进度估算速度和剩余时间。校验、等待确认和停滞分别显示。中断后核对已收到的文件，优先重发未确认项，单个文件从头发送。 |
| 找到收到的文件 | 安卓可从收件箱打开、另存，电脑可定位到实际保存目录。同名文件自动编号。传输记录可按收发方向查看，也可以清空，原文件保留。 |

**接收默认关闭。** 每次收发仍需确认，信任文件设备不会开启相机或麦克风。文件核对码由设备的文件传输身份决定，与 APK 的发布签名互相独立。无法安全保存身份时改用临时身份，暂停持久信任。详见[本机数据说明](architecture.md#v03-的本机数据)。

## 构建和分发记录

[build-9](https://github.com/EasyLinkLabs/EasyLink/releases/tag/build-9) 从[客户端 abd0646](https://github.com/EasyLinkLabs/EasyLink/tree/abd0646184144c7144a1b112cbf882f588ed32a9)的[同一次构建](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50732497350)提取两个安装包。[发布任务](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50734357072)核对了版本、构建号、证书与文件摘要。官网始终指向最新公开版本，以下信息仅适用于 build-9。

| 安装包 | 签名 | 字节数 | SHA-256 |
| --- | --- | ---: | --- |
| EasyLink-Android.apk | 临时测试签名 | 95,189,715 | `713a4e4bb57920f02673e745e9d55bc998445ea62ad3ff0264e6ba451179dd4d` |
| EasyLink-Setup-x64.exe | 未做发布者签名 | 20,343,777 | `b0e5894892cf96a6f6cc5b0fc5f8ef4dd45b7b7bd5a5747a51b0f453e195932e` |

[发布前 Android 15 模拟器](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50732497350/job/156553340239)在未授权摄像头和麦克风时完成接收。Linux 端通过 ADB 转发的本地 HTTPS 连接发送 1 MiB，模拟器在收件箱另存并核对 SHA-256。强制结束进程再启动后，完整核对指纹保持一致，历史文件名、发送方和接收状态均匹配。此测试不涉及真实热点或扫码相机。

**升级前务必另存安卓收件箱中的重要文件，确认副本能打开后再卸载旧版。** 本次新增[固定签名初始化工具](https://github.com/EasyLinkLabs/EasyLink/blob/main/SIGNING.md#首次初始化-android-签名)与离线备份说明。工具的 11 项模拟测试通过。项目尚未配置正式 Android 签名环境，当前集成没有管理密钥和变量的权限。没有生成或上传正式密钥。

## 公开下载复核

- [GitHub Pages 部署](https://github.com/EasyLinkLabs/EasyLink-Web/actions/runs/50734474628)成功。部署前后各从实际官网读取两个按钮并匿名下载。两轮均匹配上表的文件大小、GitHub 附件摘要及发布清单，部署后页面与[官网提交](https://github.com/EasyLinkLabs/EasyLink-Web/commit/cab8cce942409d6e7fe22634ee5e8041905a29fb)一致。
- [Android 公开包](https://github.com/EasyLinkLabs/EasyLink-Docs/actions/runs/50734428244)从 Release 下载并复核 APK 摘要、签名与包名，再在一台新的 Android 15 模拟器上复测。1 MiB 收件、系统另存和内容校验通过。强制退出后重启，核对码、文件名、发送方和接收状态再次通过。
- [Windows 公开包](https://github.com/EasyLinkLabs/EasyLink-Docs/actions/runs/50734428148)在 Windows Server 2022 托管环境中通过首次安装、打开窗口、响应检查、正常退出、同版本覆盖安装、再次启动及卸载。受保护存储与显示设置文件均已创建，重装前后大小与修改时间一致。测试只检查文件元数据，未读取密钥或比较 Windows 端指纹。

## 发布前发现的问题

- [build-7](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50728637882) 已核对收件并另存的 1 MiB 文件。重启后找到了文件名，自动检查未读到「已接收」。[修复](https://github.com/EasyLinkLabs/EasyLink/commit/169951b16d9f5f67895f5d7971ad38a6e85ae289)将传输结果、方向和对端组合成独立的无障碍标签，增加安卓组件测试。
- [build-8](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50730604052) 在重启后发现收件核对码改变。原日志未能区分首次保存和恢复失败。改为使用 Android Keystore 保护本机身份，等待加密后的数据提交到磁盘并回读。验证脚本独立检查身份与历史，只报告存储所处的阶段。
- 两轮均被发布检查拦截，官网未分发这两版。安卓 APK 签名工具的证书输出有新旧两种格式，构建和发布任务都已兼容，仍要求唯一的签名证书。

## 验证范围

- [传输核心 2575f76](https://github.com/EasyLinkLabs/EasyLink-Core/commit/2575f76da82bf7572cf3fd15f20548b7a8177f63) 通过[格式、静态分析和 29 项测试](https://github.com/EasyLinkLabs/EasyLink-Core/actions/runs/50728115506)。包括凭据不匹配拒绝、证书与声明不符拒绝、重启与改名后身份复用、文件身份与媒体身份分离。
- 客户端使用 Flutter 3.41.9，锁文件校验及静态分析通过。Linux 本机运行 80 项测试，加载真实 Rust 动态库并开启组播检查，无跳过。覆盖 320 和 1180 逻辑像素宽度、收发确认、取消、信任与撤销、记录清理、空文件、重名、拒收后重试、进度估算和扫码。部分系统文件操作、安全存储和权限异常使用模拟接口。
- Linux 两个独立进程通过自动发现同时发送和接收各 1 GiB。两端进度终值和 SHA-256 均一致。另用相同的本机身份同时发送和接收各 64 MiB，通过指纹、图标、进度和内容核对。
- 在隔离网络内使用[官方 LocalSend CLI 1.19.1](localsend-check.md)，分别测试临时身份与复用文件身份。每种身份各做单文件双向和三文件双向，共 8 组通过。文件含中文、表情、空格与空文件。仅覆盖上述版本和 Linux 环境。
- [Windows、Ubuntu、macOS 的双进程验证](https://github.com/EasyLinkLabs/EasyLink-Docs/actions/runs/50728859431)均通过本机 HTTPS 双向各 64 MiB，并核对收发身份和图标。Windows 与 Ubuntu 另通过组播发现和双向传输。macOS 构建机两端未能互相发现，标准库对照检查返回 EHOSTUNREACH。实际 Mac 设备仍需复测本地网络权限、防火墙和组播。
- [Apple 构建](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50732497442)通过临时签名 Mac 应用启动、iPhone 真机目标未签名编译、iPhone 模拟器安装启动与卸载。未验证 Apple 真机收发、钥匙串权限和签名分发。

## 复现

从文档仓库根目录运行，两个代码仓库置于同一父目录。使用上面固定的核心版本，先按[客户端测试说明](https://github.com/EasyLinkLabs/EasyLink/blob/main/app/README.zh-CN.md#linux-本机联调)生成动态库。双向大文件测试需要可信网络和至少 4 GiB 可用临时空间。官方 CLI 压缩包的来源与校验见[互操作记录](localsend-check.md)。

```sh
lib=../EasyLink-Core/target/debug/libeasylink_core.so
python3 tools/duplex.py "$lib" --mib 1024 --reverse-mib 1024
python3 tools/duplex.py "$lib" --mib 64 --reverse-mib 64 --loopback --stable
archive=LocalSend-CLI-1.19.1-linux-x86-64.tar.gz
sh tools/localsend/run.sh "$lib" "$archive"
sh tools/localsend/run.sh "$lib" "$archive" --stable
```

## 后续验收

- 有两台手机连接同一热点后双向互传成功的反馈，未记录安装包版本，不计入本次测试版的专项验收。
- 仍需按[真机验收表](acceptance.md#v03-文件互传专项)复测 Wi-Fi、手机热点和有线电脑之间的双向传输、权限恢复、断网重试、重新安装和指纹变化。
- 新用户能否独立收发、找到文件和处理失败，需观察首次使用者实际操作。自动化检查不计入用户人数。
