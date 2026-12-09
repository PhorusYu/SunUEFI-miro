# 临时启动

> [!IMPORTANT]
> [v0.1.0](https://github.com/PhorusYu/SunUEFI-miro/releases/tag/v0.1.0) 是实验性预发布版，目前还没有在 miro 实机上完整走过"下载 → 助手安装 → 首次开机"这条链路。
> 本页写的是设计流程，除明确标注"实机验证"的部分外都还需要验证。


用 `fastboot boot` 把 UEFI 载入内存试运行，不刷写 BOOT。下次开机仍走原有的启动方式。日常安装请用[引导助手](install-from-artifact.md)。

临时加载不会安装 Linux。要启动已经装好的 Linux，手机里需要有 `sunuefi_esp` 和 `sunuefi_root`。临时的是 UEFI 本身：固件设置和进入 Linux 后保存的文件仍可写入磁盘。

## 准备

* Redmi K80 Pro（`miro`），Bootloader 已解锁，重要数据已备份。
* 电脑装有 `adb` 和 `fastboot`，并有一根 USB-C 数据线。
* 从 [v0.1.0](https://github.com/PhorusYu/SunUEFI-miro/releases/tag/v0.1.0) 下载 `SunUEFI-UEFI-Fastboot.img`。自行构建固件见[构建手册](../devel/building.md)。

这个镜像只含 UEFI，不含 Android 内核。助手安装的合体 BOOT 则把同一个 UEFI 和设备当前的 Android 内核打包在一起。

## 1. 进入原厂 Fastboot

在 Android 里打开 USB 调试，连接电脑：

```sh
adb reboot bootloader
fastboot devices
fastboot getvar unlocked      # 应显示 unlocked: yes
```

## 2. 临时加载

```sh
fastboot boot SunUEFI-UEFI-Fastboot.img
```

返回 `OKAY` 只说明原厂 Bootloader 收下了镜像。接着确认 UEFI 在运行：

```sh
fastboot -s SunUEFI-piano getvar product     # 应返回 piano-sunuefi
```

查询没有返回时，UEFI 仍可能在运行，只是 USB 还没连上，可以多试几次。

## 3. 启动 Linux 或回到 Android

手机里已经装有 Linux 时，请求从 ESP 启动：

```sh
fastboot -s SunUEFI-piano oem boot-stable
```

UEFI 按启动顺序选择引导程序。默认由启动分区（ESP）里的 systemd-boot 加载内核和 initramfs，再进入已安装的 Linux。不想继续时，重启：

```sh
fastboot -s SunUEFI-piano reboot
```

## 遇到问题

* 停在 `Synchronous Exception`：优化构建的镜像可能这样失败，见[已知问题](known-issues.md#临时启动)。
* 屏幕白屏、没有响应：先运行 `getvar product`，再看[已知问题](known-issues.md#uefi-菜单与-usb)。
* 卡住，或电脑看不到设备：见[故障恢复](recovery.md)。
* 需要日志和截图：见 [UEFI Fastboot](fastboot.md)。
