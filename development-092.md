# EasyLink v0.8.6 至 v0.9.2 开发与验收记录

[路线图](roadmap-v1.md) · [客户端开发分支](https://github.com/EasyLinkLabs/EasyLink/tree/dev/v0.9.2) · [核心库开发分支](https://github.com/EasyLinkLabs/EasyLink-Core/tree/dev/v0.9.2)

**Development preview.** Both peers must support checkpoints. Re-select the same file and approve again after a restart. Test builds use a temporary Android signature. Back up your inbox before switching builds.

客户端和核心库已合并至 `main`，后续在主分支开发。下文的临时签名和开发分支测试记录仅适用于合并前的预览包。以下为首轮实现与待验收项，不能按此清单判断某款手机已经支持锁屏运行。

| 版本 | 首轮实现 | 仍要验证或补齐 |
| --- | --- | --- |
| [0.8.6](https://github.com/EasyLinkLabs/EasyLink/commit/b0f9f77) | 本机诊断、退出线索、部分传输和媒体事件、清空和主动导出。固定事件和数字计数，日志按天轮换。 | 对照真实异常退出、原生崩溃和媒体故障，检查导出内容和日志覆盖率。 |
| [0.8.7](https://github.com/EasyLinkLabs/EasyLink/commit/313b4ac) | 支持的安卓本地文档保留授权文件描述符，核心库复核设备号、节点和长度。不能安全重读的来源回退到复制。 | 真机实传大于 4 GiB 的文件、低空间、管道来源、云盘及授权撤销。 |
| [0.8.8](https://github.com/EasyLinkLabs/EasyLink/commit/258bb59) | 两个文件并发，分别跟踪进度和确认。连接建立失败最多重试三次。收到 422 最多重试两次。丢失确认时由用户核对。 | 多设备吞吐基准、四路并发评估、小文件调度和批次统计。 |
| [0.9.0](https://github.com/EasyLinkLabs/EasyLink/commit/1ef1579) | 前台发起安卓任务，传输或明确同意的媒体共享期间使用前台服务。通知提供取消、停止、静音等适用操作。 | 各厂商切后台、锁屏、撤权、温控和超时测试。进程被杀后不得自动开启采集。 |
| [0.9.1](https://github.com/EasyLinkLabs/EasyLink/commit/39cc262) | 协商续传、暂停、再次确认、复用字节数及未完成接收缓存。 | 进程重启后需要重新选文件。仍缺逐任务管理、发送方取消和暂停在接收端的独立提示。 |
| [0.9.2](https://github.com/EasyLinkLabs/EasyLink/commit/9a53084) | 分块校验与修复、整文件校验、缓存过期和清理。 | 对照 4、8、16 MiB，测试功耗、温度、内存和磁盘峰值。单文件保持顺序传输。 |

## Android 通知

前两轮模拟器在批准接收后超时。自 [e0b9b9e](https://github.com/EasyLinkLabs/EasyLink/commit/e0b9b9e) 起，收发文件不再等待通知授权。需要通知栏进度和取消按钮时，在本机设置选择「开启传输通知」。音视频后台共享仍需主动授权。最终验证脚本没有代点通知弹窗。

## 如何验证续传

1. 两台设备都安装同一开发版，使用可持续保存的文件身份。在可信局域网里，接收端开启接收，发送端选一个大视频。两端留足空间。
2. 确认接收，等待传完至少 8 MiB 后点暂停。接收目录不应出现半个文件。设置里可以查看未完成接收的数量和占用量。
3. 继续发送，再次确认接收。重启后请用相同设备重新选择原文件。收件码过期后重新扫码。核对“已复用”字节数和最终内容。
4. 换发件设备、换收件设备、改变同名文件内容，再试。旧数据应不被复用。已有同名文件应保持原样。
5. 中断后可在接收端设置中删除续传缓存。验证已保存文件不受影响，下一次从头发送。

## 协议、资源与限制

- 保留 LocalSend v2 的默认传输路径。仅在文件 ID 带扩展标识、双方支持并且接收方批准后协商缺块位图。令牌仍含随机 UUID。上游固定版本的差异见 [resume.patch](https://github.com/EasyLinkLabs/EasyLink-Core/blob/dev/v0.9.2/resume.patch)。旧版和第三方客户端仍须实机互通验证。
- 初始范围为 8 MiB 至 32 GiB。以双方证书指纹、文件名、长度及完整 SHA-256 区分缓存。每块 8 MiB，读取缓冲 256 KiB。已写入的数据先落盘，再记录块摘要。再次授权后检查缓存并跳过匹配的块。若首次收到的内容本身错误，整文件验证失败会丢弃该缓存，需要重发。
- 发送前重读源文件计算摘要。接收端在私有目录保存部分文件和摘要表，校验并复制至目标临时文件后才发布。缓存盘可用空间低于批次大小两倍时改走普通路径。长时间校验可能受会话超时影响。
- 中断时本机可能保留未加密的部分文件。接收方主动取消会尝试清理。发送方暂停和取消都可能在接收端留下缓存。24 小时为过期阈值，启动、检查缓存或再次协商时清理。临时身份变更后无法继续使用旧缓存。

## 自动验证

- [核心库 CI](https://github.com/EasyLinkLabs/EasyLink-Core/actions/runs/50947807041) 通过。本地 28 项单元与回环测试、6 项接口测试通过。模拟中断后破坏第二个块，HTTPS 回环复用了第一块，补齐其余数据并逐字节比对。另覆盖稀疏文件描述符、损坏内容拒绝发布及异常令牌。
- Linux 上 Flutter 静态分析通过，启用本地核心库、多播和暂停测试后 214 项通过。64 MiB 测试文件在首个检查点后暂停，确认收件目录为空，再次批准后至少复用 8 MiB。
- [客户端构建](https://github.com/EasyLinkLabs/EasyLink/actions/runs/50953463290) 通过。Windows x64 安装包和 Android APK 构建成功。Linux 经 ADB 转发向 Android 15 模拟器发送 1 MiB 文件，系统文件选择器导出后 SHA-256 一致，强停重启后核对收件记录和设备身份通过。这次测试没有使用真实 Wi-Fi。开发分支不使用正式签名和发布环境。
- Linux 桌面复现需要 Flutter、Rust 及相邻目录中的同分支核心库。使用调试库运行暂停测试，避免过快的本地传输错过暂停窗口。

```sh
cd EasyLink-Core
sh prepare.sh
cargo test --locked
cargo build --locked
cd ../EasyLink/app
flutter pub get
flutter analyze
flutter test --dart-define=EASYLINK_TEST_CORE="$PWD/../../EasyLink-Core/target/debug/libeasylink_core.so" --dart-define=EASYLINK_TEST_MULTICAST=true --dart-define=EASYLINK_TEST_PAUSE=true
```

正式发布前还要完成[真机验收矩阵](roadmap-v1.md#验收矩阵)。优先安卓与 Windows 双向传输、锁屏及腾讯会议音视频，再验证苹果平台和正式签名覆盖升级。
