<div align="center">

# SunUEFI-miro

Standalone UEFI firmware and native Linux for the **Redmi K80 Pro** (`miro`, SM8750).<br>
Boot Android or Debian sid with GNOME on Wayland from the same phone.

[简体中文](README.md) · **English**

[![Release](https://img.shields.io/github/v/release/PhorusYu/SunUEFI-miro?include_prereleases&style=flat-square&label=release)](https://github.com/PhorusYu/SunUEFI-miro/releases)
[![License](https://img.shields.io/badge/license-see%20LICENSE.md-blue?style=flat-square)](LICENSE.md)
[![Kernel](https://img.shields.io/badge/kernel-7.3.3-informational?style=flat-square)](docs/devel/linux/kernel.md)

[Get started](docs/user/getting-started.md) · [Install](docs/user/install-from-artifact.md) · [Status](docs/status.md) · [Build from source](docs/devel/building.md)

</div>

## Download and install

[v0.1.0](https://github.com/PhorusYu/SunUEFI-miro/releases/tag/v0.1.0) is the first experimental pre-release for the Redmi K80 Pro. The full installation from download to first boot still needs an end-to-end test on miro.

For installation with the Android boot helper, download `SunUEFI-Miro-1.0.0.zip`, `esp.sparse.img` and `root-debian-gnome.sparse.img.zst` from the release assets. Decompress the root image with `zstd -d root-debian-gnome.sparse.img.zst`, then follow the [installation guide](docs/user/install-from-artifact.md). The fourth asset, `SunUEFI-UEFI-Fastboot.img`, is for [booting UEFI temporarily](docs/user/temporary-boot.md).

## Features

- **Dual boot.** The combined boot image (`SUNUEFI-SPLITv1`) repacks `boot_a` losslessly, keeping the stock Android kernel, `recovery` and `vbmeta`. Pick Android or Linux at startup; no computer needed to switch.
- **A complete desktop.** Debian Sid with GNOME on Wayland, Chinese by default, 120 Hz native panel, ten-point touch, brightness control and working screen wake.
- **Real GPU acceleration.** Adreno 830 with Zap shader and GMU firmware; Mesa 27 brings Freedreno OpenGL 4.6 and Turnip Vulkan 1.4, so Firefox WebGL and Minecraft run directly.
- **Wireless and audio.** Wi-Fi 7 (`ath12k`, stock MAC address preserved), Bluetooth A2DP playback, stereo speakers, dual microphones and USB-C headphone output.
- **Power and thermals.** Four power profiles (saver, balanced, performance, sustained) backed by TuneD; the sustained profile reaches 9490 multi-core in Geekbench 7.
- **Hardware encoding and remote desktop.** The `qcom-iris` VPU exposes `h264_v4l2m2m`; routing uu-remote through it drops whole-system load from 3.6 to 0.69.
- **Safe charging and battery.** A `bq27z561` fuel gauge plus `miro_mca` charging control with PD/PPS current limits, constant voltage, and thermal and voltage protection.

> The cameras cannot capture images, and fingerprint unlock is unavailable. See the [hardware status](docs/status.md) for device test results.

## Build

Build the UEFI firmware and Android helper on x86_64 or ARM64 Linux with Docker. Building the Debian GNOME image requires an ARM64 Linux host and a privileged container.

```bash
git clone https://github.com/PhorusYu/SunUEFI-miro.git
cd SunUEFI-miro
./build.sh sources
```

See the [build guide](docs/devel/building.md) for device-specific inputs, container setup and commands for each artifact.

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
