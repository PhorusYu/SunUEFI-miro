# 厂商内核模块里挖到的东西

来源：Android 侧 `/vendor/lib/modules` 的 380 个 `.ko`（OS3.0.302.0.WOMEUXM），
2026-11-29 全量提取。这些模块本身无法在我们自己的内核里加载（ABI 不同、配置不同），
但里面的字符串、参数和 DT 属性名把厂商的实现思路暴露得很清楚。

提取物留在主机侧 `/root/vendor-mods/out/`：`all-modinfo.txt`（5006 行）、
`digest.txt`、`report.txt`、`power-list.txt`。

## 睡眠与低功耗

主线 `qcom_stats` 读 AOSS SMEM 得到 `aosd`、`cxsd`、`ddr` 三个计数。我们实测挂起
182 秒后这三个仍是 0，说明读到的路径和厂商不是同一条。厂商模块里有两条独立的观测
途径，值得照抄：

**① CPUSS LPM 硬件计数器（`qcom_cpuss_sleep_stats`、`qcom_cpuss_sleep_stats_v4`）**

直接读 MMIO 寄存器，不需要 SMEM：

```
APSS_LPM_COUNTER_CPUx_C1_LO_VAL     CPU 单核 WFI 次数
APSS_LPM_COUNTER_CPUx_C2D_LO_VAL    双核电源塌陷
APSS_LPM_COUNTER_CPUx_C3_LO_VAL
APSS_LPM_COUNTER_CPUx_C4_LO_VAL     集群电源塌陷（CX 关闭）
APSS_LPM_RESIDENCY_C2_D2_CNTR_n     各状态的驻留时间
APSS_LPM_RESIDENCY_C4_D4_CNTR_n
APSS_CL_LPM_RESIDENCY_CNTR_CFG      集群级配置寄存器
l3_seq_lpm_cfg / l3_seq_lpm_cntr_cfg
```

它在 debugfs 里导出 `C1_count`、`C2D_count`、`C3_count`、`C4_count`、`D1_count` …
以及 `complete_stats`。**这是验证「CPU 到底有没有进 C4」最直接的手段**：只要能在
我们的内核里读这几个寄存器，就能定量判断 s2idle 是否真的把集群关掉了。

**② LPM 选择原因（`qcom_lpm`）**

带一个 tracepoint `lpm_gov_select`，打印格式是

```
"state:%d qos-us:%lld sleep-us:%llu reason:%#llx"
```

`reason` 这一项就是「为什么没选更深的状态」。如果我们的平台有对应实现，睡眠不深
的原因可以直接读出来，不用猜。

**③ 睡眠状态通知（`smp2p_sleepstate`）**

DT 属性 `qcom,smp2p-sleepstate`，配合 `smp2p-sleepstate-in` 中断，在 PM notifier 里
把睡眠状态告知远端处理器（ADSP、CDSP、modem）。厂商靠这个让协处理器跟着一起降功耗。

**④ ADSP 低功耗岛监控（`adsp_sleepmon`）**

从 SMEM 读 DSPPM 与 LPI 统计，DT 属性 `qcom,wait_time_lpi`、
`qcom,enable_adsp_panic_lpi`，还能在 LPM 违规时让 ADSP panic。它对「音频会话是否
阻止 ADSP 进 LPI」有明确判断（`num_sessions`、`num_lpi_sessions`、`timer_pending`）。

## 热管理：冷却设备是用户态驱动的

这一条解释了我们之前的疑问——为什么所有 cooling device 的 `cur_state` 都是 0、
CPU 温区只有 120 °C hot / 125 °C critical：

```
qti_userspace_cdev    用户态通过 sysfs 设置冷却等级
qti_qmi_cdev          QMI 通道控制冷却设备
qti_cpufreq_cdev      在 cpufreq 上做冷却
qti_devfreq_cdev      在 devfreq 上做冷却
thermal_config / mi_thermal_interface   小米自己的温控层
```

也就是说，厂商的温控**大部分不靠内核的 thermal 框架自动动作**，而是由用户态守护进程
（读温度 → 通过 QMI/sysfs 下发限频）完成。主线的 thermal 框架拿不到这套策略，
所以看到的就是「温区很多但冷却设备不动」。

## GPU

`msm_kgsl` 里的电源相关属性：

```
qcom,sw-power-collapse      软件控制的电源塌陷
qcom,power-collapse-delay
qcom,gpu-pwrlevels          频率等级表
```

GPU 的电源塌陷是驱动自己按延迟判断的，不是交给 genpd 自动做。

## 带宽与 DCVS

```
qcom,bwmon / bwmon2 / bwmon3 / bwmon4 / bwmon5   多套带宽监控
qcom,c1dcvs-v2                                    C1 DCVS
DCVS_DDR / DCVS_DDRQOS                            DDR 侧的 DCVS 目标
qcom-memlat                                     内存延迟监控，会更新 DCVS 参数
```

厂商是按**实测内存延迟**动态调整 DDR 频率的，主线没有这一层。

## 怎么用这些信息

按我们的三个未解决问题对应：

| 问题 | 用得上哪一条 |
| --- | --- |
| s2idle 不省电（aosd/cxsd/ddr 全 0） | CPUSS LPM 计数器 + `lpm_gov_select` 的 reason |
| 温区多但不生效 | cooling device 由用户态/QMI 驱动，主线缺这一层 |
| 内存压力下 GPU 卡顿 | `qcom,sw-power-collapse` + `power-collapse-delay` 的时序 |

第一步应当是**只读、不改行为**的：把 CPUSS LPM 计数器读出来，确认 s2idle 期间
C4 是否增长。如果不增长，问题在 CPU idle 层；如果增长了而功耗仍高，问题在
CX/DDR 相关的投票。

