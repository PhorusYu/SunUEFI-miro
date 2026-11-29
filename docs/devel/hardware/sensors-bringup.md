# 传感器接通记录

2026-11-29 实测。结论先说：**数据通路已经打通，桌面集成还差一步**。

## 已经work的部分

```
QRTR（ADSP node 5）
  → SSC 服务 400（Snapdragon Sensor Core）
  → adsprpcd sensorspd（FastRPC 的 sensors 保护域）
  → ADSP 读 odm 的 json 配置 + persist 的注册表
  → libssc（QMI）
  → ssccli 输出读数
```

实测读数（平放，Z 应为 9.8）：

```
Accelerometer: X=0.085 Y=0.371 Z=9.823 m/s²
```

`iio-sensor-proxy` 也已经通过 libssc 暴露了两个传感器给桌面：

```
=== Has ambient light sensor
=== Has compass (heading: 33.2)
```

## 没通的：加速度计没被 iio-sensor-proxy 认领

`monitor-sensor` 一直报 `=== No accelerometer`，因此自动旋转尚未生效。

已经排除的原因：

| 怀疑 | 验证 | 结果 |
| --- | --- | --- |
| 传输层不通 | `qrtr-lookup` 看到服务 400 | 通 |
| 固件/PD 没起 | `adsprpcd sensorspd` 打开句柄成功 | 通 |
| 配置缺失 | ADSP 日志里成功打开 persist 注册表 | 通 |
| libssc 属性类型 bug | 重编 libssc 加类型修复补丁 | 不是原因 |
| 传感器发布时序 | 加 `piano-sensors-wait` 等四个都就绪 | 不是原因 |

关键矛盾：**`ssccli --sensor accelerometer` 能读到数据**（走 libssc 的类型化构造函数），
但 `iio-sensor-proxy` 的 `ssc_accelerometer_discover()` 静默失败。日志显示它启动时只
发现了 `ambient_light` 和 `rotv` 两种数据类型，加速度计的发现流程根本没走到。

所以问题在 `iio-sensor-proxy` 的 `drv-ssc-accel.c` 内部，不在我们这一侧。下一步应当是
给这个文件的 `discover` 回调加日志，看 `ssc_sensor_accelerometer_new_sync()` 返回的
真实错误；或者对比参考项目构建的二进制是否还有额外补丁。

## 落地步骤（可重放）

**1. 内核/设备树**

fastrpc 节点需要非安全域，否则只会创建 `/dev/fastrpc-adsp-secure`，
`adsprpcd` 无法附着：

```dts
fastrpc {
	compatible = "qcom,fastrpc";
	qcom,glink-channels = "fastrpcglink-apps-dsp";
	label = "adsp";
	qcom,non-secure-domain;
	...
};
```

**2. 导入厂商配置**（`super` 里的动态分区在 Linux 下没有 device-mapper 时用 loop+偏移）

```sh
tab=$(piano-sensors-lp-table /dev/disk/by-partlabel/super odm_a)
start=$(echo "$tab" | awk '{print $5}'); sectors=$(echo "$tab" | awk '{print $2}')
loop=$(losetup -r -o $((start*512)) --sizelimit $((sectors*512)) --show -f /dev/disk/by-partlabel/super)
dump.erofs --path=/etc/sensors/config --cat "$loop" > json.lst   # 73 个文件
```

需要三份数据：odm 的 `/etc/sensors/config`（73 个 JSON）、vendor 的
`/etc/sensors/sns_reg_config`、persist 的 `sensors/`（注册表与校准，只读挂载
`ro,noload` 后拷贝，绝不写原分区）。

**3. 守护进程**

用 Debian `contrib` 的 `fastrpc-support`，**不要**用 `hexagonrpcd`——后者按
droid-juicer 的布局找文件，不认 Android 的绝对路径，会一直报 json.lst 找不到。

```ini
# adsprpcd-sensorspd.service
ExecStart=/usr/sbin/adsprpcd sensorspd
```

**4. 时序**

`iio-sensor-proxy` 启动时只枚举一次类型列表，必须等 PD 把传感器发布完：
`piano-sensors-wait` 逐秒用 `ssccli --sensor X --timeout 1` 试探，
四个都通再放行。iio-sensor-proxy 的 unit 需要 `Wants=`/`After=` 指向
`adsprpcd-sensorspd.service`。

## 系统侧改动清单

为做这件事在设备上加了这些（都可回滚）：

- `sources.list` 加 `contrib` 与 `deb-src`
- 安装 `libssc-bin`、`libssc-dev`、`iio-sensor-proxy`、`qrtr-tools`、`erofs-utils`、
  `dmsetup`、`strace`、`fastrpc-support`、`libfastrpc1`
- 重编并安装 `libssc`（带属性类型修复与 bound-open 补丁）、`iio-sensor-proxy`
  （带 claim-race 补丁）——两者都没解决加速度计问题
- `/var/lib/piano-sensors/` 存放导入的配置与注册表副本
