<div align="center">

# SunUEFI-miro

为 **Redmi K80 Pro**（`miro`，SM8750）打造的独立 UEFI 固件与原生 Linux 双系统方案。<br>
不刷 Android，不改原厂分区，开箱即用的 Debian + GNOME 桌面。

**简体中文** · [English](README.en.md)

[![Release](https://img.shields.io/github/v/release/PhorusYu/SunUEFI-miro?style=flat-square&label=release)](https://github.com/PhorusYu/SunUEFI-miro/releases/latest)
[![License](https://img.shields.io/badge/license-see%20LICENSE.md-blue?style=flat-square)](LICENSE.md)
[![Kernel](https://img.shields.io/badge/kernel-7.3.3-informational?style=flat-square)](docs/devel/linux/kernel.md)

[开始使用](docs/user/getting-started.md) · [安装文档](docs/user/install-from-artifact.md) · [当前状态](docs/status.md) · [从源码构建](docs/devel/building.md)

</div>

<p align="center">
  <img alt="SunUEFI 启动菜单" src="docs/assets/gallery/uefi-splash.webp" width="19%">
  <img alt="系统选择" src="docs/assets/gallery/boot-selection.webp" width="19%">
  <img alt="GNOME 桌面" src="docs/assets/gallery/minecraft-vulkan.webp" width="19%">
  <img alt="相机" src="docs/assets/gallery/gnome-camera.webp" width="19%">
  <img alt="引导助手" src="docs/assets/gallery/android-boot-helper-preview.webp" width="19%">
</p>

## 特性

- **双系统共存**：合体 BOOT（`SUNUEFI-SPLITv1`）无损重打包 `boot_a`，保留原厂 Android 内核、`recovery` 与 `vbmeta`；开机在 Android 与 Linux 之间选择，切换不需要电脑。
- **完整的桌面体验**：Debian Sid + GNOME Wayland，默认中文环境，120Hz 原生显示、十点触控、亮度调节与熄屏唤醒都可用。
- **GPU 硬件加速**：Adreno 830 加载 Zap shader 与 GMU 固件，Mesa 27 提供 Freedreno OpenGL 4.6 与 Turnip Vulkan 1.4，Firefox WebGL、Minecraft 均可直接运行。
- **无线与音频**：Wi-Fi 7（`ath12k`，可固定原厂 MAC）、蓝牙 3.2 Mbps A2DP、内置双扬声器与双麦录音、USB-C 耳机输出。
- **电源与散热**：省电 / 平衡 / 性能 / 持续四档电源模式，底层是 TuneD 配置；持续档实测 Geekbench 7 多核 9490。
- **硬件编码与远程桌面**：`qcom-iris` VPU 的 `h264_v4l2m2m` 编码器可用，uu-remote 走硬件编码后整机负载从 3.6 降到 0.69。
- **安全充电与电量**：`bq27z561` 独立电量计 + `miro_mca` 普通充电控制，支持 PD/PPS 限流、恒压、温度与电压保护。

> 已知限制、未验证项与逐机验证记录见 [docs/status.md](docs/status.md)。

## 构建

需要 Linux x86_64 或 aarch64 主机、Python 3.12+ 与常见构建工具；首次构建会自动拉取固定版本的内核源码与 LLVM 工具链。

```bash
git clone --recursive https://github.com/PhorusYu/SunUEFI-miro.git
cd SunUEFI-miro

./build.sh sources          # 准备固定版本的源码树
./build.sh uefi --target miro   # 构建 MiroUEFI 镜像
./build.sh linux            # 构建 Linux 7.3 内核与模块
./build.sh release-rootfs   # 构建 Debian + GNOME 根文件系统
./build.sh package --root-size-mib 8192   # 打包发布产物
```

产物落在 `artifacts/`，安装步骤见 [从产物安装](docs/user/install-from-artifact.md)。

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
