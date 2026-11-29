# 传感器接通记录

2026-11-29 实测。加速度计、光线、距离、罗盘四个传感器都已接到桌面，自动旋转可用。

## 已经可用的部分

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

## 四个传感器全部就绪

一开始 `monitor-sensor` 只报光线和罗盘，加速度计始终 `No accelerometer`。
排查过传输层、PD、配置、libssc 属性类型、传感器发布时序，都不是原因。真正的
原因是发行版自带的 udev 规则少了一个标记：

```
/usr/lib/udev/rules.d/80-iio-sensor-proxy.rules:
  SUBSYSTEM=="misc", KERNEL=="fastrpc-adsp*", ENV{IIO_SENSOR_PROXY_TYPE}+="ssc-light ssc-compass"
```

只有 `ssc-light` 和 `ssc-compass`。而 `iio-sensor-proxy` 里每个驱动的 discover
第一步都是查这个属性：

```c
if (!drv_check_udev_sensor_type (device, "ssc-accel", NULL))
	return FALSE;
```

没有 `ssc-accel` 标记，加速度计驱动的 discover 根本不会被调用，于是永远"没有
加速度计"。补一条规则即可（`81-iio-sensor-proxy-ssc.rules`，已放进 BSP 树）：

```
SUBSYSTEM=="misc", KERNEL=="fastrpc-adsp*", ENV{IIO_SENSOR_PROXY_TYPE}+="ssc-accel ssc-proximity"
```

补完立刻生效：

```
=== Has accelerometer (orientation: undefined, tilt: undefined)
=== Has ambient light sensor (value: 0.000000, unit: lux)
=== Has proximity sensor (near: 0)
=== Has compass (heading: unset)
    Tilt changed: face-up
```

顺带说明为什么此前几轮试探都不对：`ssccli --sensor accelerometer` 走的是 libssc
自己的类型化构造函数，与 iio-sensor-proxy 的 udev 筛选完全无关，所以它一直能读到
数据，反而把注意力引到了传输层。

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
tab=$(/usr/lib/piano-sensors/piano-sensors-lp-table /dev/disk/by-partlabel/super odm_a)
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
- 重编并安装 `libssc`（属性类型修复、首报有界等待）、`iio-sensor-proxy`
  （启动失败时回填等待中的 claim）——两者都没解决加速度计问题
- `/var/lib/piano-sensors/` 存放导入的配置与注册表副本

## 挂载矩阵与自动旋转

补上 `ssc-accel` 标记后加速度计被发现，但姿态被算成 `bottom-up`（上下颠倒）。
`iio-sensor-proxy` 的判定是：

```c
portrait_rotation  = atan2(x, sqrt(y*y + z*z));   /* >35° 才判竖向 */
landscape_rotation = atan2(y, sqrt(x*x + z*z));   /* >35°：y>0 → bottom-up，y<0 → normal */
```

实测竖握时重力落在传感器 Y 轴**正**方向（约 +9.2 m/s²），于是被判成 `bottom-up`。
说明这块面板的 Y 轴与常规相反，矩阵要同时翻转 X 与 Y：

```
ENV{ACCEL_MOUNT_MATRIX}="-1, 0, 0; 0, -1, 0; 0, 0, 1"
```

（参考项目给同款手机用的是 `0, 1, 0; -1, 0, 0; 0, 0, 1`，那是绕 Z 轴 90° 的版本，
在这台机器上会得到 `left-up`，不适用。）

校准后 `monitor-sensor` 的实测输出：

```
Accelerometer orientation changed: normal      ← 竖握
Accelerometer orientation changed: right-up    ← 横握
```

### 还需要重启会话

`mutter` 在会话启动时就查询一次"有没有加速度计"，那时这些标记还不存在（udev 规则是
登录之后加的），于是它没有接管旋转。**注销重新登录**（或重启）之后自动旋转才会生效。

## 自动旋转的最后一环：polkit 授权

补完 udev 标记与矩阵之后，姿态判定已经正确（`monitor-sensor` 能看到 normal 与
right-up 的切换），但屏幕仍然不转。日志里是这一行：

```
gnome-shell: Failed to release accelerometer:
  GDBus.Error:org.freedesktop.DBus.Error.AccessDenied: Not Authorized: Sensor claim not allowed
```

`iio-sensor-proxy` 的 claim 方法会走 polkit：

```c
polkit_authority_check_authorization_sync (auth, subject,
    "net.hadess.SensorProxy.claim-sensor", ...);
```

