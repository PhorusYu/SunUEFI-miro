# 自动亮度

自动亮度由 GNOME 电源管理器（GSD）自己算，不是独立服务。上游实现把亮度百分比
按 lux 线性缩放：照度从亮到暗时，同一个百分比会被压到很低，人眼感觉过暗。
仓库在 GSD 里加了一层可选策略，用来在照度变化时保留用户手动选定的亮度基准。

## 机制

补丁文件为 `linux/desktops/gnome/ambient-policy/gsd-ambient-profile.c`（配合
`.h` 和一份 profile ini）。启动时读 `/sys/firmware/devicetree/base/compatible`，
与 profile 文件的 `[Match] Compatible` 比对，命中才启用；否则完全走上游映射。

命中后按下面的顺序工作：

* 三条绝对 lux 门限：大幅增亮、变暗、小幅增亮各有一条曲线，并各自带独立去抖时间。
  照度要连续越过门限足够久，才更新“已接受照度”。这是绝对 lux 阈值，
  不是百分比回差表。
* 目标亮度：环境光档位与 nits 曲线逐点配对，段间线性插值得到 `N(lux)`。
  Android 侧的背光数组不会被直接当成 Linux 百分比。
* 相对亮度：用户在 `L0` lux 下手动选 `P0` 百分比后，后续目标为

  ```text
  P(lux) = clamp(P0 + K × ln(N(lux) / N(lux0)), 0, 100)
  ```

  `K` 由背光码值区间和每码电流比决定，随 profile 的
  `BrightnessPercentPerLogNit` 一起给出。这里算的是相对电流变化，
  不宣称 Linux 输出已校准到绝对 nit；内容相关背光、面板透射率和 HDR
  补偿都不包含在内。换背光芯片或改写码值含义时必须重算这个系数。
* 平滑：门限通过后沿用 GNOME 的 0.1 Hz 指数平滑；定时器补全没有后续传感器
  通知的过渡；相同整数目标不重复提交。
* 边界：手动调亮度立即重建基准；传感器释放或丢失时取消定时器并清除门限计时；
  显示关闭时不接受新的调光目标，但保留亮度基准和用户请求值。
  零百分比和零 lux 都能作为有限的基准，之后光线变亮仍能恢复。

## miro 上的现状

随 GSD 包安装的只有一份平板曲线 `piano.ini`
（`/usr/share/gnome-settings-daemon/ambient-profiles/piano.ini`），
它按 `xiaomi,piano` 匹配。miro 的板级设备树沿用平板文件，compatible 只有
`xiaomi,piano`、`qcom,sm8750`（`model` 仍报 Xiaomi Pad 8 Pro，见
`patches/linux/7.3/0241-EXTERNAL-arm64-dts-sm8750-piano.patch`），所以这份
profile 在设备树上会命中这台手机。

但它的三条门限、nits 曲线和 `K` 都来自平板那台机器的 HyperOS 显示配置与
外部背光芯片的指数映射（`BL_CFG1` 那种码值→电流关系）。miro 的背光走面板侧
DBV 码值通路（0–4095，线性写入），不是同一个芯片接口，所以：

* 这些数值不能当 miro 的自动亮度结论，也不应拿来对照“和原厂一致”。
* miro 目前可用的部分是 GNOME 的原生开关与上游相对映射；
* miro 专用曲线需要实测面板 DBV 码值范围与真实照度—亮度关系后另写一份
  profile；发布用的板级设备树目前只报 `xiaomi,piano`，要与平板曲线区分开，
  得先给这台手机一个独立的 compatible。

传感器一侧已经就绪：`iio-sensor-proxy` 通过 libssc 暴露环境光，
`monitor-sensor` 能看到 `Has ambient light sensor`，GNOME 设置的电源页因此
会显示自动亮度开关。

## 桌面与构建接入

保留 Shell 的用户亮度偏移，由 GSD 输出相对自动亮度目标；同一系列还含
[启动时锁屏状态同步](power-button.md#默认设置)。Debian 包的版本在上游源码
版本后追加 `+sunuefi1`。

`./build.sh gsd` 从目标 sid 的签名 APT 索引选择并校验源码，在隔离的 ARM64
builder 中沿原 `debian/rules` 构建。`build/gsd/runtime` 提供 daemon／common 两包，
`SOURCE.json` 记录源码、目标 ABI、补丁和软件包摘要。构建命令见
[策略打包说明](../../../linux/desktops/gnome/ambient-policy/README.md)。

## 标准设置界面

GNOME 设置的电源页面使用原生自动亮度开关。它要求 SensorProxy 的
`HasAmbientLight=true`，并且 GSD 提供可控制的屏幕亮度；`ambient-enabled`
控制启用状态。没有强制显示硬件能力，也没有增加第二个设置入口。
