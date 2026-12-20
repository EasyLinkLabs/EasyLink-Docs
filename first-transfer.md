# 首轮联调记录 · 局域网文件传输

| 组件 | 版本 |
| --- | --- |
| [EasyLink](https://github.com/EasyLinkLabs/EasyLink/commit/0019b5883a50edfed08ee23a50f3c594d60f53c4) | Flutter 3.41.9、Dart 3.11.5 |
| [EasyLink-Core](https://github.com/EasyLinkLabs/EasyLink-Core/commit/fa187585854954c1658de552a2959120b733f88f) | Rust 动态库，C ABI v1 |
| [LocalSend](https://github.com/localsend/localsend/tree/c9c3e3fc01fbf96a835838b067a30f51787344bc/packages/core) | 固定提交的 Rust 源码，启用 discovery |

## 已验证

在一台 Linux 主机上运行两个独立的传输控制器。Flutter 测试通过 FFI 调用实际编译的 Rust 动态库。接收端启用临时 HTTPS 服务并通过组播通告，发送端根据发现结果建立连接。联调没有使用公网中转，也不需要手工录入地址。另以 127.0.0.1 单独测试过发送和接收。

- Rust 的 8 项单元测试和 6 项集成测试通过，包括对损坏内容、文件名、身份信息、重复文件、读写异常和空间预检的检查。
- Flutter 的 6 项测试通过，包含界面、收件箱和原生收发。错误的接收端证书指纹未能发起上传。拒收没有生成文件。
- 接受请求后，600,000 字节的合成二进制文件内容逐字节一致，中文名空文件大小为零。原有同名文件内容保持不变，副本按序号命名。
- Flutter 分析、Rust 格式化与本仓库 Clippy 检查通过。上游关闭部分功能后仍有编译警告。

[联调复现步骤](https://github.com/EasyLinkLabs/EasyLink/blob/0019b5883a50edfed08ee23a50f3c594d60f53c4/app/README.md)

## 尚待验证

本轮没有在手机和电脑之间实测。Windows、macOS、Android 的调试库打包与系统权限、Android 另存文件、iOS 通信库、跨平台互传、原版 LocalSend 兼容性与 1 GB 文件全部保留为未验收。下一轮优先验证 Android 与 Windows 11 两个方向，记录选择文件、接收确认、另存、拒绝与中断恢复。详见[验收清单](acceptance.md)。

摄像头、麦克风和用户安装包仍在后续范围。
