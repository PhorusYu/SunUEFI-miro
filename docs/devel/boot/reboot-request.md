# 独立 UEFI 请求与开机选择

开机路线保存在合体 BOOT 自有的两份请求页里，不改原厂内核、不切 GPT 槽位、
不写 misc。没有保存 Linux 等路线时，普通开机进入原厂 Android；保存过 Linux
路线后，普通开机沿用该选择。`reboot recovery` 保留原厂 Mi Recovery 的含义，
UEFI 用自己的一套请求，两者不混用。

## 早期选择页

selector 立在原厂 GKI 之前，绘制 1440×3200 的早期画面（背景与产品启动图同一套
资源），底部两行提示 `VOLUME UP ANDROID` 和 `VOLUME DOWN UEFI`。

* 按住音量上：目标改为“无请求”，本次启动进原厂 Android。
* 按住音量下：目标改为 Linux。
* 不按音量键时短按电源结束等待，沿用已经算出的目标（保存的路线或原厂默认）。

选择只对本次启动有效：既不写 NEXT 请求页，也不写任何分区。
按键来源是 PMIC PON 状态和音量上 GPIO（`Pon & 0x80` 电源、`Pon & 0x40`
音量下、GPIO 读到 0 表示音量上），实现在
`uefi/handoff/bootselect/EarlySplash.c`、`EarlyKeys.c`。

## 判定顺序

`uefi/handoff/bootselect/BootSelect.c` 按固定顺序判定，越靠前越优先：

1. `bootmonitor.bootmode=poweroff_cg`（关机充电）：直接进原厂内核，保留充电动画
   和原厂上电行为，早于选择页、按键和 NEXT 读取。
2. `bootmonitor.bootmode=recovery`（原厂 Recovery）：默认交还原厂 GKI，
   保留 ABL（原厂二级引导程序）的 DTB 和 initrd，忽略保存的 UEFI／Linux 路线，也不清除它；
   只有在早期窗口里主动按键选择才会改成 UEFI。
3. 无上述标记时，先读两份 NEXT 请求页；有有效记录就以其目标为准。
4. 没有有效请求时接受 `/chosen/bootargs` 里准确的 `sunuefi.boot=uefi`，
   这是诊断入口，不是日常机制。
5. 最后仍可被早期选择页覆盖，同样只影响本次启动。

判定前要过布局检查：合体镜像的 magic `SUNUEFI-SPLITv1`、版本 1、128 字节元数据、
selector 与 BootShim／FD／APP 范围都落在容器内，且不与运行时 DTB、initrd、
`0xA7100000` 的 3 MiB FD 区和 `0xA7FFF000` 页重叠。任一项不满足就按普通开机，
不猜别的入口。

## 请求页格式

两份 4 KiB 页位于原厂 GKI 的 `image_size` 之后、selector 之前。每条记录 64 字节：

| 偏移 | 内容 |
| --- | --- |
| 0 | magic `SUNUEFI-NEXTv1`，16 字节 |
| 16 | 版本，固定 1 |
| 20 | 记录长度，固定 64 |
| 24 | 序号，u64 |
| 32 | 目标，u32：`android`=0、`menu`=1、`linux`=2、`setup`=3 |
| 36 | CRC32，计算时跳过本字段 |
| 40 | 16 字节 APP 标识 |
| 56 | 保留，必须为零 |

最高有效序号决定目标；序号相同而目标不同、APP 标识与当前载荷不符、
两份都无效时按普通开机。默认两份都是“无请求”。
实现在 `BootRequest.c`，与 `android/native/piano-boot-request.c` 共用同一 CRC。

## 工具

`piano-boot-request` 提供 `status`、`set`、`consume`，只读写合体 BOOT 自有的
请求页，不重包原厂内核、不发出重启，写完恢复块设备原来的只读状态。
Linux 安装路径为 `/usr/local/sbin/piano-boot-request`。开发者命令：

```sh
piano-boot-request status --device 分区
piano-boot-request set --device 分区 --target linux
```

