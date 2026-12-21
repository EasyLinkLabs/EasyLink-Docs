# 与官方 LocalSend CLI 的双向文件互传

[v0.3.0 复测记录](preview-03.md#验证范围)新增相同设备身份跨收发场景的验证。按下文原命令可复测临时身份。使用[核心 2575f76](https://github.com/EasyLinkLabs/EasyLink-Core/tree/2575f76da82bf7572cf3fd15f20548b7a8177f63)并在启动命令末尾加上 `--stable` 可验证同一个测试进程复用文件身份。该身份只在内存中使用。

2026-12-20 在 Linux x86_64 同机验证了 EasyLink-Core 和官方 LocalSend CLI 1.19.1。**单文件、三文件批量共四组 HTTPS 传输均通过**。完整脚本连续运行两次，生成的结果一致。

| 发送端 → 接收端 | 单文件 | 三文件批量 | 接收端如何确认 |
| --- | --- | --- | --- |
| EasyLink-Core → 官方 CLI | 1,048,576 B 通过 | 1,310,721 B 通过 | CLI 显示发送者、文件及 `Accept? Y/N/P`，脚本核对后仅按 Y |
| 官方 CLI → EasyLink-Core | 1,048,576 B 通过 | 1,310,721 B 通过 | EasyLink 逐项核对别名、证书指纹、文件名及字节数后发送 `accept` |

每个方向使用不同的合成内容。批量传输包括中文和 emoji 文件名、包含空格的文件名、比 256 KiB 大 1 字节的文件和空文件。逐一核对落盘文件的名称、字节数及 SHA-256，检查目标目录没有多余文件。另核对 EasyLink 最终进度、每个文件的完成事件、CLI 接收完成提示或发送成功退出。给脚本传入错误压缩包时，脚本在解压前以非零状态退出。

## 如何确认是官方版本

- 测试时 GitHub 的 [最新正式发布接口](https://api.github.com/repos/localsend/localsend/releases/latest) 返回 [localsend/localsend v1.19.1](https://github.com/localsend/localsend/releases/tag/v1.19.1)，发布于 2026-12-12，`draft` 和 `prerelease` 均为 `false`。对应的[固定发布记录](https://api.github.com/repos/localsend/localsend/releases/478374958)中，Linux x86_64 CLI 附件 ID 为 `866014235`。
- 使用[官方原始压缩包](https://github.com/localsend/localsend/releases/download/v1.19.1/LocalSend-CLI-1.19.1-linux-x86-64.tar.gz)，共 4,790,362 字节。解压前核对 GitHub 发布记录的 SHA-256。未重新编译或修改程序。另记录解压后的可执行文件摘要并检查 `--version` 输出。该流程校验附件完整性，未验证独立的开发者签名。
- 另一端使用 [EasyLink-Core aeaa308](https://github.com/EasyLinkLabs/EasyLink-Core/commit/aeaa30842f97706dac5579115399207baf0f0a26) 的 Linux 调试构建，通过正式 C ABI v1 驱动。该构建依赖 [LocalSend 核心源码 c9c3e3f](https://github.com/localsend/localsend/tree/c9c3e3fc01fbf96a835838b067a30f51787344bc/packages/core)，与上面单独下载的官方程序运行在不同进程中。

| 文件 | 实测 SHA-256 |
| --- | --- |
| 官方压缩包 | `25c1c91cfb2f13cbe316441f087887174dad9891975d4005306af12461d590b2` |
| 解压出的 `localsend-cli` | `26b799d69d55ffd7d6da3393a39890adc373dd380231e56c52eb2bca123d0403` |
| 本机 `libeasylink_core.so`，不同构建环境的摘要可能变化 | `3b96fc1397a238b2c0f9927b143f66ed7c3124316234ff1e0ca04e2243bd515f` |

## 复现

环境为 Debian 13 x86_64、Linux 6.18.64、Python 3.13.5、util-linux 2.41.5 和 iproute2 6.15.0。需要 Python 3.11 以上、`unshare`、`ip`、GNU tar、coreutils 及允许普通用户创建用户和网络命名空间、虚拟网卡的 Linux 环境。受限环境请换用支持这些功能的隔离测试机，保留原有安全策略。

在本仓库根目录运行。先按 [EasyLink-Core 说明](https://github.com/EasyLinkLabs/EasyLink-Core/blob/aeaa30842f97706dac5579115399207baf0f0a26/README.md) 在同级目录准备并构建上述版本的动态库。

```sh
archive=LocalSend-CLI-1.19.1-linux-x86-64.tar.gz
curl --fail --location --output "$archive" \
  "https://github.com/localsend/localsend/releases/download/v1.19.1/$archive"
sh tools/localsend/run.sh ../EasyLink-Core/target/debug/libeasylink_core.so "$archive"
```

[启动脚本](tools/localsend/run.sh) 校验两份固定摘要，按单文件和批量两种场景分别创建全新的网络命名空间及临时用户目录。命名空间内只有回环和一对互连的虚拟网卡，没有通向真实局域网或公网的路由。脚本不连接桌面，不沿用已有 LocalSend 配置，退出时删除临时证书与测试文件。若临时目录禁止执行程序，可在支持执行的专用测试目录内运行，并将 `TMPDIR` 指向该目录。

[验证脚本](tools/localsend/probe.py) 复用 [duplex.py](tools/duplex.py) 的任务封装。它检查两条独立路径。

1. EasyLink 的 `scan` 发现官方 CLI，核对其公告和测试配置中临时证书的指纹。向发现的地址执行 `verify` 并校验返回身份，再以同一指纹通过 `send` 传输。官方 CLI 在独立伪终端中运行，逐次确认，不建立永久配对。
2. EasyLink 用 `listen` 打开临时 HTTPS 端口。官方 CLI 通过 `send --to EasyLink-Lab` 按别名查找，未向 CLI 提供 EasyLink 的地址或端口。接收端校验证书指纹及本次文件清单。全程未使用浏览器链接或明文 Web 分享。

运行成功会打印四行 `PASS` 及逐文件摘要。以下为实测输出中的唯一文件，单文件场景使用对应的第一份 1 MiB 文件。

```text
out-合成📷.bin 1048576 6e28c51733b58a44f325605bdbfb57bb0875dc0ad35b28afaa9a10396216b484
out-额外 文档.dat 262145 def8c90b85cc6d5409bf3005ac39fd76b985ab9f7b578dd0c8911b9fa61a8356
out-empty.dat 0 e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
in-合成📷.bin 1048576 a488c38308ad888966d65531c51966dffa35a58c1bb755abf69e9c5f048a7da4
in-额外 文档.dat 262145 35a3664f31c9b1cd1ba1c529bed14f27bf7256cac7681f75d48d63dff23d771d
in-empty.dat 0 e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

## 适用范围

结果仅覆盖上述版本的官方 Linux CLI 与 EasyLink-Core。尚未验证 LocalSend 图形客户端、EasyLink 安装包、跨设备 Wi-Fi、手机权限及操作系统防火墙。未覆盖配对、PIN、目录、长时间传输、取消、断网恢复或跨版本兼容性。不能据此推断安卓与 Windows 真机已通过互传验收。
