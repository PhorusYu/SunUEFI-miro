# 已知问题


按使用中遇到的现象排列，每项写明影响和绕过办法。功能范围见[项目状态](../status.md)。

## 首次分区

引导助手提供 **创建独立分区**，但首次分区还没有在设备上验证过。手机上已经有 `sunuefi_esp` 和 `sunuefi_root` 时，直接选择镜像安装即可，不需要重新分区。分区过程中遇到问题，先回到 Android，再按[故障恢复](recovery.md)处理。

**删除并归还 Android 空间** 需要支持早期 init 配置的 SukiSU；其他管理器下按钮会禁用并显示原因。确认删除后，点 **重启完成空间归还**，早期维护会扩大文件系统并继续启动 Android。旧模块已删除分区但容量未增加时，更新模块后使用同一个按钮继续，不要格式化或重复删除。

## UEFI 菜单与 USB

SimpleInit 菜单和 TianoCore 设置页可以显示，用音量键移动、电源键确认，同时按两侧音量键返回。UEFI 阶段的触摸和 USB Host 还没有验证，日常输入仍用手机的音量键和电源键。磁吸键盘、触控笔这类配件是平板时代的方案，miro 没有对应硬件，也不需要准备。UEFI Fastboot 在菜单、固件设置和 Shell 里保持连接。

电脑能识别 UEFI 设备时，可以查询固件：

```sh
fastboot -s SunUEFI-piano getvar product
```

返回 `piano-sunuefi` 说明固件在运行，这个字符串和序列号 `SunUEFI-piano` 沿用项目早期命名，照原样输入。之后可以用 `oem boot-stable` 启动 Linux，或用 `reboot` 回 Android，见 [UEFI Fastboot](fastboot.md)。电脑看不到设备时，见[故障恢复](recovery.md)。

## 电源和睡眠

* 挂起只有 s2idle：往 `/sys/power/state` 写 `deep` 会被固件拒绝，磁盘休眠、混合睡眠和先挂起后休眠都没有启用。
* 挂起目前不省电。实机挂起几分钟测到约 415 mA，和清醒待机的约 400 mA 接近，因为 SoC 没有进入睡眠，`qcom_stats` 里的 `aosd`、`cxsd`、`ddr` 计数在挂起期间不增长。
* 熄屏再亮屏不再黑屏或花屏，代价是熄屏期间显示链路和面板供电保持开启。熄屏功耗还没有测准：分钟级采样分辨不出几十 mA 的差别，需要小时级对照曲线或外接电流表。
* 充电走 `bq27z561` 电量计和普通充电控制，支持输入限流、恒压、温度与电压保护。实际功率随电量和温度变化，不会一直跑满原装充电器的标称功率；游戏耗电超过输入功率时仍会掉电，退出游戏、等待降温可减轻。

## 显示和图形

* 默认 1440×3200、120 Hz，可切换刷新率。FT3683 触控支持 10 点，背光可调。
* 图形加速由 Adreno 830 提供，Firefox WebGL 和 Minecraft 可以直接用。

## 相机

相机还在 bring-up，主摄没有出图，Linux 里不能拍照。其他摄像头也还没有逐个验证。相机的开发进展见[相机 bring-up](../devel/hardware/camera-bringup.md)。

## 指纹

指纹还没有适配，Linux 里不能录入，也不能用指纹解锁。解锁用密码。

## 触控笔、红外和 RGB 灯

Redmi K80 Pro 没有触控笔、红外发射器和 RGB 灯，也没有侧边指纹，项目不为这些硬件提供功能。平板时代的笔充电、笔校准和侧键映射说明不适用于这台手机。

## 外接设备

* USB-C 耳机输出可用，蓝牙音频（A2DP）可用。
* USB-C 接 OTG 存储、键盘等外设还没有在 miro 上验证，不列为可用。

## 临时启动

用 `fastboot boot` 临时启动时，优化构建的 UEFI 镜像可能停在 `Synchronous Exception`，同一份源码改用 NOOPT 构建的镜像能正常进 Linux。刷进 BOOT 分区的那份镜像不受影响。见[临时启动](temporary-boot.md)。

## 桌面与发行版

* Debian GNOME 是逐项验证过的组合；`debian-kde`、`debian-denial`、`nyarch-gnome`、`arch-denial` 和 `steamos` 由 CI 构建，没有像 GNOME 那样在实机上逐项验证。
* SteamOS 是实验版，游戏兼容性因游戏而异。
* 常见 Windows 游戏需要特定参数时，属于游戏和运行库自身的机制，与固件或系统无关。

## 其他

* 新装系统需要自己通过 NetworkManager 保存 Wi-Fi。
* Recovery 里的独立 SunUEFI 镜像已放弃，见[故障恢复](recovery.md#原厂-recovery)。
* Windows / WinPE 是目标，还不能启动。
