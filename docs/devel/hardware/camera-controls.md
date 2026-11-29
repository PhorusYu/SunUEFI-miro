# 相机格式与控件

miro 的相机还没有出图：内核 CAMSS 链路注册正常，但四颗传感器都没有主线驱动，本体也不在
I2C 上应答（主摄只读到模组 EEPROM `0x54`）。所以这一页只写对 miro 成立的 CAMSS／V4L2
机制、驱动侧已经落地的部分和上层缺什么，没有分辨率、帧率、3A 的实测结论。piano 平板
（S5KJN1／OV32D40，已能拍照）那套格式与控件的实测数据不是 miro 的结果，没有搬过来。

## 当前状态

```
/dev/media0            qcom-camss
/dev/video2 … 21       msm_vfe0..4 各 4 路
/dev/v4l-subdev*       msm_csid0..4、msm_tpg0..2
/dev/video0 / 1        iris 编解码器
```

一共 22 个视频节点，拓扑里没有传感器实体，也没有 `sensor → CSIPHY → CSID → VFE` 的
链路。PIX 捕获节点缺少可协商的上游格式，`S_FMT`／`S_PARM` 没有真实传感器模式可以落。
要往下走，先得有 V4L2 subdev 驱动（自写 OVX8000、OV20B40、S5KJN5、S5KKD1 中的一颗），
现状见[相机开工记录](camera-bringup.md)和[相机硬件真相](camera-hardware-truth.md)。

SM8750 TFE980 的 PIX sink 接收四种排列的 RAW10 Bayer，source 和对应捕获节点只输出
NV12。RAW10 原始采集走 RDI，不能因 PIX 接收 Bayer 就把它公布为 RAW10 捕获设备。
[格式补丁](../../../patches/linux/7.3/0423-LOCAL-camss-pix-capture-formats.patch)分别描述
sink 和捕获格式，并让 SM8750 sink 的默认值落在支持的格式中；不再共用包含 RAW10 和
NV12 的捕获枚举。

NV12 捕获和裁切使用相同的尺寸步长：宽度为 16 的倍数，高度和裁切起点按完整色度样本
对齐。缩放下限按 16 倍比例向上取偶数。DMA 基址和 PIX 行跨度按 TFE980 的 256 字节
地址单位校验。

## 内核接口与 libcamera

图像、控件和帧事件使用 V4L2；颜色矩阵仍有本地私有控件。TFE 的 `vfe_isp_params` 是
内核内部状态，不是用户空间可以排队的参数缓冲接口。上层要用相机，先要有能枚举格式的
subdev，这一层在 miro 上还不存在。

CAMSS 每个图像平面只向硬件写一个 DMA 基址。[缓冲区校验](../../../patches/linux/7.3/0443-LOCAL-media-camss-validate-capture-dma-ranges.patch)
在写入前确认映射后的连续地址覆盖协商的 `sizeimage`。连续范围可以由相邻的多个 DMA 段
组成，不要求整个缓冲区都连续；范围不足时，Videobuf2 解除映射，缓冲区不会交给硬件。
SM8750 在传感器和接收链路启动成功后才提交捕获缓冲，再在帧边界开放 CSID 端口。启动
中途报错时，本次缓冲仍由 Videobuf2 持有。停流时先停止提交新地址，再用写入完成中断
核对在途缓冲的地址；PIX 同时核对亮度和色度写入。确认后才停止该路 CSID 和写入单元，
另一路可以继续采集。

如果写入完成无法确认，CAMSS 保留原缓冲和电源，请求摄像头专用 QTB 暂停。驱动收到硬件
确认后，读回 SMMU 的故障路由并同步旧上下文的 TLB，随后才将缓冲归还给 Videobuf2。
前后摄共用这个 DMA 流标识，触发隔离后两路均需整机关机再开机才能恢复。采集和故障隔离
期间，内核也阻止 kexec 和 kdump 接管尚未确认可以交接的设备。

内部测试图发生器（TPG）在 media 拓扑里有实体，真实传感器接入之前它是唯一能让
CSID／VFE 出帧的源。CAMSS 先为 VFE 写主机提交缓冲，打开 CSID 接收端口，再启用 TPG，
避免错过首帧的起始包。TPG 启动失败时，驱动先沿正常停流路径确认 DMA 已停止，再释放
kexec 保护。

