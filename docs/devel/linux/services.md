# Linux 服务源码地图


手机上运行的硬件服务来自本仓库与固定版本的上游 `debian-piano`。修改服务时，要同时看 unit 的 `ExecStart` 和对应脚本的构建来源；设备上的 `/usr/lib/piano/` 是安装结果。

| 要修改的内容 | 源码位置 | 安装位置或构建入口 |
| --- | --- | --- |
| USB 网络等 systemd unit | [`linux/bsp/common/usr/lib/systemd/system/`](../../../linux/bsp/common/usr/lib/systemd/system/) | 配置包安装到 `/usr/lib/systemd/system/` |
| 共用硬件配置 | [`linux/bsp/manifest.json`](../../../linux/bsp/manifest.json) | `piano-device-config` 拥有 UCM 和通用设备规则 |
| 硬件运行时安装 | [`tools/stage_piano_ram_hardware.py`](../../../tools/stage_piano_ram_hardware.py) | 安装相机配置与显式诊断工具，清理旧的按序加载服务 |
| 按需充电记录 | [`linux/bsp/common/usr/lib/piano/charge-monitor`](../../../linux/bsp/common/usr/lib/piano/charge-monitor) | `piano-charge-monitor.service`，经共用 BSP 安装，preset 默认关闭 |
| DMA 状态诊断 | [`linux/userspace/piano-ram-hardware-prepare`](../../../linux/userspace/piano-ram-hardware-prepare) | 仅用于显式诊断，不阻止模块自动探测 |
| 触屏上报与多点输入 | [`0469-LOCAL-input-focaltech-ft3683-spi-add-the-o11u-touchscreen-controller.patch`](../../../patches/linux/7.3/0469-LOCAL-input-focaltech-ft3683-spi-add-the-o11u-touchscreen-controller.patch) | 编入 `focaltech_ft3683_spi`，在 SPI 中断线程中直接上报标准多点输入事件 |
| 相机服务、图像处理与控制接口 | [`linux/bsp/optional/camera/`](../../../linux/bsp/optional/camera/) 与 [`linux/userspace/camera/`](../../../linux/userspace/camera/) | 共用 Makefile 编译服务与客户端，两条运行库构建入口使用同一份源码 |
| 音频 UCM、模块加载参数、udev 配置 | [`linux/bsp/common/`](../../../linux/bsp/common/) | 按目录布局安装；文件清单在 `linux/bsp/manifest.json` |
| Linux 调试入口与引导脚本 | [`linux/userspace/`](../../../linux/userspace/) | 包含 `piano-debug-bootstrap`、debug/serial unit、磁盘与 RAM 引导脚本 |
| GNOME 电源键与保护套合盖 | 内核输入事件、发行版 udev、logind 和 GNOME | 无项目专用服务；产品的默认设置与升级行为见[电源键和合盖](../hardware/power-button.md) |
| 内核配置与板级设备树 | [`linux/configs/`](../../../linux/configs/) 与 [`linux/dts/`](../../../linux/dts/) | 内核源码由 `patches/linux/7.3/series.json` 从公开稳定版重建，补丁来源见内核角色说明 |

手指输入由 `focaltech_ft3683_spi` 直接处理，不需要用户空间读取者。驱动按 SPI 读回整份 84 字节报文并校验 CRC；V2 记录在四字节头之后占八字节，旧式记录则一直扫描到 ID 结束符，避免已释放的触点遮住后面的触点。两种记录格式都支持十点，坐标沿用原厂的分数编码和板级缩放。未知的报文模式直接拒绝，不合成空帧。十点同时按下已在手机上的浏览器多点触控测试和内核输入事件中确认。

`piano-touch.service` 是上游 piano 的手写笔初始化（`/usr/lib/piano/pen-control.py`），
与触屏无关；miro 没有触控笔，这套 unit、`linux/userspace/pen/` 和
`linux/userspace/fingerprint/` 都来自上游实现，从未在 miro 上验证。

硬件驱动通过 OF、platform、SPI、RPMsg 等标准 modalias 加载，依赖由设备树、内核 supplier 和延迟探测表达。显示、输入、无线、音频和视频没有按加载顺序运行的用户空间服务。热更新定位后的修复必须写回内核、设备树或对应程序源码。

蓝牙地址由 UEFI 通过标准设备树属性交给内核，触屏解码由设备绑定事件触发。ADSP 和 CDSP 由内核 `remoteproc` 驱动自动启动，设备树不再禁用 ADSP 自动启动，也不依赖用户空间等待显示接管。

相机服务在用户会话开始前创建 V4L2 loopback 节点，并发送 systemd 就绪通知；只有应用请求视频时才启动采集。相机驱动由硬件别名自动探测，`CAMERA_START=0` 禁用图像服务。升级时一起更新 unit 和 helper。

miro 的相机仍在 bring-up：`drivers/media/platform/qcom/camss/` 已有 SM8750、CSID980 和 VFE980 支持，CCI 总线已经能用，主摄 OVX8000 的电源、时钟和复位接线已按原厂设备树核对；但四颗传感器（主摄 OVX8000、前摄 OV20B40、长焦 s5kjn5、超广 s5kkd1）都没有主线传感器驱动，主摄本体在 I2C 上始终不应答，只有模组 EEPROM 应答，没有任何一路出图。`video40/41` 是 loopback 节点，不能凭枚举判定有图像。硬件事实见[相机硬件真相](../hardware/camera-hardware-truth.md)。


