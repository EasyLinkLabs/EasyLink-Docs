# EasyLink 文档

EasyLink 计划支持 Android、iPhone、Windows 和 macOS 之间的局域网文件传输，以及安卓手机向电脑提供摄像头和麦克风。项目处于原型验证阶段。

- [首轮文件传输联调记录](first-transfer.md) · [客户端构建说明](https://github.com/EasyLinkLabs/EasyLink/blob/main/NATIVE.md)
- [开发计划 · Markdown](EasyLink-plan.md) · [排版版 PDF](EasyLink-plan.pdf)
- [首轮验收记录表](acceptance.md) · [技术决策与仓库边界](architecture.md)

## 先验证哪些问题

1. 能否在保留 LocalSend 协议兼容性的同时，独立替换 Flutter 界面？
2. 能否在两台实体设备之间双向传文件，接收方能否拒绝、取消并找到已接收文件？
3. 不要求用户手动配置虚拟声卡的情况下，Windows 和 Mac 的普通用户如何安装、授权和卸载组件？

计划中的工期和通过标准是开发目标。测试人员按具体版本填写记录，避免把原型演示当作实际传输或驱动的验证结果。