写入时可以加 `--expect-generation HEX32`，在定位后和打开可写 FD 后各核对一次，
不匹配就不写；产品 helper 总是带这个检查。`status` 输出 `app_generation`，
不改请求页。原生 C 命令位于 `android/native/piano-boot-request.c`，
用 `./build.sh boot-request --sysroot ARM64根系统目录` 生成静态 AArch64 ELF，
Android 与 Linux 使用同样的参数。

面向普通 Linux 用户的入口是 [`piano-next-boot`](linux-next-boot.md)：只读解析
高通 GPT 的 A/B 属性确定活动 BOOT，再读取该分区的 APP generation。
默认只保存路线，显式 `--reboot` 才正常重启；不依赖 ESP 配置文件，
也不预填 `boot_a`。

完整发布 root builder 会从这些源码编译静态原生命令并记录编译器、源码与
二进制身份；Python 版本保留为主机参考工具。两者操作同一请求格式。

## 当前边界

一次性请求的自动消费尚未实现：保存的路线持续生效，直到改选其他路线。
模块的 WebUI 目前是只读预览，尚未绑定可执行的启动请求；自动记录所选系统、
Android 模块按钮与请求的完整联动也未完成。诊断 cmdline 的
`sunuefi.boot=uefi` 与 NEXT 持久选择是两个接口，不能据名字把前者当日常入口。

## 重启理由通道

本机 `qcom-reboot-reason.ko` 经 nvmem 写 PMK8550 的 `sdam@7100/restart@48`，
字段是从 bit 1 起的 7 位，不是任意 32 位 MMIO scratchpad。驱动接受的字符串对应：

| 驱动接受的字符串 | 逻辑值 |
| --- | --- |
| recovery | 0x01 |
| bootloader | 0x02 |
| rtc | 0x03 |
| dm-verity device corrupted / enforcing | 0x04 / 0x05 |
| keys clear | 0x06 |
| ffus / ffuf | 0x40 / 0x41 |
| panic | 0x21 |
| 未匹配字符串 | 0x20 |

表中没有 `uefi`：ABL 读该原因后未识别的值按 Normal Boot 处理，因此只在内核里
加一个字符串映射，不能单独证明 `reboot uefi` 可用。DTB 里还描述 IMEM
`restart_reason`（base `0x14680000`、offset `0x65c`、4 字节），它的跨重启保留、
固件用途、清除方式和当前 EL1 访问权限都没有验证，也没有向该位置或任何 PMIC
地址试写魔数。

产品目标仍是 `reboot uefi`。如果没有经验证的原生通道，可以由模块提供命令包装：
先提交受控的 UEFI 请求，再执行受支持的正常重启。命令包装与新增内核重启模式
是两件不同的事，文档与界面都不能混称；system/recovery 的原厂语义都要保留。

## 仍然有效的两条约束

启动入口只能用合体 BOOT 自己的选择器，原厂 `fastboot continue` 只是调试手段，
不能当产品入口。

FDT 属性只按 4 字节对齐。原厂运行时 DTB 的 `/chosen/linux,initrd-end`
（8 字节，文件偏移 `0x634`）和 `/reserved-memory/splash_region/reg`（`0x366c`）
都属于这一类；用 64 位指针直接读会在 ABL 关闭 MMU 后触发对齐异常
（离线捕获 `ESR=0x96000021`、`FAR=0xB5B76634`、`ELR=0xA8001428`）。
Makefile 与产品打包器因此都带 `-mstrict-align`，`Be64` 逐字节读取，
QEMU 检查打开 `SCTLR_EL1.A` 并用只按 4 字节对齐的 64 位 initrd 属性覆盖
普通启动与显式 UEFI 请求两条分支。改这些读取函数时必须保留这个前提。

判断启动是否失败用黑匣子 boot index 区分新故障与历史记录；运行时状态用
`PIANO_PRODUCT_*` 系列日志和 `fastboot oem ramlog` 取回，pstore 里保留的
旧内核日志不能当作新一次启动已经进内核的记录。