相机3A指自动曝光、白平衡和对焦，由 `piano-camerad` 使用内核 sensor/ISP 控件实现。这套控制循环在 miro 上还没有可用的传感器数据，任何曝光、白平衡或对焦结论都要等主摄出图之后才能成立。

## 充电记录

记录器只读 power-supply、IIO、hwmon、thermal、Type-C、CPU/GPU 频率和
背光接口。每条 JSON 记录包含 UTC 时间、启动 ID、boottime、采样耗时与
读取错误；数值沿用 sysfs 单位，电源电压、电流为微伏、微安，电源温度为
0.1°C，thermal 与 IIO 温度为毫摄氏度，原始 ADC 保留 scale 和 offset。
`power_w` 从读数计算，PMIC 与电荷泵输入分别保存，合计只作为输入估算，
电池功率正值为净充入、负值为净放电。

在线时每 2 秒采样，离线时每 60 秒采样；netlink 插拔通知提前结束等待，
状态未知时按 2 秒重试。MCA 固件摘要至多每分钟读取一次，插拔时可提前
刷新，认证进行时跳过；不写 debugfs 或启用电荷泵 ADC。一个传感器读取
失败不会丢弃其他数据。系统睡眠不被该服务阻止。

`/var/log/piano-charge-monitor/samples.jsonl` 保存当前记录，每段最多
1 MiB；满段压缩为按序号排列的 `samples-*.jsonl.gz`。当前文件、旧段与
压缩暂存合计不超过 20 MiB，空间不足先删除最早旧段。文件锁防止多个
实例写入同一目录，重启时只截掉未完成的最后一行。服务使用只读系统和
内核接口保护，仅允许日志目录写入。启停与导出见[快速上手](../../user/getting-started.md#充电记录)。

## 两条 rootfs 构建路径

Debian 根系统由 [`tools/assemble_rootfs.py`](../../../tools/assemble_rootfs.py) 安装发行版、桌面和显式选择的 BSP/运行时包；[`tools/package_bsp.py`](../../../tools/package_bsp.py) 按 `linux/bsp/manifest.json` 打包本地配置。配置包本身不自动启用服务，也不包含内核模块或原生程序。

相机配置和诊断程序仍由运行组件组装；产品镜像会检查包拥有的硬件文件没被后续步骤覆盖。

桌面包由 rootfs 构建自动安装，源码与二进制摘要写入发行版 manifest，构建日志
并入 CI 的 `logs.zip`。单独构建使用 `./build.sh gsd --sysroot <Debian root>`、
`./build.sh gdm --sysroot <Debian root>` 和
`./build.sh pipewire --rootfs <Debian root> --output <build 下的包目录>`。
构建相机插件时用 `--libcamera-packages` 指定同一 Debian 的 libcamera 包目录。

Debian 从签名 sid 源码重建 PipeWire 的同版包组，保留 Debian 原有拆包和依赖，
同一批 libcamera 归档用来构建相机插件。修正后的 V4L2 采集由
`libspa-0.2-modules` 提供；相机没有可列出的控件时，WirePlumber 仍能连接视频节点。
旧系统使用普通 APT 升级，`pipewire-v4l2-source` 会被替换成可删除的空过渡包
（Debian `debian/control` 里的 `oldlibs` 包，见
`patches/pipewire/1.6.9/0010-debian-v4l2-source-transition.patch`），原有插件和加载配置
一起移除。新镜像不装这个过渡包，也不默认安装测试或开发包。
从原先只替换插件的版本升级前，可用 APT 下载现装的整组软件包保留回退副本；
Debian sid 更新后，官方源可能不再提供对应的旧版服务端和库。

补丁处理格式枚举与首选格式、运行中 caps、缓冲池锁顺序、借用 MemPtr 的复制，
以及录像持有的 V4L2 复制帧；模块选择与缓冲管理见
[相机接口](../hardware/camera-controls.md#帧时间戳与错误)。
`patches/pipewire/<版本>/series.json` 记录来源和补丁摘要，构建输入变化会使旧包缓存失效。
19 项格式测试串行运行，使用隔离的 GStreamer registry，
不扫描系统插件；它们不替代手机上的相机、录屏和屏幕共享验证。

GDM 在真实 KMS 设备提供显示接口后启动会话：设备树的临时帧缓冲按平台驱动识别，
不只检查 `ID_PATH` 前缀，纯渲染 GPU 也不作为显示就绪的依据。补丁复用 GDM 原有的
udev 事件与超时，不增加显示服务、固定延时或桌面重启脚本。硬件运行时安装同时清理
显示管理器对旧 `piano-display.service` 的专用依赖，保留其他用户配置。软件桌面截图
只证明合成器渲染成功，内屏输出需结合 DRM 活动平面和外部实拍确认。

内屏从 `simpledrm` 交接到 msm 时，KMS 可能给出零项 Gamma LUT；Mutter 的空 LUT 补丁
把它当作已有的 NULL bypass 处理，避免重采样时除以零和访问空数组，GNOME Shell
不会在这次接管中退出。GDM 使用 udev 的平台设备路径，不依赖 `card` 的枚举顺序；
设备就绪后立即开始登录，超过十秒仍尝试正常启动。

锁屏重新认证也使用 GDM 原有的 PAM 和 D-Bus 通道。客户端取消时关闭认证会话，
不再向取消方发送 `Reset`，避免 GNOME Shell 51 再次取消、重建认证的循环。
请求被替换或客户端断开时，先关闭认证会话、停止 PAM 子进程，再释放对象；
认证会话仍被会话对象引用，只释放请求本身会留下未结束的 PAM 子进程和 D-Bus
连接，反复请求还可能耗尽登录 worker 的文件描述符。
