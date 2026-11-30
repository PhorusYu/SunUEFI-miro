# 构建手册

在电脑或 CI 上用 `./build.sh` 构建 UEFI 镜像、Android 引导助手和 Debian GNOME 系统镜像。miro 只适配 Debian sid + GNOME Wayland，所以发布物里的系统镜像只有这一种。所有构建都只在本机和容器里进行，不会向连接的手机写入。

## 环境要求

| 目标 | 构建机 | 容器权限 |
| --- | --- | --- |
| UEFI 镜像、Android 引导助手模块 | x86_64 或 ARM64 的 Linux，装有 Docker | 普通容器 |
| 完整系统镜像（Debian GNOME） | ARM64 的 Linux，装有 Docker | `--privileged`，用于 chroot 和挂载 |

GitHub Actions 使用 `ubuntu-26.04` 运行主机检查，用 `ubuntu-26.04-arm`
构建固件、内核和发行版镜像。实际编译依赖来自下面的 Debian 构建容器，
与 GitHub runner 的 Ubuntu 版本分开管理。

## 取得源码和主机检查

```sh
./build.sh sources     # 取得固定版本的上游子模块，不递归下载测试数据
./build.sh check       # 主机检查，不需要手机
```

上游源码放在 `upstream/`，固定在指定提交。本地修改在 `patches/`、`uefi/`、`linux/`、`tools/`。构建在 `build/` 下的副本里应用补丁，不要改构建副本。
只构建某一部分时，可用 `./build.sh sources --group firmware`、`--group kernel`
或 `--group devices` 获取该阶段的子模块。它们与完整构建共用同一份源码锁，
不拉取其他阶段的子模块或上游测试数据。

## 构建容器

基础镜像记录在 `config/build-container.json`，定义是 `containers/Dockerfile`。Debian 基础镜像优先从 ECR Public 下载，元数据下载失败时改用 Docker Hub，两个来源固定同一个 OCI 摘要。

```sh
python3 tools/build_container.py     # 生成镜像 sunuefi-builder
```

APT 包版本会被记录，但构建结果不保证逐字节一致。

## UEFI 和引导助手

单独构建固件和引导助手时，先运行 `./build.sh sources --group firmware`。

```sh
docker run --rm -v "$PWD:/workspace" -w /workspace sunuefi-builder bash -euc '
  git config --global --add safe.directory /workspace
  git config --global --add safe.directory "/workspace/*"
  python3 -m venv .venv
  source .venv/bin/activate
  python -m pip install -r requirements-build.txt
  ./build.sh uefi --target miro
  ./build.sh module
'
```

`./build.sh uefi --target miro` 使用 `vendor/miro` 的板级输入和 `patches/firmware`，输出 `artifacts/product/MiroUEFI-product.img` 和 `manifest.json`。镜像文件名跟随 `SUNUEFI_TARGET`：不带 `--target` 时仍沿用历史名 `PianoUEFI-product.img`，打包脚本 `tools/package/release.py` 目前也按这个名字取件。完整 UEFI 构建还需要本地提取的原厂材料，见[本地输入](local-inputs.md)。

`./build.sh module` 读取刚构建的产品，编译前置选择器和静态 ARM64 工具（BOOT 重打包、前置请求、分区/镜像工具、`e2fsck`／`resize2fs` 与 F2FS 工具），生成 `artifacts/android/SunUEFI-Miro-版本.zip`、`manifest.json` 和 `SHA256SUMS`。它不需要手机、原厂 BOOT 或私有采集目录，Android 内核在模块安装时从设备当前 BOOT 提取。默认从经过签名校验的 Debian ARM64 软件包准备编译用的 sysroot，不执行其中的 ARM64 程序。输入和安装行为见 [Android 引导助手](boot/android-module.md)。

合体 BOOT 的底层工具单独提供：

```sh
./build.sh trampoline --stock-boot 当前ROM的boot.img --output 输出目录   # 生成前置选择器入口
./build.sh boot-repack                                                   # 编译原生 BOOT 重打包 / 还原工具
./build.sh boot-request --sysroot ...                                    # 编译 piano-boot-request
./build.sh module-package --inspect                                      # 模块打包工具，只检查已有输入
```