该 action 的策略是 `allow_active=yes`。问题在时序：`gnome-shell` 在会话启动的瞬间
就调用 `ClaimAccelerometer`，那时 logind 还没把会话标记为 active，polkit 拒绝，
mutter 就此放弃且**不再重试**。

解法是加一条 polkit 规则（`49-miro-sensor-claim.rules`，已放进 BSP 树）对这个
action 直接放行：

```javascript
polkit.addRule(function(action, subject) {
    if (action.id == "net.hadess.SensorProxy.claim-sensor") {
        return polkit.Result.YES;
    }
});
```

验证：`pkcheck --action-id net.hadess.SensorProxy.claim-sensor --process $$`
返回 `polkit\56result=yes`。

规则生效后必须**重新登录**，当前会话里的 mutter 已经放弃，不会重新尝试。

## 为什么"重新登录仍不生效"

polkit 规则放行之后重新登录，授权错误消失了，但屏幕依然不转。区别在于：这一次
**没有 claim 的日志**，说明 mutter 根本没去 claim。

原因是查询时序换了一头：`gnome-shell` 在会话启动时只查一次 `HasAccelerometer`。
`iio-sensor-proxy` 要等 `sensorspd` 把传感器逐个发布完才就绪，登录那一刻它可能
还没起来，`HasAccelerometer` 仍是 false，mutter 于是整个会话都不订阅姿态。

解法是让 `iio-sensor-proxy` 在登录之前就绪：启用它在 `multi-user.target` 启动，
并排在 `adsprpcd-sensorspd.service`（含等待脚本）之后（`20-boot.conf`）。

验证登录前它已就绪：

```
systemctl is-enabled iio-sensor-proxy   →  enabled
gdbus ... HasAccelerometer             →  (true,)
```

## 整条链的五个环节

| # | 症状 | 原因 | 修复 |
| --- | --- | --- | --- |
| 1 | 只有 `/dev/fastrpc-adsp-secure` | 设备树缺 `qcom,non-secure-domain` | 加该属性 |
| 2 | 配置读不出 | `super` 里的动态分区 | loop + 偏移，导入 odm/vendor/persist |
| 3 | `No accelerometer` | udev 缺 `ssc-accel` 标记 | `81-iio-sensor-proxy-ssc.rules` |
| 4 | 姿态判成 `bottom-up` | 面板 Y 轴与常规相反 | 矩阵 `-1,0,0; 0,-1,0; 0,0,1` |
| 5 | mutter 不订阅姿态 | polkit 在会话未 active 时拒绝 claim；且 iio 晚于登录就绪 | polkit 放行 + 开机自启 |

## 自动旋转的实现方式

polkit 与开机时序都修好之后，`monitor-sensor` 能看到 correct 的姿态变化，但屏幕
依然不转，且新会话里没有任何 claim 日志——gnome-shell 在本机就是不消费这个传感器。

于是改用一个自己的守护进程 `miro-rotate`（`linux/bsp/common/usr/local/sbin/`，
用户级 `graphical-session.target` 服务）做同一件事：

1. 启动时先 `ClaimAccelerometer()`。**这一步必不可少**：`iio-sensor-proxy` 只在
   传感器被 claim 之后才更新属性，否则 `AccelerometerOrientation` 会一直停在旧值。
2. 监听 `AccelerometerOrientation` 的变化，映射到 mutter 的 transform
   （normal=0、left-up=1、bottom-up=2、right-up=3）。
3. 通过 `org.gnome.Mutter.DisplayConfig.ApplyMonitorsConfig` 应用。

### 两个接口坑

本机 mutter 的 DisplayConfig 是新旧混合的：

```
GetCurrentState        → a(iiduba(ssss)a{sv})   逻辑监视器里是 (connector, vendor, product, serial)
ApplyMonitorsConfig    → a(iiduba(sssa{sv}))    要 (connector, mode_id, props)，且是 6 元组
```

所以要先把连接器换算成它当前的 mode id（从 monitors 列表里找 `is-current` 的那一项），
并且构造时**不要**带逻辑监视器末尾的 `a{sv}`（`GetCurrentState` 有，`Apply` 没有）。
缺这一步会报 `Tuple mismatches value's number of elements (iiduba(sss{sv}))`。

### 验证

```
miro-rotate 日志:
  claimed; start orientation normal (transform 0)
  orientation left-up -> transform 1
GetCurrentState → transform: [1]
```

`ApplyMonitorsConfig` 本身在这台机器上是可用的（手动强制 90° 立即生效），
所以旋转能力从来不是驱动的问题。
