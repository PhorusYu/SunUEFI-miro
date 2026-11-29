# 厂商内核模块里挖到的东西

来源：Android 侧 `/vendor/lib/modules` 的 380 个 `.ko`（OS3.0.302.0.WOMEUXM），
2026-11-29 全量提取。这些模块本身无法在我们自己的内核里加载（ABI 不同、配置不同），
但里面的字符串、参数和 DT 属性名把厂商的实现思路暴露得很清楚。

提取物留在主机侧 `/root/vendor-mods/out/`：`all-modinfo.txt`（5006 行）、
`digest.txt`、`report.txt`。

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
