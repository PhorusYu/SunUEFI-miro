# 相机 M2：主摄上电与 I2C 探测（2026-11-29）

## 已经打通的部分

内核侧（CAMSS／CSIPHY／CSID／VFE／CCI／CAMCC）与设备树接线都在，
`/dev/media0` 与 22 个视频节点正常注册。传感器侧的上电时序做成了可以在运行时验证的
模块 `miro_cam_probe`（兼容字符串 `miro,cam-probe`，节点挂在板级设备树，源码见提交），
加载时使能、卸载时收回：

```
vana  2800 mV   ← camera_wide_avdd_ldo（regulator-fixed 2.8 V，GPIO 127，高有效）
vio   1800 mV   ← pm8550 ldo10（vreg_l10b_1p8）
vdig  1104 mV   ← pm8550ve ldo1（DTS 节点 vreg_l1i_1p2，厂商实测 1104000 µV）
vaf   1800 mV   ← pm8550 ldo7（vreg_l7b_1p8）
mclk  24000000 Hz ← cambistmclkcc 的 MCLK1，GPIO 90（cam_mclk1_default）
reset             ← tlmm GPIO 6（CAM_RESET1），电平可经 debugfs 切换
```

这些数值来自 Android 侧实测，不是设备树模板值，来源见[相机硬件真相](camera-hardware-truth.md)。
补丁集和上表还差两步：`0480-LOCAL-arm64-dts-qcom-sm8750-main-camera-wiring.patch`
的 `miro-cam-probe` 节点只声明了 vana／vio／vdig／mclk／reset，没有 `vaf-supply`；
`vdig-supply` 指向的还是 `vreg_l1i_1p2`（1.2 V）。

两条踩过的坑值得记下来：

**不能把稳压器设成 `regulator-always-on`。** 这两路电源的父轨是 BOB2 / S7I，面板
模拟电源共用同一组父轨，强制常开会破坏 RPMh 的电源模式管理，表现为横屏花屏。
一律运行时使能、用完释放。

**`cambistmclkcc` 驱动不要装进 `/lib/modules`。** 它的设备树节点存在，模块一装就会
开机自动加载，把时钟控制器提前拉起，改变设备探测顺序——实测会让 ath12k 的固件请求
跑到根文件系统挂载之前，WiFi 起不来。改为放在 `/root` 下手工 `insmod`。

**vdig 只能是 1.104 V。** 按 1.2 V 使能这一路时整机自行复位两次，没有 pstore 记录，
更像 PMIC 侧的保护性复位。改回厂商实测的 `pm_v8i_l1` = 1104000 µV 之后稳定。

## 卡点：传感器在 I2C 上不应答

四路电源、MCLK 24 MHz、复位两种电平都就绪的情况下，CCI1 与 CCI2 共四条总线
（`i2c-N` 编号由探测顺序决定，不写死）上只有 `0x54` 有应答，那是模组 EEPROM（GT24P128F）；
主摄本体按 Android 日志在 `0x20`，始终无应答。

已排除：

| 怀疑 | 验证 | 结果 |
| --- | --- | --- |
| CCI 控制器没起来 | `/sys/class/i2c-adapter` 里四条 Qualcomm-CCI | 正常 |
| 总线功能异常 | `i2cdetect` 能完整跑完、不超时 | 正常 |
| 电源没上 | 模块日志打印四路电压 | 均已上电 |
| 时钟没给 | 日志 `mclk 24000000 Hz` | 已给 |
| 复位没释放 | debugfs 切换 0/1 各扫一遍 | 都不应答 |
| 地址记错了 | Android dmesg `slave_addr:0x20 sensor_id:0x5650` | 地址与型号确认 |
| 时钟频率不对 | 19.2／24／26 MHz 各扫一遍 | 都不应答 |
| 上电顺序不对 | 电源先／MCLK 先，复位高／低，四种组合 | 都不应答 |

剩下的可能原因，按可信度排序：

1. **`camera_wide_avdd_ldo` 实际没有输出。** EEPROM 走 `cam_vio`（1.8 V）一直正常，
   传感器要 `cam_vana`（2.8 V），而这一路是唯一无法从 I2C 侧间接证实的。使能 GPIO 或
   极性可能仍然不对（厂商 `gpio = <&tlmm 0x7f 0x00>`，第三格为 0）。
2. **还有第六路电源或额外 GPIO。** 厂商 `regulator-names` 只有五项，但 sensor_lib 的
   `power_setting` 表可能包含设备树没写的项。
3. **复位时序更严格。** 例如要求 MCLK 稳定若干毫秒后才释放复位，或需要拉低→拉高→拉低
   的脉冲。
4. **传感器需要厂商初始化序列才应答。** 部分 OV 器件在写入特定寄存器前不响应常规 ID 读。

## 下一步

按代价从低到高：

1. 读厂商 `com.qti.sensor.miro_sunny_ovx8000_wide_i.so` 里的 `power_setting` 表
   （已从 vendor 分区抽出，位于 `/tmp/camlib/`），核对电源、GPIO 与延时；
2. 用万用表实测 GPIO 127 与模组 VANA 引脚，确认 `camera_wide_avdd_ldo` 真的输出电压；
3. 按厂商时序重放复位：MCLK 稳定后延时再释放，并试脉冲形式；
4. 以上都确认后再决定是否自写 OVX8000 的 V4L2 subdev 驱动。主线没有任何一颗 miro
   传感器的驱动，这一步绕不过去。

前摄（OV20B40）还没有碰。厂商 DT 里 `cam-sensor1` 给的是 I2C 0x10、CSIPHY 4、
MCLK4 = GPIO 93、RESET4 = GPIO 7，这些都没在 miro 上验证过，而且 Android 日志里
前摄报的地址是 `slave_addr:0x20`，和 DT 的 0x10 对不上；主摄不亮之前不铺开。