### 现有服务与标准替代

仓库里的 `piano-camerad`、`piano-camera-ctl`、loopback 补丁和 libcamera 补丁链都是
piano 平板上跑通的实现：它们按 S5KJN1／OV32D40 的模式表配置 CSID→TFE PIX，做缩放、
NV12 输出、曝光与白平衡控制。这些代码在 miro 上不缺，缺的是它们依赖的传感器驱动和
模式表，所以现在没有可用路径，不能按“已支持拍照”记录。

libcamera 侧同样如此。libcamera v0.8.0 没有 TFE pipeline 和 IPA；上游 `simple pipeline`
对 CAMSS 使用软件 ISP，选择硬件 PIX 路径也没有 TFE 3A 参数和统计处理。
[CAMSS pipeline v3 提案](https://lists.libcamera.org/pipermail/libcamera-devel/2026-November/063337.html)
增加不同相机的 CSID／VFE 分配，但硬件 ISP 部分针对 QRB2210 OPE，不是 SM8750 TFE980。
[OPE 实现](https://lists.libcamera.org/pipermail/libcamera-devel/2026-November/063344.html)
仍用 `SwStatsCpu` 读取原始图像并复用 softISP IPA。仓库里 `build.sh libcamera` 的
Debian、Arch、SteamOS 构建流程可以重放，产物只有在传感器出图之后才有意义。

libcamera 的[传感器要求](https://github.com/libcamera-org/libcamera/blob/v0.8.0/Documentation/sensor_driver_requirements.rst)
要求 RAW sensor 提供 HBLANK、VBLANK、PIXEL_RATE，并把曝光表示为图像行。自写 miro 的
subdev 时要一次满足这套模型，不能沿用厂商用户态 sensor_lib 的写法再补空值。

### Media graph 与并发

CSID sink 是 pad 0，IPP 是 source pad 4，RDI 走 source pad 1；VFE sink／source 分别是
pad 0／1。设备节点编号由探测顺序决定，不是配置常量。SM8750 只公布同编号 CSID→VFE
链接，与 Gen4 的寄存器更新、帧时序和完成回调一致。

传感器实体缺席带来的直接后果：

- 没有 `sensor → CSIPHY → CSID → VFE` 的 enabled 链接，media 拓扑只有 TPG 一路源；
- 闪光灯和马达的 ancillary link 由传感器节点在注册时建立，miro 现在没有这些链接；
- 两路并发、交错停流、模式切换都没有真实帧可以验证，`v4l2-compliance` 也只能跑
  TPG 一侧的 ioctl 行为。

### TFE980 公开资料与 metadata

MiCode 的 [camera-kernel](https://github.com/MiCode/vendor_qcom_opensource_camera-kernel/blob/piano-w-oss/drivers/cam_isp/isp_hw_mgr/isp_hw/vfe_hw/vfe17x/cam_tfe980.h)和
Qualcomm 官方 [camera-driver](https://github.com/qualcomm-linux/camera-driver/blob/camera-kernel.qclinux.0.0/camera/drivers/cam_isp/isp_hw_mgr/isp_hw/vfe_hw/vfe17x/cam_tfe980.h)
都公开了 `cam_tfe980.h`，文件许可为 GPL-2.0-only。`tfe980_bus_hw_info` 描述统计 write
master 10–18 的寄存器、格式和完成组；同一源码的 `cam_vfe_bus_ver3.c` 提供帧模式、
stride、地址和 context 编程流程，可以作为统计 DMA 实现的依据。

| TFE980 输出 | write master | `cfg`／`image_addr` 偏移 | 传输格式 |
| --- | --- | --- | --- |
| AEC BE | 10 | `0x1700`／`0x1704` | PLAIN64 |
| AEC BHIST | 11 | `0x1800`／`0x1804` | PLAIN64 |
| Tintless BG | 12 | `0x1900`／`0x1904` | PLAIN64 |
| AWB BG | 13 | `0x1a00`／`0x1a04` | PLAIN64 |
| AWB BFW | 14 | `0x1b00`／`0x1b04` | PLAIN64 |
| AF BHIST | 15 | `0x1c00`／`0x1c04` | PLAIN64 |
| ALSC BG | 16 | `0x1d00`／`0x1d04` | PLAIN64 |
| Bayer RS | 17 | `0x1e00`／`0x1e04` | PLAIN32 |
| TMC BHIST | 18 | `0x1f00`／`0x1f04` | PLAIN64 |

这些输出同属 completion group 2，`comp_done_mask[2] = 0x70` 对应三个 context；MiCode
表还列出聚合完成中断 `mc_comp_done_mask[2] = BIT(25)`，Qualcomm 的上述版本未列出该
字段。用于对焦的 CAF 走独立 write master 22，`cfg`／`image_addr` 为 `0x2300`／`0x2304`，
completion group 4 的完成位为 `0x100`。两组完成事件需要分别处理，不能把 SM8650 的
统计中断处理原样搬过来。

#### 原厂统计布局与长度

以下结论来自 `OS3.0.309.0.WPYCNXM` 的 CamX 前端、平台、核心、CAF 解析器及缓冲管理库的
静态分析，用于独立实现硬件接口。没有执行或打包这些库，也不导入其算法和调校。还没有
采集原厂统计 DMA 数据和最终分配记录，表中长度不作为全部硬件模式已经验证的依据。

| 统计输出 | 原厂解析布局 | 长度依据与缺项 |
| --- | --- | --- |
| BG／BE | 每区域 80 字节，小端；R、Gr、Gb、B、Y 各有普通与饱和累加记录。每项占 64 位，sum 为低 34 位，count 为高 16 位 | 原厂 AEC BE、AWB BG、Tintless BG、ALSC BG 共用 64×48 的配置上限，完整网格为 245,760 字节；Blob 分配容量是 327,680 字节。仍缺采样语义、双 TFE 分割及实机数据核对 |
| AWB BFW | 每区域也是 80 字节颜色统计，包含 ROI 编号，最多 16 个区域 | 16 个完整区域为 1,280 字节；原厂格式 23 使用每行 10 个 64-bit word、共 16 行。它不是对焦清晰度统计 |
| CAF 普通网格 | 每个滤波器 16 字节：sum 为首个 64 位字的 bits 0–36，count 为 bits 39–61；sharpness 为第二个字的低 40 位 | 滤波器数和网格上限由同一个配置模式决定，见下表；前端调整后的计数与有效数据仍缺实机核对 |
| BHIST | 原厂解析器逐项读取小端 `u32`，取低 25 位；有效项数来自该帧配置 | 三个引擎的单通道模式均为 1,024 项，即 4,096 字节；AEC 另有 R、G、B、Y 四通道模式，每通道 512 项，共 8,192 字节。三者的 Blob 分配容量均为 8,192 字节；采样和分桶语义仍需核对 |

CAF 的普通网格模式与长度：

| 普通网格模式 | 滤波器顺序 | 每区域字节数 | 最大网格 | 最大有效载荷 |
| --- | --- | --- | --- | --- |
| 六组滤波 | H11、V1、H12、V2、H21、H22 | 96 | 32×24 | 73,728 字节 |
| 两组滤波 | H11、V1 | 32 | 48×48 | 73,728 字节 |

普通网格的滤波模式从 AF 配置传入前端，最终写入 HAF top 寄存器 `0x9370` 的 bit 5；
两组区域计数在转换后写入 `0x9650`／`0x9658` 的 bits 16–21，使用减一编码。前端还会按
裁切、采样和区域最小尺寸调整网格，因此 metadata 必须附带该帧应用的计数和模式。

两份公开 kernel 源码都没有统计计算模块的完整配置和输出记录定义；IQ 寄存器命令由用户
空间生成，再经 `CAM_ISP_IQ_BL` 和命令调度器 CDM 提交。PLAIN64 只描述传输打包，不确定
统计含义或分配长度。统计 write master 的 frame-based 模式将宽高设为零，公开代码没有
用分配长度设置写入上限；驱动必须先限制计算模块的输出，才能保证 DMA 不越过缓冲。

Linux 7.3 的 `v4l2-isp` 已合入通用 buffer／block header 和统计封装，但 header 的 `type`
明确由驱动定义，没有通用 Bayer grid、BHIST 或 BF payload。主线
[camss](https://github.com/torvalds/linux/tree/aacb7797504183a90d66b19b1efb555cfe9b3eec/drivers/media/platform/qcom/camss)仍无
TFE980 统计后端或 payload 定义。这部分在 miro 上全部未实现，而且只有等到传感器出图
之后才有意义的统计输入可谈。

## 闪光灯

miro 的闪光灯硬件在（PM8550 flash，两组，见[闪光灯](camera-flash.md)），但 V4L2 flash
控件要挂到传感器实体上才形成拍照路径：现在没有 sensor subdev，没有 `flash-leds`
ancillary link，也没有曝光窗口可以对齐。闪光拍照的前置条件未满足。

## 帧时间戳与错误

完整 SM8750 CAMSS 的 IPP 和 RDI0 使用 CSID980 锁存的物理计数器，通过标准 V4L2 接口
报告帧时间：

| 接口 | 时间含义 | 同一帧的编号 |
| --- | --- | --- |
| `V4L2_EVENT_FRAME_SYNC` | `timestamp` 是 CSI SOF，时钟为 `CLOCK_MONOTONIC` | `u.frame_sync.frame_sequence` |
| `VIDIOC_DQBUF` | `timestamp` 是 CSI EOF，标志为 `TIMESTAMP_MONOTONIC` 和 `TSTAMP_SRC_EOF` | `sequence` |

应用按表中的帧编号配对；`event.sequence` 是事件队列的序号，不能用来关联图像。DMA
完成、用户态出队和 ISP 转换均可能晚于 EOF。`DQBUF` 的 `timeval` 将纳秒截断到微秒，
保守覆盖 EOF 时取该微秒区间的上界，即换算为纳秒后加 999。

中断内依次读取物理计数器、`ktime_get_ns()`、物理计数器，以两次计数器读数的中点换算
锁存值。驱动要求 ARM64 `CNTFRQ_EL0` 为 19.2 MHz，否则拒绝换算；采样区间超过 50 微秒
或锁存值早于采样超过一秒时也拒绝换算。在 `CLOCK_MONOTONIC` 总瞬时速率与计数器标称
速率相差不超过 ±500 ppm 的条件下，误差保守上界为 550 微秒。CSI SOF 是帧包开始，
积分可能更早；内核不减去曝光时间，也不标记 `TSTAMP_SRC_SOE`。

libcamera `SensorTimestamp` 的语义是首行开始曝光、时钟为 `CLOCK_BOOTTIME`。这里的
CSI SOF 和 EOF 都不能直接填入该字段：还需要传感器积分相对 CSI 的时序和
MONOTONIC→BOOTTIME 换算。没有传感器驱动，这一层换算无从测量。

SOF／EOF 按双缓冲 FIFO 关联。标记缺失、不连续、接收端错误或无效换算会使该流持续返回
`V4L2_BUF_FLAG_ERROR`，直到重新开流。TFE 图像尺寸、CCIF 和约束错误另走 BUS 中断；
处理错误与完成缓冲共用 `output_lock`，先检查错误再发布图像。只有活动的 write master
允许访问 BUS 寄存器，停止最后一条流时在关时钟前屏蔽、清除并读回中断配置。

停流开始后，CAMSS 不再由完成中断提交缓冲。驱动等已经取走缓冲的 VFE／CSID 中断处理完，
再归还和清空队列，重开时不会用到上一次的槽位。这项修复只管软件队列，不将中断处理
结束视为硬件 DMA 已排空。见[停流修复](../../../patches/linux/7.3/0450-LOCAL-media-camss-serialize-buffer-completion.patch)。

实现见[物理帧时序补丁](../../../patches/linux/7.3/0363-LOCAL-camss-frame-timestamps.patch)和
[TFE BUS 修复](../../../patches/linux/7.3/0364-LOCAL-camss-tfe-bus-errors.patch)。
`camss_frame`、`camss_frame_error` trace 提供原始计数器、交叉采样和缓冲编号。
[PIX 采集补丁](../../../patches/linux/7.3/0236-EXTERNAL-media-camss-route-ipp-to-tfe-pixel-pipeline.patch)
保留帧时序和错误诊断，每一路各自维护采集状态。

产品内核不提供 ISP 寄存器脚本或任意 MMIO 读写入口。TFE 默认设置、缩放和图像控件由
驱动编程；诊断使用现有帧 trace 和错误日志。
