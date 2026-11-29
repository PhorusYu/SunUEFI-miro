# 上游项目

SunUEFI 不是从零重写所有东西。上游源码分成两类：七个项目以子模块检出在 `upstream/`，提交固定在 `sources.lock.json`；其余项目按配置文件固定版本（例如 Mesa 见 `config/mesa.json`），或者只作为查阅参考、不进入构建。我们自己的修改放在 `patches/`、`uefi/`、`linux/` 和构建工具里。下表列出每个上游负责什么，以及我们在它上面做了什么。

| 项目 | 负责什么 | 我们在上面做了什么 |
| --- | --- | --- |
| [TianoCore EDK2](https://github.com/tianocore/edk2) / [Mu-Silicium](https://github.com/Project-Silicium/Mu-Silicium) | UEFI 基础代码和高通平台集成 | miro 平台、启动交接、存储、输入、显示继承、UEFI Fastboot，以及对原厂分区的只读保护和安全退出 |
| [mu_wide_platforms](https://github.com/sunflower2333/mu_wide_platforms) | 基于 Project Mu 的高通设备 UEFI，含上游 Piano 平板（`Platforms/PakalaPkg/Device/xiaomi-piano`）的平台描述与 ACPI | 作为 UEFI 初始化、ACPI 和 Windows 引导适配的参考；不沿用其平板平台包 |
| [Xiaomi Pad 6S Pro Linux](https://github.com/code002-2/Xiaomi-pad-6s-pro-Linux) / [debian-sheng](https://github.com/ianchb/debian-sheng) | 小米平板的适配，以及充电、手写笔和指纹方案 | 只参考 MiPPS 充电认证的做法；仓库里保留的笔与指纹实现（`linux/userspace/pen/`、`linux/userspace/fingerprint/`、`config/fingerprint.json`）来自上游 piano 实现，miro 没有这些硬件，从未在 miro 上验证 |
| [simple-init](https://github.com/BigfootACA/simple-init) | UEFI 里的图形启动菜单 | 手机布局、中文、实体按键，以及和固件后台服务的联动 |
| [linux-piano](https://github.com/blu-sharky/linux-piano) | SM8750 内核、设备树和板级驱动基线 | 合入稳定版内核，修正内存 / DMA、显示、音频等。只取用其内容，不作为随仓库检出的源码 |
| [CachyOS/kernel-patches](https://github.com/CachyOS/kernel-patches) / [BORE](https://github.com/firelzrd/bore-scheduler) | 注重交互响应的 CPU 调度改进 | 将对应内核版本的 BORE 补丁集成到所有根系统产品共用的 ARM64 内核 |
| [librevm](https://github.com/code002-2/librevm) | Android Gunyah 驱动的主线接口适配 | 移植到当前内核，由 UEFI 传递每次启动的资源信息；虚拟机运行支持仍在调试 |
| [BigfootACA/linux](https://github.com/BigfootACA/linux) · Junhao Xie | 高通显示驱动改进 | 采用 DSI PLL 初始化、DPU 视频流水线停止顺序及 DSI PHY 接口时钟管理补丁，改善显示初始化与熄屏恢复；精确来源见 [THIRD_PARTY.md](../../THIRD_PARTY.md) |
| [debian-piano](https://github.com/blu-sharky/debian-piano) | Debian 根系统构建、设备服务、相机和输入辅助程序 | 专用 ESP / root、BSP 配置包（板级配置包）、统一打包；根系统侧只有 Debian sid + GNOME 在 miro 验证，其余发行版配方只是 CI 构建目标 |
| [piano-firmware](https://github.com/blu-sharky/piano-firmware) | Wi-Fi、蓝牙、DSP、触控等设备固件和功放预设 | 设备固件改为由官方 OTA 导入 `vendor/firmware`；它不是整套 HyperOS，也不含原厂相机算法 |
| [Mesa](https://mesa3d.org/) | Adreno 图形用户空间 | 共用官方 Mesa 27 开发源码与显示缓冲修正，按发行版配方原生打包；只有 Debian 的包在 miro 上用过 |
| [piano-sensors](https://github.com/blu-sharky/piano-sensors) | 高通传感器（SSC）通信与桌面桥接 | 数据类型、读取接口、标准 SensorProxy 与自动亮度策略 |
| [MiCode](https://github.com/MiCode) 与本机 HyperOS | 原厂设备树、驱动、配置的参照 | 对照真实命令、时序和参数，按标准接口移植 |
| [dtc](https://github.com/dgibson/dtc) | 设备树编译器与 libfdt | 固件工作区用它写 DTB 属性、校验组合后的设备树 |
| [audioreach-topology](https://github.com/linux-msm/audioreach-topology) | 高通 DSP 音频拓扑（AudioReach） | 生成 miro 的 ALSA 拓扑与 UCM2 数据，构建命令见[构建手册](building.md#miro-音频拓扑) |
| [v4l2loopback](https://github.com/umlaeute/v4l2loopback) | 用户态虚拟摄像头 | 为四个根系统目标（`debian-gnome`、`debian-kde`、`nyarch-gnome`、`steamos`，见 `patches/v4l2loopback/0.15.4/series.json`）打包内核模块，配合 `piano-camerad` 的虚拟摄像头路径；相机在 miro 上从未出图，这条路径没有可用画面可验证 |

Mesa 使用 [`config/mesa.json`](../../config/mesa.json) 固定的官方 27 开发提交（`27.0.0-devel`），各构建目标从同一份源码生成原生包。补丁系列 `patches/mesa/27.0/series.json` 只有一条渲染缓冲高度对齐补丁，没有芯片 ID 和 D3D12 回移补丁，也不引用外部 Mesa 包装仓库；Adreno 830v1 芯片 ID `0xffff44050001` 与上游 MR43878 的说法在仓库中无法核实。开发提交没有发布签名，构建记录官方来源、固定提交及归档 SHA256；Debian 签名源码版本只用于取得发行版打包配方，不冒充所编译的 Mesa 版本。

固定的官方提交尚未包含渲染缓冲高度修正，六个 CI 根系统目标共用同一份补丁。


各固定提交和许可证见 [THIRD_PARTY.md](../../THIRD_PARTY.md)、`.gitmodules` 和 `sources.lock.json`。
