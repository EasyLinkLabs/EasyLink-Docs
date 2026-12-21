# EasyLink v0.8.1 会议设备设置与安卓升级

[官网下载](https://easylinklabs.github.io/EasyLink-Web/) · [Windows 预览版](https://github.com/EasyLinkLabs/EasyLink/releases/tag/windows-v0.8.1-preview.1) · [上一版说明](preview-08.md) · [路线图](roadmap.md)

Windows 先提供独立预览版。安卓仍提供 v0.8.0。本轮不需要卸载手机上的易连。Mac 和 iPhone 仍为原有开发包。

## Windows 11 x64 第一次用安卓手机开会

1. 在安装时勾选「启动易连时打开会议设备设置」，或打开开始菜单的 **EasyLink Meeting Setup**。已在易连里可点「音视频预览 → 会议设备设置」。打开页面只会检查状态。传文件、看预览和试听都能跳过组件安装。
2. **摄像头**　点「安装虚拟摄像头」，按 Windows 提示授权。安装程序和摄像头测试组件尚未做发布者签名，请先核对来源和校验值。遇到系统拦截请保留安全设置。
3. **麦克风**　点「安装虚拟麦克风」，阅读第三方组件说明后点「下载并打开安装程序」。易连从 VB-Audio 下载标准版 VB-CABLE，检查压缩包、Windows 签名及发布者证书。确认系统授权，原厂窗口点 **Install Driver**，保存工作并重启。回到易连点「重新检测」。若默认播放和通信设备发生变化，先恢复为自己的耳机或音箱。VB-CABLE 为第三方非开源捐助软件，未随易连打包，使用前请查看[厂商许可](https://vb-audio.com/Services/licensing.htm)。
4. 手机和电脑在同一可信局域网里配对。手机授权要用的项目，电脑再开启对应输出。会议应用中摄像头选 **EasyLink Camera**，麦克风选 **CABLE Output**。可先做[摄像头自检](tools/windows/camera-check.md)和[麦克风自检](tools/windows/microphone-check.md)。

## 安卓用户什么时候需要操作

- **现在**　继续使用 v0.8.0。临时签名构建只用于检查，不再自动替换官网下载。Windows 有单独的预览版下载和校验清单。
- **首次迁移**　第一次换到固定签名时，证书会改变。在旧版「收件箱」把重要文件另存到应用外，确认每个副本都能打开，再按[升级说明](https://github.com/EasyLinkLabs/EasyLink/blob/main/BUILDS.md)处理。卸载会清除应用内数据，没有可用副本时不要卸载或清除数据。
- **后续升级**　固定签名启用后保留同一密钥。签名证书、版本号和构建号都要通过发布检查。第二次固定签名发布起，使用上一份公开 APK 和实际候选 APK 验证覆盖安装。

## 维护者和验收记录

[Windows 预览版 build-19](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50793083958) 的 EXE 共 22,316,355 字节，公开下载文件与构建产物的 SHA-256 均为 `6f87472b95c2e1ad8743871ec6583101c44a5425ae07c9a279e233f75bea4c8e`。[成对发布流程](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50793031692)在固定签名尚未启用时跳过发布，保留 v0.8.0 的安卓 APK。

维护者在自己的电脑上按[首次初始化说明](https://github.com/EasyLinkLabs/EasyLink/blob/main/SIGNING.md#首次初始化-android-签名)准备签名密钥并核验独立离线备份。使用已有正式密钥的项目应沿用原密钥。普通用户无需设置签名。

- [客户端构建和 Android 15 升级演练](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50790578836)用一次性测试密钥为两个测试副本签名，从 0.8.0+16 升到 0.8.1+19。应用 UID、设备名称、引导设置和接收端指纹保持一致。升级前收到的文件在升级后首次导出，全部 1,048,576 字节通过 SHA-256 校验，重启后记录仍在。演练不会改变已公开的 APK，也无法证明 v0.8.0 能直接升级到固定签名版。
- [Windows 摄像头安装检查](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50790578836/job/156744966362)通过安装、占用检测、更新、修复和独立卸载测试。
- [Windows 原厂下载检查](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50790578592)已通过来源、文件、签名与安装前的交互检查，测试代码没有启动驱动安装器的命令。
- [Windows 预览版安装检查](https://github.com/EasyLinkLabs/EasyLink-Docs/actions/runs/50793218331)已通过安装、升级、开始菜单快捷方式、启动及卸载测试。

**待验收**　由管理员在本机完成固定签名配置，验证首次迁移和连续两个实际签名版本的覆盖升级。在 Windows 11 真机上核对管理员授权、原厂安装、重启后设备状态和会议软件接收效果。见[真机验收表](acceptance.md)。