原理见[合体 BOOT](boot/combined-boot.md)。

## miro 音频拓扑

在 Linux 主机安装 `m4` 和 `alsatplg`（Debian 的 `alsa-utils` 包），准备包含 `audioreach/audioreach.m4` 的 [AudioReach 模板目录](../../THIRD_PARTY.md#miro-音频)，然后运行：

```sh
./build.sh miro-audio --topology-source /path/to/audioreach-topology
```

源码是 `linux/bsp/topology/miro.m4`，默认输出 `build/miro-audio/Xiaomi Redmi K80 Pro-tplg.bin`。可用 `--output /path/to/file.bin` 更改输出位置。命令只构建拓扑；手机使用的固件路径为 `/lib/firmware/qcom/sm8750/Xiaomi Redmi K80 Pro-tplg.bin`，对应 UCM2 配置在 `linux/bsp/common/usr/share/alsa/ucm2/Qualcomm/sm8750/Xiaomi-Redmi-K80-Pro/`。

下面的流程只覆盖 Debian GNOME，这是 miro 唯一适配的系统。仓库的 CI 里另有 KDE、Denial、Nyarch、Arch Denial 和 SteamOS 五个构建目标，但都没有在 miro 上验证，不随发布提供。

## 完整系统

产品目标共用同一份内核和 UEFI，只在 Debian GNOME 上构建根系统：

| 目标 | 根系统 | 构建目录 |
| --- | --- | --- |
| `debian-gnome` | Debian sid + GNOME | `build/distros/release` |

CI 里的另外五个目标各自走 `./build.sh <目标>-rootfs`，输出到 `build/distros/<目标>-piano`；它们都没有在 miro 上验证，不随发布提供。

[发布配置](../../config/release.json)选择内核版本和[补丁系列](../../patches/linux/README.md)，
其中包含硬件适配、Gunyah 和 CachyOS BORE 调度补丁。实际使用的提交记录在
`build/release/source-manifest.json`，内核和模块输出到 `artifacts/kernels/release/`。
具体改动见[内核与调度配置](linux/kernel.md)。

重建内核时，旧的产物清单先作废，编译完成后才原子发布新的，避免旧 Image 配新模块。

### Debian

```sh
./build.sh linux
./build.sh release-rootfs                    # --desktop kde|denial 属 CI 目标，未在 miro 验证
./build.sh package --root-size-mib 8192
python3 tools/package_sparse_images.py --bundle artifacts/release --output artifacts/fastboot-sparse
```

已有根系统时，运行 `./build.sh esp` 只生成启动镜像，不重新导出 root 镜像。
启动镜像默认使用 BLS Type #1：内核、initramfs 和设备树（DTB）分开放在
`/linux/<release>/`，启动项放在 `/loader/entries/`。
SimpleInit 的“启动 Linux”进入 systemd-boot，菜单停留三秒，可以选择保留的旧内核。
加 `./build.sh esp --boot-layout uki` 可改为将这些文件和启动参数封装为
`/EFI/Linux/linux-<release>.efi`（UKI）。
UKI 打包使用 systemd 的 `ukify`，stub 来自 `config/release.json` 固定并校验的
Debian ARM64 `systemd-boot-efi` 包；默认 BLS 构建不需要 ukify 或 stub。
同一个软件包还提供 ARM64 systemd-boot，安装在 ESP 的
`EFI/systemd/systemd-bootaa64.efi` 和标准后备路径 `EFI/BOOT/BOOTAA64.EFI`。
单独提取的文件可通过 `--stub`、`--systemd-boot` 指定，`--ukify` 指定打包工具。

initramfs 的 BusyBox、分区识别工具和依赖库也由 `config/release.json` 固定并校验，
在临时目录解包，不从各发行版根系统取库。内核模块和设备固件使用共享产品的同一份输入，
因此同次构建的系统可以使用同一个启动镜像。

基础系统已经构建过时，用 `./build.sh release-rootfs --resume` 更新内核、硬件包和配置，不重建桌面根。
需要重编的覆盖包沿用 CI 的独立 sid 构建根。续建保留桌面根已有的软件源配置，覆盖包编译只使用 Debian 官方源；项目本身还没有发布软件源（见[软件源与文件归属](#软件源与文件归属)）。
`./build.sh rootfs --distro ID --desktop ID --plan` 会列出发行版和桌面组合的计划，上表是成品构建目标。

内核和桌面包的并行度默认按 CPU 配额与可用内存选择，可用 `--jobs` 覆盖。
桌面包共用 `build/ccache`（或 `CCACHE_DIR`），FFmpeg、Mutter、GSD 和 GDM
会先校验并复用完整运行包。FFmpeg 构建中断后加 `--resume`，保留同一源码的对象文件。
x86 主机用 `./build.sh ffmpeg --sysroot 已完成的sid_ARM64根目录` 构建：编译器、链接器
和 make 在宿主 CPU 原生运行，头文件与库来自 ARM64 sysroot；QEMU 仅执行目标程序。
其他桌面包的 `--sysroot`／`--rootfs` 入口使用相同的原生编译工具。
宿主需安装 Clang、LLVM、AArch64 binutils、patchelf 和 ccache；Ninja 项目安装宿主 Ninja。
交叉编译使用 GNU 汇编器与链接器，保留 Debian 的符号版本表和调试信息处理。
产品 CI 使用原生 ARM64 构建机，缓存与源码、补丁匹配的 Debian 运行包。


已有 sid ARM64 根目录时，可以单独重建这三组包：

```sh
sudo ./build.sh mesa --sysroot build/distros/release/rootfs
sudo ./build.sh sensors --sysroot build/distros/release/rootfs
sudo ./build.sh ffmpeg --sysroot build/distros/release/rootfs
```

### 共用构建与缓存

`Build products` 先准备一次 ARM64 构建容器，再并行构建 UEFI 和 Android 模块、内核包与设备包（含相机包），覆盖包随后按 Debian 构建。中间产物不增加用户下载项，各阶段的日志仍合并进 `logs.zip`。仓库目前没有对外发布软件源，覆盖包索引只在本次构建内使用，见[软件源与文件归属](#软件源与文件归属)。

Debian 覆盖包在由官方签名 sid 源引导的 ARM64 构建根中编译。各包按原生配方安装构建依赖和运行依赖。完整桌面、文字编辑器和 Chromium 由系统镜像阶段安装；这些应用的依赖不影响覆盖包构建。

`config/release.json` 的 `debian.apt_policy` 为 `snapshot-recorded`、`debian.snapshot` 为
`20261201T000000Z`，因此构建固定使用
`https://snapshot.debian.org/archive/debian/20261201T000000Z`，而不是随时变化的 sid 镜像。
快照的 Release 会过期，所以配方会在 chroot 里写入 `/etc/apt/apt.conf.d/99snapshot`
关闭有效期检查；`debootstrap` 遇到偶发的单包下载失败会保留缓存重试三次。
要换时间点，改 `debian.snapshot` 并确认 `patches/` 下各系列覆盖该时间点的包版本；
临时改用其它镜像可以设 `SUNUEFI_DEBIAN_MIRROR`，它会同时作用于 debootstrap 和桌面配方。

镜像检查同时核对已安装的包和桌面外壳的实际文件；GNOME 的桌面外壳由 `task-gnome-desktop` 带入，缺项即构建失败。

每个目标使用独立的构建目录（`build/distros/release` 与 `build/distros/<目标>-piano`），不要把一份构建目录复制成另一个目标续建。
镜像组装读取发布任务验签成功后传来的包清单；重跑重新构建了包时，也不会读回旧清单。

同一轮任务通过 GitHub Actions 产物传递构建器、共享固件和内核、设备包及
覆盖包。不依赖跨轮缓存保留这些输入；下载后继续核对原构建清单和归档摘要。
成功后删除本轮中间归档，下载区只留产品和日志；失败的归档保留七天供重跑。

完成缓存只在构建、源码和输出校验成功后发布。缓存键包含构建器、绑定源码、补丁、配置、架构、工作区路径及实际容器镜像 ID。内核恢复保留 Image、完整模块集及外部模块构建需要的配置、符号表和头文件；原生内核入口仍核对 SOURCE、编译器、配置、模块 hash 和 vermagic。root job 检查不匹配时停止，不自行重新编译或混用旧产物。UEFI 缓存保留原有构建标记、同核心模块身份与完整文件摘要，不把未完成的构建标为完成。

内核只绑定 `config/release.json` 的 `kernel` 子对象，按规范化 JSON 记录内容与 SHA256；修改 sensors、Mesa、登录或其他根系统配置不使内核缓存失效，内核配置、源码与工具链变化仍会失效。旧内核清单只保存整份配置文件摘要，无法还原当时的子对象，需要正常构建一次生成新记录；不会改写旧清单来跳过构建。

桌面覆盖包的选择不参与内核缓存。内核和其他原生包共用归档读取与下载校验；修改这部分代码仍会更新内核缓存键。

固定 LLVM 归档、固件中间对象及 ccache 分开缓存，避免每次下载工具链或因小改动完全丢失对象缓存。只保存 LLVM 压缩归档，不把展开后十余 GiB 的目录占满 Actions cache。构建容器按 Dockerfile、固定基础镜像及构建器区分，载入时核对归档摘要和 OCI 镜像 ID。每种共享缓存只有一个写入 job，本地入口通过文件锁串行更新并原子发布缓存记录。
LLVM 缓存缺失时重新下载同一官方归档，并核对固定的 SHA256。

本地需要连续构建多个目标时，在已准备好的构建环境里使用同一入口：

```sh
python3 tools/build/shared_products.py ensure --kind firmware
python3 tools/build/shared_products.py ensure --kind kernel
# 后续只校验共用产物；输入不匹配则停止
python3 tools/build/shared_products.py verify --kind firmware
python3 tools/build/shared_products.py verify --kind kernel
```

这些命令只由 CI 或维护者的本地共用构建调用，不改变 rootfs 的安装过程。成品缓存只收录已完成的覆盖包档案与清单，不保存半装好的构建根。复用前仍准备新的发行版基底，核对实际构建容器、源码与配方、所用内核接口、已安装包、仓库配置和索引。任一输入不匹配就重编，不把滚动仓库锁在旧索引上。

覆盖包构建更新了编译缓存时，即使随后有包编译失败，CI 也会保存 ccache。重跑只复用输入匹配的编译结果；未完成的包组不能发布。直接复用完整包组时，不重复上传未变的编译缓存。

只改主机检查入口不会使产品缓存失效；UEFI 的变量处理脚本只影响固件缓存。

CI 实际重编覆盖包时，使用该次运行和重试编号增加原生包修订号：Debian 在配方版本后加 `+sunuefi.<运行编号>.<重试编号>`（`tools/build/overlay_release.py`）；CI 里 Arch 目标的 pacman 包用 `pkgrel` 的数字子修订。属于同一源包的多个二进制包保持同一版本。命中缓存或直接使用 Debian 官方签名的 FastRPC 包时，保留原版本和原文件；本地构建默认仍使用配方版本。

同一类实现不重复安装，例如不会同时安装两种 JACK 实现。
镜像完成后回读这一批实际装入的版本。

只改 `tools/repo/` 下的软件源发布逻辑时，UEFI 和输入不变的覆盖包可以复用缓存；这段代码不改变任何已公开的下载地址，因为项目还没有发布软件源。

`./build.sh camera-package` 在构建容器中生成 `piano-camera` 的 ARM64 原生包；Debian 用 `.deb`，CI 的 Arch 目标另出 pacman 变体。
相机包使用发行版的用户空间接口头文件和静态库，不依赖某一次内核编译。
缓存按相机源码、依赖补丁、配方、版本和构建器区分；只更新内核时复用原包。
发布版本和最低内核元包版本在 `config/release.json` 的 `camera_package` 中；
相机源码或构建器的静态库更新后，如果生成的文件与已发布的包不同，就提升
`revision`。同一版本不覆盖不同文件，旧包仍可用于回退。

本地和 GitHub 的完整构建走同一个 `release-rootfs` 入口。默认系统包含中文界面、拼音输入法、Chromium、GNOME 动画和蓝牙地址自动初始化。根系统生成后会检查这些软件包和必需文件，结果记录在 `manifest.json` 的 `default_system`，缺少任何一项构建就失败。

Debian 只构建 sid，不混用 stable 或 backports。`release-rootfs` 从独立的 sid 构建根编译 sensors、FFmpeg 和桌面包，再将对应的原生包装入镜像。CI 保留编译缓存，但按 sid 配置和构建器区分缓存，并由软件包构建器检查所选源码版本后复用。

缺少的设置由 `xdg-desktop-portal-gtk` 补齐。GTK 应用可自行选择 Wayland
输入法或 XWayland 下的 Fcitx 插件，无需全局设置 `GTK_IM_MODULE`。

Debian 镜像用 `update-alternatives` 选择 `wireless-regdb` 包自带的上游签名版本。
数据库与签名一起切换，普通 APT 更新会保留该选择；共用内核仍用上游公钥验签。
已有 Debian 安装可运行
`sudo update-alternatives --set regulatory.db /lib/firmware/regulatory.db-upstream`，
重启后内核会重新读取数据库。

### 单独构建的板级文件与软件包

CPU 型号由 `linux/dts/piano-cpu-model.dtso` 给八个 CPU 节点加标准 `model` 属性，内核补丁把它输出为 `/proc/cpuinfo` 的 `model name`，让 GNOME 显示 Snapdragon 8 Elite。MIDR、核心拓扑、时钟和板型号保持原值。

`./build.sh gsd --sysroot 已完成的基础根目录` 在独立副本里编译带 miro 自动亮度策略的 gnome-settings-daemon，使用原厂 lux 阈值和延迟，不修改传感器读数，由 APT 安装。默认的 `release-rootfs` 会自动完成这一步，策略只匹配 `xiaomi,piano` 板级标识。

单独构建时使用了其他输出目录，可通过 `release-rootfs --mutter-dir 输出目录/runtime` 选择；组装前会检查源码、补丁和软件包摘要。

## 软件包与更新标准化

硬件支持应能安装到干净的受支持发行版中，再通过发行版包管理器升级、卸载和
回退。产品镜像是这些软件包和首次安装默认设置的组合，不应成为硬件适配
唯一能生效的环境。下面区分已经使用的原生包和仍由构建脚本复制的文件；
未完成的实施工作见[发布要求中的开发清单](release.md#未完成的开发工作)。

| 内容 | 现有安装方式 | 标准化方向 |
| --- | --- | --- |
| 设备树 | 组合板级 DTB、overlay 和绑定转换，按内核版本打包 | 生成启动文件时选取同版文件，逐步收敛到内核源码中的板级设备树 |
| Linux 设备固件 | 显示校准和触屏通过[原生包](../../linux/bsp/README.md#设备固件包)安装，其他固件仍由组装脚本安装 | 发行版提供通用固件，设备包补齐板级固件 |
| ALSA UCM、udev 及音频拓扑 | 成品安装 `piano-device-config` 和 `piano-audio-topology` | 开源拓扑随独立包更新，剩余硬件运行文件继续按组件打包 |
| 相机 | Debian 包装入 `piano-camera`（pacman 变体只服务 CI 的 Arch 目标）；`v4l2loopback` 随匹配内核安装 | 相机仍不可用：四颗传感器都不在 I2C 应答，主摄 OVX8000 从未出图；出图后由标准 libcamera 路径接管并移除过渡服务 |

Linux 设备固件包括 ADSP、CDSP、ath12k、蓝牙、GPU、
VPU、内屏和触屏文件，来源由 `config/release.json` 和组件清单记录。
原厂固件的许可与再分发条件需逐项核对，不能由本项目源码许可覆盖。
通用 Adreno 固件由 Debian 的 `firmware-qcom-soc` 提供。原厂 AQE、SQE 与这些公开版本不是同一份
文件，不宜只按文件名替换；板级 ZAP 也不同于 Qualcomm 参考板的签名版本。
SunUEFI 固件和 Android 引导助手使用另一条更新链；安装 Linux 内核或硬件包
不应顺带覆盖 Android BOOT。

### 内核软件包

Debian 优先复用选定内核的 `make bindeb-pkg`，提供按 ABI 版本命名的
`linux-image-<release>`、`linux-headers-<release>`，再由元包依赖最新版本。
提供按 release 命名的内核和 headers 包，`linux-piano` 与
`linux-piano-headers` 元包选择最新版，让旧内核及模块可以并存；不得将
设备内核声明为可满足发行版原版 `linux` 的二进制模块依赖。

内核 release 必须区分会影响模块兼容性的修改，避免不同驱动占用同一个
`/usr/lib/modules/<release>/`。模块与内核的构建配置、导出符号必须匹配，
不能只比较 `vermagic`。headers 包需包含外部模块构建所需的生成头文件、
配置、脚本和 `Module.symvers`；`make headers_install` 导出的用户空间
接口头文件不能替代它，也不需要因安装设备内核就替换发行版 `linux-libc-dev`。
交叉构建时还需检查 headers 内附工具能在目标机运行。

```sh
./build.sh linux-package --format debian --output artifacts/packages/kernel/debian
```

CI 在 ARM64 构建器打包。交叉构建需要 ARM64 GNU 工具链及 libc；
内核和包构建共用同一套编译选项。加 `--plan` 可只检查命令。
headers 包校验 `Module.symvers`、生成头文件和构建工具架构；只发布内核和
外部模块 headers，不发布随 `bindeb-pkg` 生成的 `linux-libc-dev`。
内核 release 包含源码、配置和编译工具的摘要及 `config/release.json` 中
固定的 `abi_epoch`，不使用项目最新提交的时间。同一组输入清空缓存重建时，
模块目录不变。发布新的内核二进制或 headers 时，把 `abi_epoch` 更新为
比上一版大的 Unix 时间，并将 `package_epoch` 推进到不早于它的值。
`linux-piano-dtb-<release>` 随同发布完整板级 DTB；`piano-boot-config`
只更新板级 DTB、元包或引导配置时，只推进 `package_epoch`。软件包版本按
`abi_epoch`、`package_epoch` 的顺序比较，不改变现有内核 ABI；升级已安装
内核的设备树时，包管理器也会刷新启动文件。
只修改 Debian 内核打包规则时，递增 Debian 包修订号，保持内核 ABI 不变。
产品系统通过 `/etc/kernel/entry-token` 沿用初装启动镜像的 `linux` 标识；
在独立安装的发行版中装包时，由 `kernel-install` 选择该系统的标识。

DTB 与内核一同构建和按版本安装，避免旧内核使用被覆盖的新设备树。
长期把板级描述收敛到内核的 `arch/arm64/boot/dts/qcom/`，减少外部转换；
同次启动的动态内存和固件资源仍由 UEFI 通过标准设备树修正协议提供。

### 从装包到启动项

正常升级应由以下流程完成，而不是重新刷写整个 ESP：

```text
  → 处理外部模块及 depmod
  → 发行版 initramfs 工具生成对应版本的 initramfs
  → kernel-install 按所选布局安装内核、initramfs 和 DTB
  → systemd-boot 发现 BLS 启动项或 UKI
```

Debian 复用 initramfs-tools 和 systemd-boot 提供的内核、initramfs 钩子；
`piano-boot-config` 另装入 `usr/share/initramfs-tools/hooks/piano`，把板级固件带进 initramfs。
直接安装版本化内核包时，APT 也会先配置匹配的设备树与 `piano-boot-config`，再生成启动文件。
Debian 可能在挂载根之前加载数字信号处理器（DSP）驱动。`piano-boot-config` 的
initramfs 钩子会带上已安装的 ADSP、CDSP 固件头和分段，升级引导配置也会触发
initramfs 重建。两颗 DSP 在 miro 冷启动时的行为尚未记录为已验证项（未验证）；
保留的旧启动项不受这次重建影响。

固件、initramfs 工具及相关启动组件更新时，事务钩子重建所有已安装内核的启动文件。

systemd-boot 本身由发行版提供。成品启用 systemd 的 `systemd-boot-update.service`，
用软件包里的 EFI 文件更新启动分区上的副本，不需要写固件变量。`piano-boot-config`
让该服务等已安排的启动分区挂载完成；未配置启动分区挂载时，不额外启动挂载任务。
APT 配置软件包时执行更新，可能补录固件启动项；目标 ESP 没有 systemd-boot 时，
Debian 包脚本可执行首次安装并接管默认 EFI 文件。

Debian 把 ESP 挂在 `/boot/efi`，APT 管理的内核文件仍留在根文件系统的 `/boot`。
自己安装发行版时，也可以选择 `/efi` 等标准位置。用 `bootctl --print-esp-path`
查看 ESP，用 `bootctl --print-boot-path` 查看 `kernel-install` 写启动文件的位置。
没有独立的 XBOOTLDR 分区时，两者通常相同。

安装 miro 内核时，`piano-boot-config` 在 initramfs／UKI 已生成、systemd 写入前
检查启动分区能否容纳新文件。在 FAT 上更新同一个入口时，只预留文件增长所需
的空间；安装另一个版本仍要容纳完整的新入口。如果空间不足，安装会先停止并提示
从包管理器卸载不用的旧内核，不会为了给新版本腾空间而删除已有入口。

默认 `/etc/kernel/install.conf` 为 `layout=bls`；需要 UKI 时改为 `layout=uki`。
Debian 的内核文件在 `/boot`，运行
`sudo kernel-install add "$(uname -r)" "/boot/vmlinuz-$(uname -r)"`，
或为需要添加的其他版本明确指定 release 和内核文件。BLS 使用 systemd 的
`90-loaderentry.install`；UKI 使用 `60-ukify.install` 和 `90-uki-copy.install`。
`/etc/kernel/cmdline` 可以覆盖包内的默认启动参数，
`/etc/kernel/devicetree` 可以覆盖默认 DTB 选择；这些管理员配置优先于 `/usr/lib/kernel/`。
包管理器升级保留 `/etc/kernel/install.conf` 等可修改配置。
根设备可设为 `root=UUID=…` 或 `root=PARTUUID=…`，包内默认使用 `root=LABEL=PIANOROOT`，
不带首次安装 initramfs 使用的私有参数。

启动文件按安装标识及内核版本命名，菜单名称取自目标系统的 `os-release`；
仍可通过标准 UEFI 启动项改用其他引导程序。
共用的初装启动项不设排序键，升级后由发行版生成的入口优先；
仍可从菜单选择旧入口，也可改用自己的启动参数、名称和更新方式。

成功安装新启动项以后，启动分区保留最新内核和一份回退内核；连续升级但还没重启时，
优先把正在运行的版本留作回退。通过 systemd 的 `bootctl` 移除更早的 miro 启动项及
不再被引用的文件，不改其他系统的引导。设备内核按 release 使用
不同包名，旧版本的模块和 DTB 仍由包管理器管理；需要回退时，在 systemd-boot 菜单选旧版。
相机 `v4l2loopback` 模块也按 release 并存，由内核元包安装匹配版本并交给
包管理器更新模块索引。
卸载旧版内核会移除该版本的启动项，不删除其他系统的启动项。
原生包要求 systemd 258 或更高版本。如果同一版本从 BLS 切换成 UKI，
卸载也会调用 systemd 的 BLS 插件清理旧启动项。
更新前应保持 ESP 正常挂载且空间充足；initramfs 生成失败时，先修复报错，
保留原内核与启动文件，不继续卸载旧版。

### 软件源与文件归属

包内程序不放进留给管理员的 `/usr/local`；默认配置、服务和状态目录使用
发行版约定，升级保留密码、机器身份、配对、游戏和用户修改。
普通用户空间组件只依赖实际使用的接口与库版本，不因内核重新构建就全部重编。

软件包管理与硬件接口标准化分别完成。把现有相机 daemon／loopback 打成原生包，
不等于标准 CAMSS／libcamera 已经打通。
源码和配方随包可取得，通用补丁被上游收录后删除本地副本。

**本项目至今没有发布任何软件源。** `piano-boot-config` 会写入 `https://sunuefi-repo.okassets.uk`
（`tools/package/boot.py:18`），但这只是上游基础设施留下的地址：该域名下没有已发布的索引，
文档曾写过的 pacman 端点实测 404，不要把任何 URL 当成能用 `apt` 或 `pacman` 安装的来源。
`tools/repo/publish.py` 生成签名索引并上传 R2，同样属于上游基础设施，还没有在本项目跑通：

- `publish.py` 维护 `apt`、`sunuefi`、`sunuefi-steamos` 三个仓库前缀；上传先完成不可变包文件和签名，
  再提交索引，同名文件内容变化即拒绝，保留旧包、不执行远端删除。
- APT 先上传 SHA512 和 SHA256 的 `by-hash` 索引，再更新 `InRelease` 作为提交点；
  上传中断时可以从上一份完整索引继续。
- 共享内核包完成后 CI 才构建覆盖包；`build-products.yml` 的 `repository` 步骤只在共享内核任务成功时运行。

同一上游内核版本的新 ABI 必须推进 `abi_epoch`，避免摘要的字母顺序决定升级方向。

依据：[Debian 内核包与钩子](https://kernel-team.pages.debian.net/kernel-handbook/ch-update-hooks.html)、
[`kernel-install`](https://www.freedesktop.org/software/systemd/man/latest/kernel-install.html)。

## 产物位置

| 目录 | 内容 |
| --- | --- |
| `artifacts/product/` | `MiroUEFI-product.img`（`--target miro`）和 `manifest.json` |
| `artifacts/android/` | 引导助手模块 `SunUEFI-Miro-版本.zip`、`manifest.json`、`SHA256SUMS` |
| `artifacts/kernels/release/` | 内核 Image、模块和 `manifest.json` |
| `artifacts/release/` | `package` 的输出：`esp.img`、`root.ext4.img` 和 `manifest.json` |
| `artifacts/fastboot-sparse/` | 稀疏版 `esp.img`、`root.ext4.img`，以及 `manifest.json` 和 `SHA256SUMS` |
| `artifacts/installer/` | `installer` 的默认输出目录 |

## CI 下载

GitHub Actions 的 **Build products** 先做[主机检查](testing.md#ci-检查)。发往 `main` 的 PR
到此结束；合入后只构建受改动影响的产品。也可以手动选择 `all`、`uefi`、`linux` 或任一发行版。
只改文档会检查，但不编译，安装指南 `docs/user/install-from-artifact.md` 除外。选择规则在
`tools/ci_build_targets.py`。
同一分支的产品任务排队串行执行。后一次提交不会顶掉等待中的任务，也不会在前一轮镜像安装软件包时更新软件源索引。

| 下载名称 | 内容 |
| --- | --- |
| `SunUEFI-Module.zip` | Android 引导助手模块 ZIP |
| `SunUEFI-UEFI-Fastboot.zip` | 用于 `fastboot boot` 的独立 UEFI 镜像 |
| `SunUEFI-ESP.zip` | 所有目标共用的稀疏 ESP 镜像 |
| `SunUEFI-Root-发行版.zip` | 对应[构建目标](#完整系统)的稀疏 root 镜像 |
| `logs.zip` | 合并的构建日志、来源清单和校验记录 |

成功构建在 Actions 留下 `downloads.json`，以上 ZIP 由 Cloudflare R2 提供下载。模块、UEFI
镜像和 ESP 每次只上传一份，root 镜像按发行版分别上传。安装时使用同一次构建的 root 和 ESP，
见[安装指南](../user/install-from-artifact.md)。

## 安装器

`./build.sh installer` 和 `./build.sh install` 是两件事。

`installer` 只在电脑上整理文件。它把 `install_piano.py`、启动脚本 `install.sh` 和 `install.cmd`、`INSTALL.md`、校验记录复制到一个新目录，`--bundle artifacts/release` 会把磁盘镜像一并放进 `bundle/`，`--product` 则只放 UEFI 镜像。目录必须是新的，已有的目录会被拒绝。

`install` 才会连接手机，由 `tools/install_piano.py` 提供三个操作。该工具仍按上游 piano 设备识别
（`discover_serial` 要求 `ro.product.device == piano`，提示文案也写着小米平板 8 Pro），
所以在 miro 上是未验证路径：

| 操作 | 作用 |
| --- | --- |
| `inspect` | 只读检查手机的分区表（默认） |
| `plan` | 检查手机和镜像，生成安装计划 |
| `apply --plan 计划.json --bundle 镜像目录 --execute` | 更新已有的 `sunuefi_esp` 和 `sunuefi_root`，并读回校验 |

命令行安装器只更新已有的独立分区，首次分区在引导助手里完成。不带 `--execute` 时不会写入任何内容。

## 继续阅读

[仓库地图](repository-map.md)、[测试](testing.md)、[发布要求](release.md)、[贡献指南](../../CONTRIBUTING.md)。
