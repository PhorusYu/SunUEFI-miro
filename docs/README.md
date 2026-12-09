# 文档

[项目首页](../README.md)和[项目状态](status.md)介绍 SunUEFI-miro 的使用范围与实机结果。[构建手册](devel/building.md#miro-音频拓扑)包含 miro 音频构建命令。

文档只写 miro（Redmi K80 Pro）这一台设备。正文里 `piano` 开头的文件名、service 名、补丁名、内核标签，以及 `LABEL=PIANOROOT`、`vendor/piano/` 这类标识符都是仓库沿用的真实名称，属于历史命名，不代表另一台设备的支持范围，也不要改名。

首个实验性预发布版 [v0.1.0](https://github.com/PhorusYu/SunUEFI-miro/releases/tag/v0.1.0) 已提供下载。项目目前没有对外软件源。`tools/install_piano.py` 按 `ro.product.device == 'piano'` 校验，在 miro 上会被拒绝，“下载 → 引导助手安装 → 首次开机”这条路线没有在 miro 上走通过。安装类页面写的是操作步骤，实测结论见[项目状态](status.md)。

## 我想用

| 页面 | 内容 |
| --- | --- |
| [快速上手](user/getting-started.md) | 第一次安装的路线（安装流程未在 miro 上走通，见上文） |
| [安装指南](user/install-from-artifact.md) | 在引导助手里分区、安装镜像、选择系统（对应安装器在 miro 上被拒绝，未验证） |
| [电脑刷写](user/install-from-computer.md) | 在电脑上用原厂 Fastboot 手动刷写已有分区 |
| [临时启动](user/temporary-boot.md) | 不改动手机，用 `fastboot boot` 试运行 UEFI |
| [故障恢复](user/recovery.md) | 回到 Android，处理启动失败 |
| [UEFI Fastboot](user/fastboot.md) | 读日志、截图、只读读取分区 |
| [已知问题](user/known-issues.md) | 现有限制和绕过办法 |
| [HMCL 图形加速](user/hmcl.md) | 在 Linux 里运行 Minecraft 启动器 |

## 我想构建或贡献

| 页面 | 内容 |
| --- | --- |
| [架构说明](devel/architecture.md) | 从开机到桌面的启动链、分区布局与系统交接 |
| [UEFI 核心](devel/uefi-core.md) | UEFI 固件内部实现、安全退出与存储保护 |
| [文档写作规范](devel/writing-style.md) | 写作规则、词汇表和改写示例 |
| [上游项目](devel/upstreams.md) | 项目依赖的上游仓库与职责划分 |
| [构建手册](devel/building.md) | 环境、命令、产物位置、CI 下载 |
| [仓库地图](devel/repository-map.md) | 目录用途，哪些文件可以直接改 |
| [测试](devel/testing.md) | 主机检查和设备验证 |
| [发布要求与未完成工作](devel/release.md) | 原生软件包、标准启动、硬件适配及发布前的检查清单 |
| [本地输入](devel/local-inputs.md) | 完整构建需要的、不在仓库里的文件 |
| [补丁登记](devel/patches.md) | 补丁目录和选用规则 |
| [贡献指南](../CONTRIBUTING.md) | 提交规范和流程 |

按主题阅读实现说明：

| 目录 | 内容 |
| --- | --- |
| [`devel/boot/`](devel/boot/combined-boot.md) | 合体 BOOT、Android 模块与分区、下次启动路线、UEFI 控制台和显示 |
| [`devel/hardware/`](devel/hardware/) | 显示、音频、相机、传感器与电源等硬件的实现 |
| [`devel/linux/`](devel/linux/kernel.md) | 内核配置与 Linux 服务源码地图 |

发行版配方在 [BSP 配置包](../linux/bsp/README.md)、[根系统装配](../linux/rootfs/README.md)和[桌面配置](../linux/desktops/README.md)。只有 Debian sid + GNOME 在 miro 上验证过并随发布提供；`debian-kde`、`debian-denial`、`nyarch-gnome`、`arch-denial`、`steamos` 只是 CI 的构建目标（清单见 `tools/ci_build_targets.py`），没有在 miro 上验证，不随发布提供。第三方来源见 [THIRD_PARTY.md](../THIRD_PARTY.md)。
