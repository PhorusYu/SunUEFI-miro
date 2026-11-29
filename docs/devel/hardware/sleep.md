# 桌面电源管理与睡眠

桌面和 logind 负责按键、锁屏与空闲计时。使用电池时可挂起到内存；
外接电源时保留熄屏，系统继续运行充电保护。

休眠与睡眠分别处理。休眠需要可恢复的磁盘交换空间、内核恢复入口
及固件启动路径；当前的 zram 在断电后不会保存内容，不能作为休眠存储。
仅有内核 `CONFIG_HIBERNATION=y` 不代表系统已经可以休眠。

## 睡眠与唤醒

这颗芯片的固件只接受 s2idle（挂起时只冻结任务，SoC 电源域不变）：`/sys/power/mem_sleep` 里列着 `deep`，但往
`/sys/power/state` 写 `deep` 会被固件回以 `EINVAL`，实际可用的只有 `freeze`。
设备树与 `50-miro-sleep.conf` 因此只声明 s2idle，并屏蔽磁盘休眠、混合睡眠及
先挂起后休眠；桌面 overlay 里那份写着 `MemorySleepMode=deep` 的旧配置仍需
清理，否则会盖掉这条设置，见[电源键与睡眠](power-button.md)。

RTC 闹钟可以准时唤醒：实机做过 60 秒与 182 秒两次，墙钟时间与闹钟一致，
`/sys/kernel/debug/sleep_time` 记到对应时段，唤醒后面板、VPU 编解码器和
网络都能恢复。

能耗还没有改善。挂起 182 秒耗 21 mAh，平均 415 mA，与清醒待机（约 400 mA）
没有区别；`s2idle` 实际只冻结任务并把 CPU 送进 WFI。同一台机器跑原厂
Android 时，屏幕熄灭 7 小时 23 分里 4 小时 51 分处于挂起，平均 134 mA；
差别来自厂商内核向 AOSS／RPMh 提交的睡眠投票，主线没有对应驱动，
`QCOM_RPMH` 与 `QCOM_AOSS_QMP` 在厂商配置里甚至是关闭的，他们用的是另一套
下游实现。

判断有没有省电要看电流，不要用 `qcom_stats` 的计数器。挂起前后 `aosd`、
`cxsd`、`ddr` 三个计数读到 0 时，看起来像 SoC 一次也没进 AOS 睡眠、CX 塌陷或
DDR 自刷新，但这是读取路径的问题：主线 `qcom_stats` 只匹配
`compatible = "qcom,rpmh-stats"` 与 `sdm845-rpmh-stats`，而 SM8750 固件按
厂商的 `qcom,rpmh-stats-v4` 布局填数据，节点能 probe、读出来全是 0。
详细分析见[厂商模块笔记](vendor-module-notes.md)。

因此确认省电与否要看两条：

* 挂起期间的平均电流（与清醒待机、原厂 Android 对照）；
* 墙钟与单调时钟的差值，确认这期间系统确实停在 s2idle，而不是被某个
  `pm_stay_awake()` 按住。

要让挂起真正能够进入，需要两处驱动修正，见内核补丁 `0477` 与 `0478`：
DPU 曾经用一次卡住的色彩 DMA 否决整个系统挂起（`-EBUSY`），
充电设备曾经因为 `power_supply_changed()` 里的 `pm_stay_awake()` 把系统按住。
默认空闲时间、锁屏和按键策略见[电源键与睡眠](power-button.md)。

板级设备树里 `sram@c3f0000` 的 `qcom,rpmh-stats` 节点来自原生 SM8750 DTS，
与固件的 v4 布局不一致，只能当占位；在补上 v4 支持之前，这个节点提供的
计数不能当作“有没有睡”的证据。

## 插电熄屏

HyperOS 的充电驱动在线时持有 `charger_wakelock`，断线或暂停 USB 输入时释放。
屏幕关闭并不等于整机挂起。

Linux 的充电驱动在接线或无法确认已经拔线时拒绝挂起，以便继续监测两路
USB 接口温度并在异常时停止充电。GNOME 默认插电只做空闲熄屏，不再自动请求挂起。
桌面未接管时，logind 在外接电源上锁屏，仍保留电池供电时的动作。

## RTC 与原厂时间

PMK8550 的 RTC 是持续运行的秒计数器，Android 用独立的持久化偏移得到 UTC。
同机原厂 `time_daemon`、`libtime_genoff.so` 和文件读回确认：
`persist/time/ats_2` 是八字节小端毫秒偏移，除以 1000 后与 PMIC 秒计数相加，
得到 Android 的 UTC。毫秒小数在秒精度的 RTC 接口中舍去，不调整原始计数。

`uefi/components/rtc/` 仅以只读模式打开该文件，检查精确长度和数值范围，
将秒偏移写入独立分配的 `EfiReservedMemoryType` 页。Linux 设备树副本为该页
创建 `nvmem-rmem` 提供者、`fixed-layout` 及四字节 `offset` 单元，通过已有的
`nvmem-cells`／`nvmem-cell-names` 连接到唯一匹配的 PMIC RTC，不要求 RTC
节点已有 `phandle`。普通 EFI 与 BOOTv2 使用同一函数；输入设备树和 Android
文件保持不变。

该页有 `no-map` 和 `read-only`，退出 UEFI 后仍保留，内核内存检查按保留页
验证，不放宽对 DMA 或其他内存的检查。`rtc-pm8xxx` 使用现有 NVMEM 后端读取
偏移，标准 `rtc0` 提供日历、相对闹钟和挂起计时，不需要 rootfs 专用校时服务。
固件文件缺失、无效或无法分配页时不把偏移交给内核；保护的计数器缺少有效偏移时跳过
HCTOSYS，保留相对闹钟，不把 1970 年计数当作系统日期。

miro 内核启用 `RTC_HCTOSYS`（设备 `rtc0`），仍关闭 `RTC_SYSTOHC`；
NVMEM 提供者没有写回回调。Linux 不改 PMIC 原始日期，也不把时间写回
Android 的 `ats_2`。如果 Android 尚未保存偏移，联网校时仍可设置 Linux 系统时间。

Linux 7.3.3 实机已在启动时从 `rtc0` 设置正确日期，`hctosys=1`；
日历时间与系统时间相差不超过一秒。带偏移的 `+22` 秒闹钟完成唤醒，
启动 ID 不变，挂起成功计数加一、失败为零，恢复后两种时间继续一致。

PMIC RTC 的秒计数本身**写不进去**：`hwclock -w` 报
`ioctl(RTC_SET_TIME): 无效的参数`。读到的秒计数比系统时间慢约 11 小时，
凡是按 RTC 设的闹钟都会算错。测试挂起时应当用 `rtc0` 自己的 `since_epoch`
加偏移来设 `wakealarm`，不要用系统时间换算。
