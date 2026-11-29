# 相机开工记录（SM8750 / miro）

2026-11-29。miro 是 Redmi K80 Pro（SM8750，Kaanapali）。这一页记做到哪一步、缺什么。

## 现状：内核链路通了，传感器还不出图

内核侧整条链路已经打通：CAMSS、CSIPHY、CSID、VFE、CCI、CAMCC 都在，
`/dev/media0` 与 22 个视频节点正常注册。四颗传感器的型号、地址、供电、时钟和复位
已按厂商实测值对齐。**但还没有出图**：四颗传感器本体都不在 I2C 上应答（主摄总线
上只有模组 EEPROM `0x54` 响应），主线内核也没有其中任何一颗的驱动，需要自写
V4L2 subdev 驱动。

| 位置 | 厂商驱动名 | 芯片 ID | 状态 |
| --- | --- | --- | --- |
| 主摄 | `miro_sunny_ovx8000_wide_i`（OVX8000） | `0x5650`，I2C 0x20 | 电源/时钟/复位已接好，`0x20` 无应答 |
| 前摄 | `miro_sunny_ov20b40_front_i`（OV20B40） | — | 只有厂商 DT 的接线，未开始 |
| 长焦 | `miro_ofilm_s5kjn5_tele3x_i_ois`（S5KJN5） | — | 未开始 |
| 超广角 | `miro_ofilm_s5kkd1_ultra_i`（S5KKD1） | — | 未开始 |

型号与接线的来源、以及踩过的电压坑见[相机硬件真相](camera-hardware-truth.md)。

## 内核侧清单

补丁库里相机相关的已有 36 个以上，覆盖整条链路：

```
CAMSS SM8750 兼容   CSID 980        VFE 980
CSIPHY v2.3.0       6 个 CSIPHY     3 个 CSID + 2 个 CSID Lite
TPG v2.3.0          3 个 VFE + 2 个 VFE Lite
CAMCC（kaanapali）  CCI（三组，各两个 i2c 主机）
```

内核配置也已经在（`patches/linux/7.3/0242-EXTERNAL-arm64-configs-piano.patch`）：

```
CONFIG_VIDEO_QCOM_CAMSS=m
CONFIG_CLK_KAANAPALI_CAMCC=m     ← Kaanapali 就是 SM8750 的代号
CONFIG_I2C_QCOM_CCI=m            ← CCI 的 i2c 适配器，符号名不是 V4L2_CCI
```

`CONFIG_MEDIA_CONTROLLER` 由 CAMSS 在 Kconfig 里 select。

板级设备树里 `&camss`、`&cci1` 是 `okay`，`&cci2` 也开着（留给前摄探测），
`cci0` 保持 `disabled`（原因见下）。
`tools/build_miro_ram_boot.py` 的覆盖层也已把 `isp@ac04000` 置为 `okay`。

## 硬件接线（取自厂商设备树 cam-sensorN 节点）

| 节点 | CCI | CSIPHY | 安装角 | 附属器件 | 推断 |
| --- | --- | --- | --- | --- | --- |
| `cam-sensor0` | master 1 | 1 | 90° | 马达、闪光、EEPROM | 后摄主摄 OVX8000 |
| `cam-sensor1` | — | 4 | 270° | EEPROM | 前摄 OV20B40 |
| `cam-sensor2` | — | 2 | 90° | 闪光、EEPROM | 长焦 S5KJN5（odm 里有 `CFR_para_T_2x`） |
| `cam-sensor3` | master 0 | 3 | 90° | 马达、闪光、EEPROM | 超广角 S5KKD1 |

厂商 DT 的 `cam-sensor0` 没有 `reg` 属性，I2C 地址由 `camera.ko` 的 sensor_lib 决定；
主摄的 `0x20` 取自 Android 抓到的 dmesg，同一条日志还给出了 `sensor_id:0x5650`。

## 里程碑

**M1 控制总线**（完成）

启用 CCI，让 Linux 里出现 i2c 适配器，再按上表地址探测、读芯片 ID。
板级设备树里 `&cci0`、`&cci1` 置为 okay，dtb 里确认生效；随后因引脚复用只保留 CCI1。

