# miro 摄像头闪光灯

闪光灯控制器在 PM8550 上，两路灯组分别对应 1＋4 和 2＋3 通道，可以经标准 LED 接口
点亮手电筒，也可以经标准 V4L2 flash 控件触发短闪。**但相机还没有出图**：没有传感器
subdev，`flash-leds` 没有可以挂靠的相机节点，曝光窗口也无从确认，所以闪光拍照的前置
条件未满足。这一页区分两件事：不依赖相机的灯控部分已经能用，依赖相机的那部分没做。

## 身份、接线与限值

原厂最终 Android 设备树将控制器放在 PM8550 的 SPMI SID 1、基址 `0xee00`。
实机只读寄存器返回 `type=0x18`、`subtype=0x07`，对应标准驱动支持的四通道 IP。
原厂后摄的两个请求入口不是物理接线：HyperOS 控制中心实际开启全部四路。
原厂设备树也注明了 `0x9`（1＋4）和 `0x6`（2＋3）两个配对。
两组均能单独出光，采用与[主线 SM8750 参考板](https://github.com/torvalds/linux/blob/master/arch/arm64/boot/dts/qcom/sm8750-mtp.dts)
相同的两通道分组，无需扩展绑定或改动供电。

电流属性表示一组的总电流，驱动在组内均分。每组持续手电筒上限为 100 mA，
闪光上限为 400 mA、300 ms；改为配对后仍保留原有板级总电流上限。
[原厂实现](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/45fb9bd6ae5ba2942fc1d53e4b6b46ef76992f71/drivers/leds/leds-qti-flash.c#L1710)
允许短时提高 torch 电流，再按时间降档。标准驱动不提供这条曲线。

## 内核与设备树

共享的 [flash overlay](../../../linux/dts/piano-camera-flash.dtso) 禁用原厂
flash 节点和 trigger 配置，在原位置创建标准 PM8550 `led-controller@ee00`。
overlay 最后一段把 `flash-leds` 写进 `cci-ml` bus 1 上的 `camera@10`，那是上游钢琴
平板的后摄 S5KJN1 节点（overlay 注释里写着这个名字）；miro 上没有这个节点，这一段不会
落地，因此现在没有 `MEDIA_LNK_FL_ANCILLARY_LINK` 把闪光灯和相机连起来。绑定见
[qcom,spmi-flash-led.yaml](https://github.com/torvalds/linux/blob/master/Documentation/devicetree/bindings/leds/qcom,spmi-flash-led.yaml)。

内核配置见 [linux/configs/piano-flash.config](../../../linux/configs/piano-flash.config)：
`CONFIG_LEDS_CLASS_FLASH=m`、`CONFIG_LEDS_QCOM_FLASH=m`、
`CONFIG_V4L2_FLASH_LED_CLASS=m`、`CONFIG_VIDEO_V4L2_SUBDEV_API=y`；
`MEDIA_CONTROLLER` 与 `V4L2_ASYNC` 由 Kconfig select。驱动提供 torch brightness、
flash brightness、timeout、strobe 和 fault。V4L2 wrapper 提供对应的标准控件；
节点编号随探测顺序变化，应通过 media graph 和设备名定位，不固定 `/dev/v4l-subdevN`。
V4L2 关灯时读回已设置的档位，下次点亮仍使用该档。开灯时读回由 LED 驱动提供；
PM8550 没有实际电流的读回回调，不能把亮度控件的数值当作电流量测。

[平台补丁](../../../patches/linux/7.3/0304-LOCAL-leds-qcom-flash-piano.patch)修正释放
循环的索引，并让合法 5 mA 电流档位经过 LED 亮度转换后保持一致：转换到 0..255 编码时
向上取整，硬件 setter 继续向下取整并保留原电流上限、温控与故障处理。
零亮度关闭灯组。[定时器修复](../../../patches/linux/7.3/0445-LOCAL-leds-qcom-flash-fix-safety-timer.patch)
让硬件按请求的时长截止：最低 10 ms 对应 `0x80`，而 `0x00` 表示关闭定时器，
供持续手电筒使用。

## 不依赖相机的部分

手电筒和短闪只用到 LED class 与 V4L2 flash 控件，不需要传感器驱动，这两条路径在 miro
上是可以直接下发的。已经核对的硬件行为：

- 两组灯组按 35 mA／通道点亮时，灯控芯片报告上升完成；
- 旧配置的 1＋2 组合在同电流下不出光，芯片报告开路、短路或供电未就绪的汇总故障；
- 当前驱动只读部分故障寄存器，V4L2 `faults=0` 不能排除这种故障；
- 10、20、300 ms 三档在关灯时读回的实际编码符合预期。

## 前置条件未满足的部分

闪光拍照要冻结曝光、白平衡和对焦，等冻结之后真正开始的传感器帧，再开启有硬件超时的
闪光，并只交付完整曝光区间落在亮灯窗口内的帧。这条链路现在缺三样东西：

1. 传感器 subdev：四颗都没有驱动，`0x20` 的主摄不应答；
2. `flash-leds` 的 ancillary link：没有后摄节点，overlay 的那一段落不下来；
3. 可比的帧时间：SOF／EOF 只在 TPG 上有，真实传感器的积分时序无法测。

因此以下结论是上游钢琴平板（S5KJN1／OV32D40，能出图）上测得的，不能算 miro 的结果：
100 mA 下 40 ms 和 80 ms 的短闪光由后摄画面确认亮帧与随后熄灭；修正前芯片约在
52 和 91 ms 完成下降，换入修正后的驱动后约为 42 和 81 ms。miro 要重做这两项，先把主摄 bring-up 推到出图。

`piano-camera-ctl capture rear --flash` 这类强制闪光拍照命令属于既有相机服务，在 miro
上没有可用路径；控件、帧关联和命令细节见[相机格式与控件](camera-controls.md#闪光灯)。
