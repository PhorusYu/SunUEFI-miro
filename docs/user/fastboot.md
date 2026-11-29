# UEFI Fastboot

UEFI Fastboot 是 SunUEFI 在手机上运行期间于后台提供的 USB Fastboot 服务，用来读日志、截图、读写分区和请求启动。屏幕白屏、没有菜单时也能用。固件把控制权交给 Linux 时，它随之退出。

## 和另外两个 Fastboot 的区别

| 名称 | 设备序列号 | 什么时候出现 | 刷写 |
| --- | --- | --- | --- |
| 原厂 Bootloader Fastboot | 手机真实序列号 | `adb reboot bootloader` | 可以 |
| UEFI Fastboot | `SunUEFI-piano` | SunUEFI 运行期间 | 可以，按精确分区名操作；启动失败的诊断页只能读状态和日志 |
| Linux 的 USB 网络 / SSH | 无 | Linux 启动之后 | 不适用 |

下面所有命令都带 `-s SunUEFI-piano`，确保操作的是 UEFI 服务，而不是原厂 Bootloader。服务在 UEFI 菜单、固件设置和 Shell 里一直保持连接，切换页面不会退出。

`SunUEFI-piano` 和 `getvar product` 返回的 `piano-sunuefi` 是固件里固定的字符串，和磁盘标签 `LABEL=PIANOROOT` 一样沿用项目早期的命名，与设备代号 `miro` 无关，照原样输入即可。

启动失败时，只要 USB 连接仍正常，错误提示页会保留状态、日志和截图命令；这时只接受诊断类命令（`getvar`、`oem help`、`oem status`、`oem ramlog`、`oem screenshot`、`upload`、`reboot`、`continue`），不能刷写或读取分区。
`reboot` 或 `continue` 请求重启，固件先保存设置、完成存储写入并安全关闭外设。
`OKAY` 表示请求已收到。若手机停在错误页，长按电源重启，在早期选择页按音量上键返回 Android。

USB-C 口接 OTG 外设时同时接不了电脑；拔下外接设备、改用数据线连电脑后 UEFI Fastboot 才在线。

## 查看状态

```sh
fastboot -s SunUEFI-piano oem help             # 当前可用命令与参数
fastboot -s SunUEFI-piano getvar product        # piano-sunuefi
fastboot -s SunUEFI-piano getvar version
fastboot -s SunUEFI-piano getvar storage-policy
fastboot -s SunUEFI-piano oem status
```

`oem status` 还会输出存储策略、传输方式、RAM 上传模式、DWC3 的 `DSTS`/`DCFG` 寄存器值，以及最近一次日志快照的阶段、状态码和缓冲区头部。日志无法导出时也可以读取这些信息；查询不会重新探测硬件或改变启动条件。

## 日志和截图

```sh
fastboot -s SunUEFI-piano oem ramlog
fastboot -s SunUEFI-piano get_staged uefi-ramlog.txt      # 最多 256 KiB

fastboot -s SunUEFI-piano oem screenshot
fastboot -s SunUEFI-piano get_staged uefi-screenshot.bmp  # 24 位 BMP
```

截图读取的是帧缓冲，不一定是屏幕此刻显示的内容。

## 读取分区

```sh
fastboot -s SunUEFI-piano fetch 分区名 文件
```

只读。单次请求受 `getvar max-fetch-size` 报告的上限约束（默认 64 KiB，最大 256 KiB），fastboot 工具会自动分块。

## 刷写分区

```sh
fastboot -s SunUEFI-piano flash sunuefi_esp esp.img
fastboot -s SunUEFI-piano flash sunuefi_root root.img
fastboot -s SunUEFI-piano reboot
```

支持原始镜像和 Android sparse 镜像；大镜像由电脑端 fastboot 按下载上限拆分。
SunUEFI Fastboot 只允许刷写 `sunuefi_esp` 和 `sunuefi_root`。对这两个分区，
`erase` 会清零整个分区，`flash` 写入镜像覆盖的范围，sparse 空洞保留原有数据。

刷写前卸载目标分区。目标分区有文件打开时，关闭文件后再试。
每段写入后都会读回比较，完成时同步。写入报错后先重新刷入完整镜像，
再从该分区启动。

## 启动与退出

| 命令 | 作用 |
| --- | --- |
| `oem boot-stable` | 按固件的启动顺序选择系统；默认进入 systemd-boot |
| `oem setup`、`oem shell`、`oem simpleinit` | 切换到 UEFI 设置、Shell 或 SimpleInit 菜单 |
| `reboot` | 保存设置、安全关闭外设后重启，沿用已保存的启动路线 |
| `continue` | 同样重启，不改变启动选择，也不会直接启动 Linux |
| `stage 文件` | 把文件下载到内存，最大 64 MiB |
| `oem sha256`、`oem discard` | 对暂存的数据计算哈希，或丢弃它 |

## 不支持的命令

`flashing`、切换槽位（`set_active`）和未知的 `oem` 命令被拒绝。读日志用 `oem ramlog`，`oem log` 会失败（设备路径没有接日志回调）。`boot 文件` 只接受固件认可的 ARM64 RAM 镜像，不是通用的系统或 EFI 启动入口。

电脑看不到 `SunUEFI-piano` 时，见[故障恢复](recovery.md)。