**M2 传感器供电与时钟**（主摄完成）

主摄四路电源、MCLK1（GPIO 90）和 RESET1（GPIO 6）都按厂商实测值接好，
数值见[相机硬件真相](camera-hardware-truth.md)与[M2 记录](camera-m2-bringup.md)。

**M3 单个传感器出流**（阻塞）

选定一颗（前摄没有马达，结构最简单；主摄已经接好线），写它的 mainline 驱动或复用
现成的，先出 RAW，再谈 ISP。当前阻塞在传感器不应答。

**M4 CAMSS 管道**（未开始）

CSIPHY → CSID → VFE（PIX 输出 NV12）。链路的驱动侧已经注册，但 PIX 捕获节点没有
可协商的传感器格式；`piano-camerad`、libcamera 这些既有的上层实现在 miro 上都
建立在“传感器能出图”之上，现在没有可用路径。

## 已知的坑

- `qcom_camss` 与 `clk-kaanapali-camcc` 都是模块。装模块要只装需要的，之前一次性
  装 1588 个模块导致过开机挂死。
- 厂商把相机温控、EEPROM、马达都放在用户态，主线没有对应层。
- TFE980 的统计 write master 寄存器在 MiCode 与 Qualcomm 公开的 `cam_tfe980.h`
  里已有描述，缺的是统计 payload 的布局、长度和实机数据，见
  [TFE980 公开资料与 metadata](camera-controls.md#tfe980-公开资料与-metadata)。
- 主线 `drivers/media/i2c/` 里没有 OVX8000、OV20B40、S5KJN5、S5KKD1 中的任何一颗，
  自写之前先确认寄存器手册是否可得。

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
加上 iris 编解码器的 `/dev/video0`、`/dev/video1`，设备上一共 22 个视频节点。
拓扑里没有传感器实体：`0x20` 不应答，也就没有 subdev 可以挂上去。

### 中间查到的两件事

**VFE 资源表是 piano 板级兼容专用的。** `camss.c` 里对 `xiaomi,piano` 有单独的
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

## M2 结果：主摄上电齐了，I2C 仍无应答

主摄按厂商接线接好后的实测值：

| 项目 | 值 |
| --- | --- |
| cam_vana（2.8 V） | `camera_wide_avdd_ldo`，GPIO 127，高有效 |
| cam_vio（1.8 V） | pm8550 ldo10（`vreg_l10b_1p8`） |
| cam_vdig（1.104 V） | pm8550ve ldo1，写成 1.2 V 会整机复位 |
| cam_vaf（1.8 V） | pm8550 ldo7（`vreg_l7b_1p8`） |
| MCLK | `cam_mclk1` = GPIO 90 |
| RESET | GPIO 6 |
| CCI | CCI1 |

表里是厂商实测的接线值，补丁集还差两步：板级 DTS 里 vdig 那一路的节点名是
`vreg_l1i_1p2`（`1200000` µV，见 `0241-EXTERNAL-arm64-dts-sm8750-piano.patch`），
`0480-LOCAL-arm64-dts-qcom-sm8750-main-camera-wiring.patch` 的 `miro-cam-probe`
节点仍引用它，电压还没改成 1104000 µV，`cam_vaf` 也还没写进节点。

结果是 CCI1 上只有 `0x54`（模组 EEPROM）应答，`0x20` 的 OVX8000 本体在四种时序
组合、19.2／24／26 MHz 三种时钟下都不应答。剩下的怀疑方向和取厂商 `power_setting`
表的办法记在[相机硬件真相](camera-hardware-truth.md)。

前摄仍只有厂商 DT 的预测值（`cam-sensor1`，I2C 0x10，CSIPHY 4，MCLK4 = GPIO 93，
RESET4 = GPIO 7），这些都没有在 miro 上验证过；主摄这条路走通之前不铺开。
地址本身还有矛盾：厂商 DT 写 0x10，Android 日志里前摄打印的是
`slave_addr:0x20`（见[相机硬件真相](camera-hardware-truth.md)），两处不一致。
