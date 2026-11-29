# 快速上手

> [!IMPORTANT]
> 本项目尚未发布首个版本，也没有在 miro 实机上完整走过"下载 → 助手安装 → 首次开机"这条链路。
> 本页写的是设计流程，除明确标注"实机验证"的部分外都还需要验证。


在 Redmi K80 Pro（`miro`）上第一次安装 Linux，按本页走完即可，Android 和里面的数据保持原样。

## 开始前

* 设备是 Redmi K80 Pro（`miro`，SM8750 手机）。在 Android 里运行 `getprop ro.product.device` 应返回 `miro`，引导助手只在这台设备上安装。
* Bootloader 已解锁，已安装 SukiSU（或带 WebUI 的 KernelSU），模块管理器能打开助手的 WebUI。
* 手机上留出足够的空间，并备份重要数据。独立分区会从 Android 的数据分区里划出空间。

## 系统

本项目目前只适配 **Debian sid + GNOME Wayland**（`debian-gnome`），root 分区至少 8 GiB，默认中文环境。

仓库的 CI 里还定义了 KDE、Denial、Nyarch、Arch Denial 和 SteamOS 五个构建目标，但它们没有在 miro 实机上验证过，不随发布提供，也不在本页的安装范围里。

助手的 **创建独立分区** 提供 32、64、128、256、512 GiB 五档，任选一档都能装下系统镜像。

## 安装

按[下载说明](install-from-artifact.md#下载)取同一版本的引导助手模块、启动镜像和系统镜像。把解压出来的模块 ZIP 和两个 `.sparse.img` 文件放到手机上，然后：

1. 在 SukiSU 或 KernelSU 的模块页面安装模块 ZIP，提示出现时按音量＋安装引导，重启。
2. 在模块卡片上点 **打开 WebUI**，进入引导助手。
3. 打开 **存储** 页，点 **创建独立分区**，选好分给新系统的容量，确认后重启一次。手机上已有 `sunuefi_esp` 和 `sunuefi_root` 时跳过这一步。
4. 重新打开助手，在 **存储** 页的 **安装或更新系统** 里选择启动镜像和系统镜像，点 **安装所选镜像**，等它完成。
5. 打开 **启动** 页，选 **UEFI**，再选 **Linux**，点 **保存并重启**。

每一步的细节和提示见[安装指南](install-from-artifact.md)。第 3 步的首次分区还没有在设备上验证过，见[已知问题](known-issues.md#首次分区)。

## 首次启动

首次启动要初始化系统服务和软件包缓存，比以后的启动慢。镜像预设账户是 `piano`，密码 `piano123456`（来自 `config/release.json` 的 `login` 段），桌面默认自动登录。锁屏解锁和 `sudo` 用同一个密码，可以在系统设置里改，或者运行 `passwd`。

系统是 Debian sid + GNOME Wayland，内核 7.3.3。默认 `zh_CN.UTF-8`，界面、日期与 Firefox 语言包是中文，ibus 拼音可用。显示是 1440×3200、120 Hz，触控、亮度调节和熄屏唤醒都可用；电源模式有省电、平衡、性能、持续四档。

相机仍在 bring-up：内核 CAMSS 链路已就绪，但四颗传感器都不在 I2C 上应答，主摄 OVX8000 还没有出图，暂时不能拍照。指纹未适配，不能用指纹解锁。见[已知问题](known-issues.md)。

## 软件包更新

系统使用 Debian 官方 sid 源，直接运行：

```sh
sudo apt update && sudo apt upgrade
```

更新内核前可用 `sudo bootctl --print-esp-path` 确认启动分区已挂载；重启失败时可在 systemd-boot 菜单选旧内核。

本项目没有对外发布软件源，不需要额外添加第三方 APT 或 pacman 仓库。

## 充电记录

`piano-charge-monitor.service` 默认关闭。需要观察充电时，在终端运行：
## 充电记录

`piano-charge-monitor.service` 默认关闭。需要观察充电时，在终端运行：

```sh
sudo systemctl start piano-charge-monitor.service
```

接电时每 2 秒记录，未接电时每 60 秒记录；插拔电源会立即重新采样。
记录包含电源电压、电流、功率估算、快充协议和认证状态、电池电压与容量、
温度、热限流档位及 CPU/GPU 频率。它只读取状态，不修改充电设置，也不
阻止系统睡眠；系统睡眠期间不采样，唤醒后继续。

日志保存在 `/var/log/piano-charge-monitor/`，旧记录自动压缩，总量不超过
20 MiB，满后删除最早记录。导出记录或结束监测：

```sh
sudo tar -C /var/log -czf "$HOME/charging-logs.tar.gz" piano-charge-monitor
sudo systemctl stop piano-charge-monitor.service
```

需要以后开机也记录时，用 `sudo systemctl enable --now piano-charge-monitor.service`；
取消开机记录并停止则用 `sudo systemctl disable --now piano-charge-monitor.service`。

## 回到 Android

在 Linux 里运行 `piano-next-boot android --reboot`，或者点桌面上的“返回 Android”。开机时在选择页用音量键选 Android 只影响这一次。其他情况见[故障恢复](recovery.md)。

安装失败，或者想用电脑刷写，见[电脑安装](install-from-computer.md)。想先试运行再决定，见[临时启动](temporary-boot.md)。
