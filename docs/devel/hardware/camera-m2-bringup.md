# 前摄 bring-up：M2 进展与卡点（2026-11-29）

## 已经打通的部分

内核侧（CAMSS / CSIPHY / CSID / VFE / CCI / CAMCC）与设备树接线都在，
`/dev/media0` 与 22 个视频节点正常注册。这一轮把**传感器侧的上电时序**做成了
可运行时验证的工具 `miro_cam_probe`（`tools/debug` 之外的实验模块，源码见提交）。

它按需使能并可在卸载时收回：

```
vana  1104 mV      ← pm8010m l1（厂商 DT: cam_vana）
vio   2800 mV      ← pm8010m l3（厂商 DT: cam_vio）
vdig  1056 mV      ← 借用 pm8010m l2，待确认（厂商 DT 说 PMH0101 LDOK7 1.2 V）
mclk  24000000 Hz  ← cambistmclkcc 的 MCLK4（CAM_BIST_MCLK_CC_MCLK4_CLK）
reset             ← tlmm GPIO 7（厂商 DT: CAM_RESET4），电平可经 debugfs 切换
```

关键教训：**不能把稳压器设成 `regulator-always-on`**。这两路电源的父轨是
BOB2 / S7I，面板模拟电源共用同一组父轨，强制常开会破坏 RPMh 的电源模式管理，
表现为横屏花屏。一律运行时使能、用完释放。

同样地，`cambistmclkcc` 驱动**不要装进 `/lib/modules`**：它的设备树节点存在，
模块一装就会被开机自动加载，把时钟控制器提前拉起，改变设备探测顺序——
实测会让 ath12k 的固件请求跑到根文件系统挂载之前，WiFi 起不来。改为放在
`/root` 下手工 `insmod`。

## 卡点：传感器在 I2C 上完全不应答

在 vana + vio + vdig + MCLK 24 MHz 全部就绪、复位脚两种电平都试过的情况下，
CCI1 的两条总线（i2c-3/4）与 CCI2 的两条（i2c-5/6）**全地址段无应答**。

已排除：

| 怀疑 | 验证 | 结果 |
| --- | --- | --- |
| CCI 控制器没起来 | `/sys/class/i2c-adapter` 里四条 Qualcomm-CCI | 正常 |
| 总线功能异常 | `i2cdetect` 能完整跑完、不超时 | 正常 |
| 电源没上 | 模块日志打印三路电压 | 均已上电 |
| 时钟没给 | 日志 `mclk 24000000 Hz` | 已给 |
| 复位没释放 | debugfs 切换 0/1 各扫一遍 | 都不应答 |

剩下最可能的三条：

1. **这些不是前摄真正的电源轨。** 厂商 DT 里 `cam-sensor1` 的 `cam_vana/vio`
   phandle 解析出的确实是我们用的两路，但 vdig 仍是猜的，而且实际板上可能有
   额外的负载开关或相机专用 LDO 没被打开。
2. **CCI 总线归属不对。** `cam-sensor1` 节点里没有 `cci-device` / `cci-master`
   字段，按高通惯例缺省为 0（即 CCI0），而 CCI0 因 GPIO114 与触摸 AVDD 复用
   被禁用。若前摄真的挂在 CCI0，就需要解决这个引脚复用（硬件上不可能同时用）。
3. **复位/MCLK 编号不是 4。** 标签是 `CAM_RESET4` / `CAMIF_MCLK4`，但厂商的编号
   未必与 SoC 的 MCLK4 一一对应。

## 下一步建议

按代价从低到高：

1. 用厂商 DT 里 `cam-sensor1` 的完整 gpio 表逐一试**其余候选复位脚**；
2. 在 CCI0 上验证：临时禁用触摸、启用 CCI0，扫总线（能确认归属，但会让触摸失效，
   需要重启恢复）；
3. 核对 `pmr_nalojr_l7` 究竟是哪颗 PMIC 的哪一路，把真正的 1.2 V 接上。
