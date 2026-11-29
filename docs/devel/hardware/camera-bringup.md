# 相机开工记录（SM8750 / miro）

2026-11-29。这份记录先把现状和缺口讲清楚，再按里程碑推进。

## 现状：内核侧基本齐了，缺的是接线与传感器驱动

补丁库里相机相关的已有 36 个，覆盖了整条链路：

```
CAMSS SM8750 兼容   CSID 980        VFE 980
CSIPHY v2.3.0       6 个 CSIPHY     3 个 CSID + 2 个 CSID Lite
TPG v2.3.0          3 个 VFE + 2 个 VFE Lite
CAMCC（kaanapali）  CCI（三组，各两个 i2c 主机）
```

内核配置也已经在：

```
CONFIG_VIDEO_QCOM_CAMSS=m
CONFIG_CLK_KAANAPALI_CAMCC=m     ← Kaanapali 就是 SM8750 的代号
CONFIG_V4L2_CCI=m                CONFIG_MEDIA_CONTROLLER=y
```

但设备树上**全部是 disabled**，板级文件一行相机配置都没有：

```
cci@ac7b000  status = "disabled"
isp@ac04000  status = "disabled"   （CAMSS 本体）
```

所以运行时的样子是：只有 iris 编解码器给的 `/dev/video0`、`/dev/video1`，
**没有 `/dev/media*`**，`qcom_camss` 模块也没装到设备上。

## 硬件接线（取自厂商设备树 cam-sensorN 节点）

| 节点 | CCI | CSIPHY | I2C 地址 | 安装角 | 附属器件 | 推断 |
| --- | --- | --- | --- | --- | --- | --- |
| `cam-sensor0` | master 1 | 1 | — | 90° | 马达、闪光、EEPROM | 后摄主摄 |
| `cam-sensor1` | — | 4 | 0x10 | 270° | EEPROM | 前摄 |
| `cam-sensor2` | — | 2 | 0x7a | 90° | 闪光、EEPROM | 长焦（odm 里有 `CFR_para_T_2x`） |
| `cam-sensor3` | master 0 | 3 | — | 90° | 马达、闪光、EEPROM | 另一颗后摄 |

传感器**型号在厂商 DT 与 `camera.ko` 里都找不到**：高通把这部分放在用户态
sensor_lib 里。所以型号要靠读芯片 ID 确定，而不是猜。

## 里程碑

**M1 控制总线**（进行中）

启用 CCI，让 Linux 里出现 i2c 适配器，然后按上表地址探测、读芯片 ID。
已完成：板级设备树里 `&cci0`、`&cci1` 置为 okay，dtb 里确认生效。

**M2 传感器供电与时钟**

传感器要 vana/vdig/vio 三路电源（厂商 DT 里指向 PMIC 稳压器）和 MCLK
（`cam_mclk0..5`，gpio89..94，pinctrl 定义已在 SoC 设备树里）。这一步还要接
PMIC 的相机稳压器，是我们目前最不确定的一块。

**M3 单个传感器出流**

选定一颗（前摄最简单：无马达、无闪光），写它的 mainline 驱动或复用现成的，
先出 RAW，再谈 ISP。

**M4 CAMSS 管道**

CSIPHY → CSID → VFE（PIX 输出 NV12），与现有 `libcamera` 服务对接。

## 已知的坑

- `qcom_camss` 与 `clk-kaanapali-camcc` 都是模块，设备上目前没装。装模块要
  只装需要的，之前一次性装 1588 个模块导致过开机挂死。
- 厂商把相机温控、EEPROM、马达都放在用户态，主线没有对应层。
- TFE980 的硬件统计（AE/AWB 用）没有公开资料，参考项目的文档里也把这块列为缺项。