## 那两个 0 是怎么来的：RPMh stats 的 ABI 版本

之前测到挂起 182 秒后 `aosd`、`cxsd`、`ddr` 三个计数仍是 0，一度以为 SoC 完全没进
低功耗。对着厂商设备树看，问题出在 ABI 版本上：

```dts
/* 厂商 */
ram@c3f0000 {
    compatible = "qcom,rpmh-stats-v4";
    reg = <0xc3f0000 0x400>;
    qcom,qmp = <&aoss_qmp>;
    ss-name = "modem", "adsp", "adsp_island", "cdsp", "apss";
};

/* 我们（sm8750.dtsi 的 sram@c3f0000） */
compatible = "qcom,rpmh-stats";
reg = <0x0 0xc3f0000 0x0 0x400>;
qcom,qmp = <&aoss_qmp>;
```

主线的 `qcom_stats` 驱动只匹配 `qcom,rpmh-stats` 与 `sdm845-rpmh-stats`，没有 v4。
节点能 probe，但读的是旧版布局，SM8750 固件按 v4 填数据，于是读出来全是 0。
换句话说：**计数为 0 不能证明没睡，只说明读的位置不对**。

要真正判断有没有进低功耗，得换一个不依赖 RPMh ABI 的来源。

## CPUSS LPM 计数器：可以直接读

厂商设备树里还有一块独立的统计寄存器：

```dts
cpuss-sleep-stats@17850000 {
    compatible = "qcom,cpuss-sleep-stats-v4";
    reg = <0x17850000 0x4000>;
    reg-names = "base";
};
```

原厂 Android 上这块是活的（`/sys/kernel/debug/qcom_cpuss_sleep_stats/`）：

```
CL0_CL5_Count       30772        小核集群进 CL5 的次数
CL0_CL5_Residency   32670993871  ≈ 32.7 秒
CL1_CL5_Count       28815
CL1_CL5_Residency   129730870013 ≈ 129.7 秒
SS3_Count           24064
SS3_Residency       30665857908  ≈ 30.7 秒
```

CL5 就是集群电源塌陷。硬件完全支持，Android 上在正常进出。

我们的内核没有驱动这块，但 `CONFIG_STRICT_DEVMEM` 没开，`/dev/mem` 能直接读物理
地址。所以 `tools/debug/cpuss-lpm.py` 的做法是：挂起前后各 dump 一次 0x17850000
起始的 16 KiB，比较哪些 32 位字在动。

判读方式：

| 现象 | 结论 |
| --- | --- |
| CL5 计数增长、功耗仍高 | CPU 侧已塌陷，问题在 CX/DDR 投票 |
| CL5 计数不动 | 卡在 CPU idle 层（PSCI OSI 状态或 QoS 约束） |
| 整块读出来全 0 | 地址不对或该块被固件关闭，需要换用 RPMh v4 路径 |

这是只读操作，不改任何行为。

## 实测：两个计数源都走不通，但结论已经够了

按前面的计划实际读了一遍，结果如下。

**CPUSS LPM 块（0x17850000）在 Linux 下不可访问。** 用外部模块 ioremap 后读第一个
字就触发外部中止，系统随即重启：

```
Call trace:
 cpuss_lpm_show+0x68/0x118 [cpuss_lpm_dump]
 seq_read_iter+0x100/0x45c
```

同一地址在原厂 Android 上是可读的（就是前面那三万多次的 CL5 计数），所以块本身存在，
只是在我们这套环境里被门控或被别的执行环境持有。另外这次异常还把模块引用计数弄成了
-1，导致后续 `insmod`/`rmmod` 全部卡在 D 状态，只能重启清理。

**RPMh 统计区（0xc3f0000）可读，但里面不是计数器。** 原始 dump 显示它是一组指向
AOP 共享内存的描述符：

```
0x00: 0x000f0040      0x0c: 0x81c60000   ← aop-cmd-db 的物理地址
0x08: 0x000f00a8      0x10: 0x00001660
```

照这个线索去读 0x81c60000 的 8 KiB，挂起 61 秒前后**一个字都没变**，说明那不是统计区。
厂商的 `qcom_stats.ko` 支持 `rpmh-stats`、`-v2`、`-v3`、`-v4` 四代，但它的配置表不在
静态段里——是按设备树的 `ss-name` 在运行时生成的，没法直接反推出偏移。

## 那么现在确定的是什么

已经不需要计数器也能下结论：

| 事实 | 依据 |
| --- | --- |
| s2idle 能进、能保持 | 墙钟 61 秒，单调时钟只走 1.5 秒 |
| 挂起期间没有省电 | 415 mA，与清醒待机无差别 |
| 硬件支持集群塌陷 | 原厂 Android 的 CL5 计数三万次、驻留 129 秒 |
| 我们的计数读数为 0 是读取问题 | 主线 `qcom_stats` 只匹配 `qcom,rpmh-stats` 与 `sdm845-rpmh-stats`，SM8750 用 v4 |

所以下一步不是继续找计数器，而是在两个方向里选一个：

1. **给 `qcom_stats` 补上 v4**：按厂商 `ss-name` 的语义实现 v4 布局，让 `aosd`、`cxsd`、
   `ddr` 读到真实数值。这是驱动工作，但能把「有没有睡」变成可测量的事实。
2. **绕过计数器直接量功率**：把挂起时的电流压到 Android 水平（134 mA）才是目标，
   计数器只是诊断手段。可以先从 CPU idle 的 QoS 约束和 PSCI 状态入手。

两条路都指向同一个前提：目前的 s2idle 只是冻结任务，SoC 电源域没有变化。
