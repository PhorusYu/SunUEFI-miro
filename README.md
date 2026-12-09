<div align="center">

# SunUEFI-miro

为 **Redmi K80 Pro**（`miro`，SM8750）打造的独立 UEFI 固件与原生 Linux 双系统方案。<br>
保留现有 Android，也能从手机启动 Debian sid + GNOME Wayland 桌面。

**简体中文** · [English](README.en.md)

[![Release](https://img.shields.io/github/v/release/PhorusYu/SunUEFI-miro?include_prereleases&style=flat-square&label=release)](https://github.com/PhorusYu/SunUEFI-miro/releases)
[![License](https://img.shields.io/badge/license-see%20LICENSE.md-blue?style=flat-square)](LICENSE.md)
[![Kernel](https://img.shields.io/badge/kernel-7.3.3-informational?style=flat-square)](docs/devel/linux/kernel.md)

[开始使用](docs/user/getting-started.md) · [安装文档](docs/user/install-from-artifact.md) · [当前状态](docs/status.md) · [从源码构建](docs/devel/building.md)

</div>

## 下载与安装

[v0.1.0](https://github.com/PhorusYu/SunUEFI-miro/releases/tag/v0.1.0) 是 Redmi K80 Pro 的首个实验性预发布版。从下载镜像、用引导助手安装到首次开机，整套流程仍缺少 miro 实机验证。

使用 Android 引导助手安装时，从发布页的 Assets 下载 `SunUEFI-Miro-1.0.0.zip`、`esp.sparse.img` 和 `root-debian-gnome.sparse.img.zst`。先用 `zstd -d root-debian-gnome.sparse.img.zst` 解压系统镜像，再按[安装指南](docs/user/install-from-artifact.md)操作。第四个附件 `SunUEFI-UEFI-Fastboot.img` 用于[临时启动 UEFI](docs/user/temporary-boot.md)。

## 特性

- **双系统共存**：合体 BOOT（`SUNUEFI-SPLITv1`）无损重打包 `boot_a`，保留原厂 Android 内核、`recovery` 与 `vbmeta`；开机在 Android 与 Linux 之间选择，切换不需要电脑。
- **完整的桌面体验**：Debian Sid + GNOME Wayland，默认中文环境，120Hz 原生显示、十点触控、亮度调节与熄屏唤醒都可用。
- **GPU 硬件加速**：Adreno 830 加载 Zap shader 与 GMU 固件，Mesa 27 提供 Freedreno OpenGL 4.6 与 Turnip Vulkan 1.4，Firefox WebGL、Minecraft 均可直接运行。
- **无线与音频**：Wi-Fi 7（`ath12k`，可固定原厂 MAC）、蓝牙 A2DP 播放、内置双扬声器与双麦录音、USB-C 耳机输出。
- **电源与散热**：省电 / 平衡 / 性能 / 持续四档电源模式，底层是 TuneD 配置；持续档实测 Geekbench 7 多核 9490。
- **硬件编码与远程桌面**：`qcom-iris` VPU 的 `h264_v4l2m2m` 编码器可用，uu-remote 走硬件编码后整机负载从 3.6 降到 0.69。
- **安全充电与电量**：`bq27z561` 独立电量计 + `miro_mca` 普通充电控制，支持 PD/PPS 限流、恒压、温度与电压保护。

> 目前不能拍照，也不能用指纹解锁。各项硬件的实机表现见[适配状态](docs/status.md)。

## 构建

UEFI 和 Android 引导助手可在装有 Docker 的 x86_64 或 ARM64 Linux 主机上构建。构建完整 Debian GNOME 镜像需要 ARM64 Linux 主机和特权容器。

```bash
git clone https://github.com/PhorusYu/SunUEFI-miro.git
cd SunUEFI-miro
./build.sh sources
```

原厂材料、容器准备和各产物的构建命令见[构建手册](docs/devel/building.md)。

## 仓库结构

| 路径 | 内容 |
| --- | --- |
| `uefi/platforms/miroPkg/` | Redmi K80 Pro 的 UEFI 平台包 |
| `linux/configs/miro.config` | Linux 7.3 内核配置片段 |
| `patches/linux/7.3/` | 内核补丁系列（含 120Hz 面板、DSC、相机与电源改动） |
| `android/` | Android 引导助手模块（WebUI + 重打包工具） |
| `tools/` | 构建、打包与固件提取脚本 |
| `docs/` | 使用文档与开发文档 |

## 参与

问题与建议请开 [Issue](https://github.com/PhorusYu/SunUEFI-miro/issues)；提交前请先读 [CONTRIBUTING.md](CONTRIBUTING.md)。如果这个项目对你有帮助，点一个 Star 就是最大的支持。

## 致谢与许可

- UEFI 底层、合体 BOOT、无损分区工具与基础设施来自 [slwyts/Project-SunUEFI](https://github.com/slwyts/Project-SunUEFI)。
- 许可证范围与第三方声明见 [LICENSE.md](LICENSE.md) 与 [THIRD_PARTY.md](THIRD_PARTY.md)。
