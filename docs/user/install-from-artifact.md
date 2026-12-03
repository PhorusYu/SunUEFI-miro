# 安装指南

> [!IMPORTANT]
> [v0.1.0](https://github.com/PhorusYu/SunUEFI-miro/releases/tag/v0.1.0) 是实验性预发布版。miro 实机尚未完整验证「下载 → 助手安装 → 首次开机」的流程。
> 除明确标注「实机验证」的部分外，本页所述步骤仍需验证。



在手机上用 SunUEFI 引导助手安装 Linux：创建独立分区，写入启动镜像和系统镜像，再选择从 Linux 启动。镜像解压后，助手安装不需要电脑，也不用填写序列号。这是目前创建独立分区的唯一途径，但整条链路还没有在 miro 上走通；第一次安装的简要路线见[快速上手](getting-started.md)。

## 准备

手机已解锁 Bootloader，并安装了 SukiSU 或带 WebUI 的 KernelSU，重要数据已备份。官方 Magisk 需要 MMRL 等支持 WebUI 的管理器。

### 下载

从 [v0.1.0 Release](https://github.com/PhorusYu/SunUEFI-miro/releases/tag/v0.1.0) 的 Assets 下载以下文件。也可以按[构建手册](../devel/building.md)自行构建。

| 文件 | 用途 |
| --- | --- |
| `SunUEFI-Miro-1.0.0.zip` | 引导助手模块 |
| `esp.sparse.img` | 启动镜像（EFI 系统分区） |
| `root-debian-gnome.sparse.img.zst` | Debian GNOME 系统镜像，使用前先解压 |
| `SunUEFI-UEFI-Fastboot.img` | 仅用于[临时启动](temporary-boot.md)，助手安装不需要 |

在有 `zstd` 的环境（例如 Android 上的 Termux 或电脑）中解压根系统镜像：

```sh
zstd -d root-debian-gnome.sparse.img.zst
```

把模块 ZIP、`esp.sparse.img` 和解压得到的 `root-debian-gnome.sparse.img` 放到手机上。不要解压模块 ZIP，也不要把 `.zst` 文件直接交给助手。助手按内容识别稀疏镜像；自行构建得到的 `esp.img` 和 `root.ext4.img` 无需转换。

## 1. 安装引导助手

在 SukiSU 或 KernelSU 的模块页面选择模块 ZIP。安装提示出现时：

* 音量＋：安装或更新引导，保留当前 Android 内核。
* 音量－：只安装助手，稍后在 **维护** 页点 **重新安装引导**。
* 30 秒内没有按键：按音量－处理，只安装助手。

已经装有相同版本的引导时会自动跳过。安装完成后正常重启，在模块卡片上点 **打开 WebUI**。

自定义 GKI 只要使用兼容的引导格式，也会原样保留，不需要先换回原厂内核。若提示当前 BOOT 的校验信息缺失或与内容不一致，确认它就是目前能正常启动 Android 的引导后，按提示在 30 秒内按下并松开音量－三次继续；音量＋或超时取消。无法识别的内核入口、空间不足或不能完整还原的镜像仍会停止安装，并显示原因。

> [!WARNING]
> 首次安装引导，或 HyperOS 更新恢复了原厂 BOOT 之后重新安装时，如果提示无法确认 Bootloader 已解锁，可能是状态伪装模块隐藏了真实状态。只有临时 Root、实际并未解锁的设备写入引导才可能变砖。确认设备确实已解锁后，在 30 秒内按下并松开实体音量－键三次继续。按音量＋键或超时都会退出，不写入任何内容。这个确认只对本次安装有效。

## 2. 创建独立分区

打开 **存储** 页，点 **创建独立分区**，选择分给新系统的容量并确认。完成后正常重启一次，再打开助手。手机上已有 `sunuefi_esp` 和 `sunuefi_root` 时跳过这一步。首次分区在设备上还没有验证过，见[已知问题](known-issues.md#首次分区)。

## 3. 安装系统镜像

在 **存储** 页的 **安装或更新系统** 里，分别选择启动镜像和系统镜像，点 **安装所选镜像**，确认后等待完成，期间不要重启或断电。刷写会覆盖独立分区里原有的系统和文件，Android 数据不受影响。

## 4. 启动 Linux

在 **启动** 页选择 **UEFI**，再选择 **Linux**，点 **保存并重启**。以后普通开机沿用这个选择，也可以在开机选择页临时选 Android。登录信息和首次启动的说明见[快速上手](getting-started.md#首次启动)。

## 怎样确认安装成功

在 **维护** 页点 **检查引导**，显示“引导正常”说明模块和引导安装完好。重启后看到 Linux 桌面，就完成了安装。

## 后续更新

日常更新用系统自带的包管理器。本项目没有对外发布软件源，内核、设备树和其他设备组件由项目构建的包提供，换版本只能重新刷入系统镜像，或手动安装本地包。

* Debian：运行 `sudo apt update && sudo apt upgrade`，只更新 Debian 官方 sid 的包。升级只替换包管理器接管的文件，用户自己的设置和 `/var/lib/` 下的运行时数据保留。

HyperOS 更新后，在引导助手的 **维护** 页点 **重新安装引导**，恢复合体 BOOT。

## 出问题怎么办

启动失败、屏幕停在 Fastboot 或想回 Android，见[故障恢复](recovery.md)。助手不能用时，可以用[电脑安装](install-from-computer.md)更新已有分区。
