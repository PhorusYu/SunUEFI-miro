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

## M1 结果：CCI 通了，但踩了个引脚复用的坑

启用 `&cci0` 与 `&cci1` 之后：

```
i2c-3  Qualcomm-CCI        i2c-5  Qualcomm-CCI
i2c-4  Qualcomm-CCI        i2c-6  Qualcomm-CCI
i2cdetect 四条总线均可正常扫描
```

但**触摸屏同时失灵了**，手指点屏幕完全不上报事件。重新绑定触摸驱动时内核给出了原因：

```
sm8750-tlmm f100000.pinctrl: pin GPIO_114 already requested by ac7b000.cci;
                             cannot claim for f100000.pinctrl:704
focaltech-ft3683-spi spi0.0: error -EINVAL: failed to get avdd gpio
focaltech-ft3683-spi spi0.0: probe with driver focaltech-ft3683-spi failed with error -22
```

**CCI0 的 SCL 引脚（GPIO 114）就是触摸屏的 AVDD 电源使能。** CCI0 先绑定并
request 了这个脚，触摸驱动就拿不到，探针失败，设备虽然还在 `/dev/input` 里
但没有任何事件。

处理方式：

1. 运行时解绑 `ac7b000.cci` 释放引脚，再重新 bind 触摸驱动，立刻恢复，
   不需要重启；
2. 板级设备树**不再启用 CCI0**，只保留 CCI1，并在注释里写明原因。

之所以可以不要 CCI0：厂商设备树里主摄走 `cci-master 1`（即 CCI1），
CCI0 只服务另一颗后摄。这颗引脚的复用关系不在任何文档里，只能靠内核报错发现。

另外那些 `i2c-qcom-cci: master 1 queue timeout` 是 `i2cdetect` 扫总线时的噪声
（传感器尚未供电，没有器件应答），不代表 CCI 本身有问题。

## M1.5 结果：CAMSS 管线起来了

补齐时钟之后：

```
qcom-camss ac04000.isp: Entity type for entity msm_tpg0 was not initialized!
（三条 TPG 警告，无害）
/dev/media0                                    → qcom-camss
/dev/video2 … /dev/video21                     → msm_vfe0..4 各 4 路
/dev/v4l-subdev*                               → msm_csid0..4、msm_tpg0..2
```

media 拓扑里 TPG0-2 各连到 5 个 CSID，说明 CSID/VFE 这条链已经完整注册。

### 中间查到的两件事

**VFE 资源表是 piano 专用的。** `camss.c` 里对 `xiaomi,piano` 有单独的
`vfe_res_sm8750_piano` 表，它比通用 SM8750 表多要求 10 个时钟：

```
camnoc_nrt_axi
vfe0_bayer / vfe0_bayer_fast_ahb / cpas_vfe0_bayer
vfe1_bayer / vfe1_bayer_fast_ahb / cpas_vfe1_bayer
vfe2_bayer / vfe2_bayer_fast_ahb / cpas_vfe2_bayer
```

camcc 驱动里 `CAM_CC_TFE_N_BAYER_CLK`、`CAM_CC_CAMNOC_NRT_AXI_CLK` 等都已实现，
只是 camss 节点没声明，`devm_clk_get()` 返回 -ENOENT。补进 DT 后探针通过。

**打包工具会覆盖 ISP 状态。** `tools/build_miro_ram_boot.py` 的覆盖层里原本硬编码
`isp@ac04000 { status = "disabled"; }`，板级 DTS 启用不起作用，已改为 okay。

## M2 的准备：前摄的接线已经查清

从厂商设备树解析出的前摄（`cam-sensor1`，I2C 0x10，CSIPHY 4）：

| 项目 | 值 |
| --- | --- |
| cam_vio（2.8 V） | `pm8010m` LDOM3 → 我们的 `vreg_l3m_2p8` **已定义** |
| cam_vana（1.104 V） | `pm8010m` L1 → 我们的 `vreg_l1m_1p1` **已定义** |
| cam_vdig（1.2 V） | `PMH0101` LDOK7 → 尚未确认对应哪一路 |
| MCLK | `CAMIF_MCLK4` = GPIO 93，pinctrl `cam_mclk4` 已在 SoC 树里 |
| RESET | `CAM_RESET4` = GPIO 7 |

也就是说两路关键电源在板级 DTS 里已经有了，剩下的工作是接 MCLK、复位、
以及确认 vdig，然后把传感器节点挂到 CCI1 上，用 i2cdetect 读芯片 ID。
