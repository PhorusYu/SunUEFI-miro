# 电源键与睡眠

## 分工

内核上报电源键 `KEY_POWER` 并负责面板恢复和系统唤醒。发行版的 udev 给按键
标记 `power-switch`，logind 读取这些事件。GNOME 会话开启时，电源键动作由
GNOME 设置中的「电源」选项决定；没有桌面接管时使用 logind 的配置。
miro 是手机，没有合盖传感器，`SW_LID` 不会出现，合盖相关策略在本机没有触发条件。

`systemd-hostnamed` 报的机型来自板级设备树的 `chassis-type`。当前 miro 构建用的
板级文件仍写着 `chassis-type = "tablet"`（继承上游平板板级文件），所以桌面把
这台手机当作平板处理，按机型区分的界面行为会跟手机实际不符。
改成 `handset` 需要动设备树，不是桌面包能解决的事，本文不把它写成已实现能力。

## 默认设置

[标准 dconf 配置](../../../linux/desktops/gnome/overlay/etc/dconf/db/local.d/00-power)
设置 2 分钟空闲熄屏、使用电池时 5 分钟自动挂起；外接电源时不自动挂起。
用户可在系统设置里修改这些偏好。

GSD 电源管理器启动时先读取 GNOME 已有的锁屏状态，再配置空闲计时和显示电源。
会话已锁屏时保持灭屏；查询失败时保留原显示电源状态，避免重启服务把黑画面
背后的背光重新点亮。正常输入仍沿用 GNOME 的唤醒与再次灭屏流程，
不增加背光轮询服务。

`piano-device-config` 只允许挂起，屏蔽磁盘休眠、混合睡眠及先挂起后休眠
（`linux/bsp/common/usr/lib/systemd/sleep.conf.d/50-miro-sleep.conf`，
`SuspendState=freeze`）；可用的睡眠状态只有 s2idle，见
[桌面电源管理与睡眠](sleep.md)。桌面 overlay 里另有一份
`linux/desktops/gnome/overlay/etc/systemd/sleep.conf.d/piano.conf` 写着
`MemorySleepMode=deep`，它会盖掉
前面那份，与“s2idle 是唯一可用状态”的事实冲突，属于待清理的旧配置。

## 内核适配

- 显示 PLL 保存恢复、双 DSI 关闭顺序和 PHY 运行时时钟由 `patches/linux/7.3/0224-EXTERNAL-drm-msm-dsi-bonded-piano.patch` 处理；熄屏/亮屏的 DCS 顺序另见显示唤醒说明。DPU 停止顺序由 `patches/linux/7.3/0229-EXTERNAL-drm-msm-dpu-video-stop-order.patch` 处理。
- [PCIe 唤醒补丁](../../../patches/linux/7.3/0352-LOCAL-pcie-qcom-keep-retained-links-awake.patch)在唤醒链路上保留 PCIe 电源域，避免恢复后 Wi-Fi 的 PCI 配置不可读。
- [SMP2P 睡眠通知](../../../patches/linux/7.3/0311-LOCAL-qcom-smp2p-sleepstate.patch)向原厂固件通知 AP 睡眠状态；它不能单独解决全部 ADSP 恢复问题。
- Q6APM 修正 ADSP 重启时的全局对象生命周期（`patches/linux/7.3/0020`–`0022`）。
- FastRPC 在挂起时唤醒轮询等待者、排空在途调用（`0136`、`0137`）。

RTC 闹钟唤醒已在本机实测：带 22 秒偏移的 `wakealarm` 到点唤醒，启动 ID 不变，
唤醒后面板、网络和编解码器都恢复。短按电源唤醒与触摸唤醒还没有在本机逐项记录；
核对唤醒链路时先拔下充电线，用同一启动 ID、恢复错误和触控／网络状态判断结果。

## 从旧镜像升级

安装或更新 `piano-device-config` 会清理旧镜像生成且未修改的助手和配置，
并更新未修改的 GNOME 电源默认值，保留用户编辑过或由其他包管理的文件。
升级后重启，让系统重新读取 udev、logind 和 GNOME 配置。
新装镜像不再包含旧助手。

旧 Debian 镜像可能还屏蔽了普通挂起。用 `systemctl is-enabled sleep.target suspend.target` 查询；如果显示 `masked`，并确认是镜像的默认设置，不是自己禁用的，解除这两项：

```sh
sudo systemctl unmask sleep.target
sudo systemctl unmask suspend.target
```

软件包更新不会解除这两项屏蔽，因为它无法区分旧镜像的默认设置和管理员主动禁用。
