<div align="center">

# SunUEFI-miro

Standalone UEFI firmware and native Linux for the **Redmi K80 Pro** (`miro`, SM8750).<br>
Keep Android untouched, keep the stock partitions, and boot a Debian + GNOME desktop.

[简体中文](README.md) · **English**

[![Release](https://img.shields.io/github/v/release/PhorusYu/SunUEFI-miro?style=flat-square&label=release)](https://github.com/PhorusYu/SunUEFI-miro/releases/latest)
[![License](https://img.shields.io/badge/license-see%20LICENSE.md-blue?style=flat-square)](LICENSE.md)
[![Kernel](https://img.shields.io/badge/kernel-7.3.3-informational?style=flat-square)](docs/devel/linux/kernel.md)

[Get started](docs/user/getting-started.md) · [Install](docs/user/install-from-artifact.md) · [Status](docs/status.md) · [Build from source](docs/devel/building.md)

</div>

<p align="center">
  <img alt="SunUEFI boot splash" src="docs/assets/gallery/uefi-splash.webp" width="19%">
  <img alt="Boot selection" src="docs/assets/gallery/boot-selection.webp" width="19%">
  <img alt="GNOME desktop" src="docs/assets/gallery/minecraft-vulkan.webp" width="19%">
  <img alt="Camera" src="docs/assets/gallery/gnome-camera.webp" width="19%">
  <img alt="Android boot helper" src="docs/assets/gallery/android-boot-helper-preview.webp" width="19%">
</p>

## Features

- **Dual boot without touching Android.** The combined boot image (`SUNUEFI-SPLITv1`) repacks `boot_a` losslessly, keeping the stock Android kernel, `recovery` and `vbmeta`. Pick Android or Linux at startup; no computer needed to switch.
- **A complete desktop.** Debian Sid with GNOME on Wayland, Chinese by default, 120 Hz native panel, ten-point touch, brightness control and working screen wake.
- **Real GPU acceleration.** Adreno 830 with Zap shader and GMU firmware; Mesa 27 brings Freedreno OpenGL 4.6 and Turnip Vulkan 1.4, so Firefox WebGL and Minecraft run directly.
- **Wireless and audio.** Wi-Fi 7 (`ath12k`, stock MAC address preserved), Bluetooth A2DP at 3.2 Mbps, stereo speakers, dual microphones and USB-C headphone output.
- **Power and thermals.** Four power profiles (saver, balanced, performance, sustained) backed by TuneD; the sustained profile reaches 9490 multi-core in Geekbench 7.
- **Hardware encoding and remote desktop.** The `qcom-iris` VPU exposes `h264_v4l2m2m`; routing uu-remote through it drops whole-system load from 3.6 to 0.69.
- **Safe charging and battery.** A `bq27z561` fuel gauge plus `miro_mca` charging control with PD/PPS current limits, constant voltage, and thermal and voltage protection.

> Known limits, unverified items and per-device results live in [docs/status.md](docs/status.md).

## Build

You need a Linux x86_64 or aarch64 host, Python 3.12+ and the usual build tools. The first run fetches the pinned kernel sources and LLVM toolchain.

```bash
git clone --recursive https://github.com/PhorusYu/SunUEFI-miro.git
cd SunUEFI-miro

./build.sh sources          # prepare the pinned source trees
./build.sh uefi --target miro   # build the MiroUEFI image
./build.sh linux            # build the Linux 7.3 kernel and modules
./build.sh release-rootfs   # build the Debian + GNOME root filesystem
./build.sh package --root-size-mib 8192   # assemble the release bundle
```

Artifacts land in `artifacts/`; see [installing from an artifact](docs/user/install-from-artifact.md).

## Repository layout

| Path | Contents |
| --- | --- |
| `uefi/platforms/miroPkg/` | UEFI platform package for the Redmi K80 Pro |
| `linux/configs/miro.config` | Linux 7.3 kernel config fragment |
| `patches/linux/7.3/` | Kernel patch series (120 Hz panel, DSC, camera, power) |
| `android/` | Android boot helper module (WebUI plus repack tool) |
| `tools/` | Build, packaging and firmware extraction scripts |
| `docs/` | User and developer documentation |

## Contributing

Questions and bug reports go to [GitHub Issues](https://github.com/PhorusYu/SunUEFI-miro/issues); please read [CONTRIBUTING.md](CONTRIBUTING.md) first. A star is the easiest way to support the project.

## Credits and license

- The UEFI layer, combined boot image, lossless partitioning tools and infrastructure come from [slwyts/Project-SunUEFI](https://github.com/slwyts/Project-SunUEFI).
- License scope and third-party notices are in [LICENSE.md](LICENSE.md) and [THIRD_PARTY.md](THIRD_PARTY.md).
