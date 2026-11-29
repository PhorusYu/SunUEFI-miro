# 本地输入与复现边界

本页列出完整构建所需的本地输入。代码仓库不包含被 `.gitignore` 忽略的文件；下表说明每个构建目标需要哪些外部输入，以及由哪个脚本读取或核对。

## 按目标选择输入

| 目标 | 必需输入 | 校验来源 | 准备方式 |
| --- | --- | --- | --- |
| 产品固件 | `vendor/miro/`（板级 DTB、xbl-config DTB、早期 DXE、原生模块清单） | `tools/piano_vendor_inputs.py` 按 `SUNUEFI_TARGET` 核对哈希 | 仓库已内置清理后的板级文件；通过 `python3 tools/piano_vendor_inputs.py` 验证（`--target piano` 时改读 `vendor/piano/`） |
| 救援 RAM 内核 | 对应提交的内核源码、config、编译器，静态 ARM64 BusyBox | `linux/kernel-profiles.json`（`stable`/`next` 的提交；两个 profile 的 `hardware_verified` 都是 `false`） | `python3 tools/build_kernel.py --profile stable --mode ram`；`--dtb` 传明确核实过的最终板级 DTB，脚本不提供隐式替代 |
| 完整 Linux 内核 | 干净的内核 worktree、公共配置、编译器 | `build/release/source-manifest.json` | `./build.sh linux` |
| 完整设备树 | ROM base DTB、stock DTB overlay、live DTB、`linux/dts/*.dtso`、dtc/fdtoverlay | `tools/build_piano_full_dtb.py`（输入固定 SHA256 与 debian/内核提交） | `python3 tools/build_piano_full_dtb.py --kernel-tree <内核源码> --output-dir <输出目录>`；默认输入指向不入库的 `private/analysis/`。`tools/compose_piano_dtb.py` 是显示拓扑候选工具，需另加 `--base` 和 `--variant boe\|csot`，不能当作完整设备树入口 |
| 磁盘根系统与 ESP | ARM64 根文件系统、内核与模块、BusyBox、DTB | `tools/package/release.py` 调用 `tools/package_release.py` 核对输入哈希 | `./build.sh package` |

## 原厂提取与原生模块

- `tools/dev/capture_device.py` 从已取得 root 权限的手机提取原厂分区与设备树：`--output` 必填，`--serial` 可选（多台设备时指定，不写入输出）。
- `vendor/miro/` 中的原生 PE、DEPEX 和 DTB 已经过清理，移除了主机专属的序列号、种子和启动参数，由 `tools/piano_vendor_inputs.py` 固定哈希并核对。`vendor/piano/` 是同一套脚本为上游 `piano` 目标准备的对应副本。
- 历史 GPT 采集仅供测试重放使用，产品固件直接读取当前设备的 GPT，不与历史整表快照比对。

## 环境与字体

固件构建环境使用 `upstream/Mu-Silicium`、`.venv` 以及 `tools/build_stage0.sh` 的 BaseTools 补丁。字体来源与校验值见[第三方来源](../../THIRD_PARTY.md)。
