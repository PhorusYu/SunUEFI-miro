# 相机硬件真相（2026-11-29，取自 Android 厂商日志）

在 Android 里打开相机，抓 `dmesg` 增量与 `/sys/class/regulator/*` 状态，得到厂商
驱动实际使用的传感器与电源。这份数据推翻了早期基于厂商设备树做的多处推断。

到 2026-11-29 收尾，miro 仍未出图：四颗传感器都没有主线驱动，主摄本体在 CCI1 的
`0x20` 上始终不应答，只读到模组 EEPROM 的 `0x54`。下面记的是已经确认的硬件事实、
据此排除过的方向，以及还没有拿到的时序。

## 传感器型号

| 位置 | 厂商驱动名 | 备注 |
| --- | --- | --- |
| 主摄（广角） | `miro_sunny_ovx8000_wide_i` | `sensor_id:0x5650` |
| **前摄** | `miro_sunny_ov20b40_front_i` | |
| 长焦 | `miro_ofilm_s5kjn5_bu24619_tele3x_i_ois`（日志里打印成 `miro_ofilm_s5kjn5_tele3x_i`） | 带 OIS |
| 超广角 | `miro_ofilm_s5kkd1_ultra_i` | |

主线内核没有 OVX8000、OV20B40、S5KJN5、S5KKD1 中任何一颗的驱动，自写之前先确认
这几颗的寄存器手册是否可得。

## 主摄（sensor0）的完整接线

取自厂商设备树 `qcom,cam-sensor0`：

```
cci-master      1                     ← 挂在 CCI1 上
csiphy        1
CAMIF_MCLK1   GPIO 90
CAM_RESET1    GPIO 6
cam_vana      camera_wide_avdd_ldo    2.8 V
cam_vio       pm_humu_l10              1.8 V
cam_vdig      pm_v8i_l1                1.104 V
cam_vaf       pm_humu_l7               1.8 V（VCM 马达）
```

`camera_wide_avdd_ldo` / `camera_tele_avdd_ldo` 是厂商自定义的 regulator-fixed：

```
camera_wide_avdd_ldo  regulator-fixed  2800000 µV  GPIO 127
camera_tele_avdd_ldo  regulator-fixed  2200000 µV  GPIO 129
```

## 打开相机时实际被拉起的电源

从 `regs.A` 与 `regs.B` 的差异：

```
camera_wide_avdd_ldo    enabled   2800000
camera_tele_avdd_ldo    enabled   2200000
pm8010m_l2              enabled   1056000
pm8010m_l4              enabled   1800000
pm8010m_l6              enabled   2800000
pm8010m_l7              enabled   3104000
pm_humu_l10             enabled   1800000
pm_humu_l11             enabled   1000000
pm_humu_l2 / l8         enabled   3104000
pmr_nalojr_l6           enabled   1776000
cam_cc_titan_top_gdsc   enabled
cam_cc_ofe_gdsc         enabled
cam_cc_ipe_0_gdsc       enabled
cam_cc_tfe_2_gdsc       enabled
```

关键对照：**`pm8010m_l1` 与 `l3` 是 disabled 的**——而 M2 阶段我们一直在使能
这两路（来自厂商设备树里 `cam-sensor1` 的 supply phandle），方向就错了。

## 我们缺什么

1. **PMH0101（厂商称 `pm_humu`）整颗缺失。** 板级 DTS 只有 pm8550(b)、
   pm8550ve(d/f/g/i)、pm8550vs(j)、pm8010(m)。主摄的 `cam_vio` 就在
   `pm_humu_l10` 上。这颗 PMIC 在树里有 `pmh0101.dtsi`（SPMI0 SID 1），
   但板级文件没引入，也没有对应的 `qcom,pmh0101-rpmh-regulators` 稳压器组。
2. **两个相机专用 LDO 缺失**：`camera_wide_avdd_ldo`（GPIO127）、
   `camera_tele_avdd_ldo`（GPIO129），都是 regulator-fixed。
3. **pm8010m 的电压配置与厂商不一致**：我们的板级 DTS 照 MTP 抄了
   l4 = 2.8 V、l7 = 2.96 V，厂商实际是 l4 = 1.8 V、l7 = 3.104 V，
   而 l1(1.104) / l3(2.8) 相机根本不用。

## 建议路线

这条路线后来被否掉了：`pm_humu` 就是 pm8550，不需要补 PMH0101（见下）；
前摄的 `cam_vana/vio` 落在 pm8010m l1/l3 也只是厂商设备树的 phandle，
Android 打开相机时这两路根本不使能。实际走的是先把主摄按厂商接线打通，
前摄留到主摄出图之后。

## 采数据的方法

在 Android（root）下运行脚本：先抓 `/sys/class/regulator/regulator.*` 的
name/state/microvolts 与 `dmesg`，再 `am start -a android.media.action.STILL_IMAGE_CAMERA`，
等待约 18 秒后重复抓取，最后 diff 两份快照。`/sys/kernel/debug/gpio` 在 Android 上
受 SELinux 限制读不到，但稳压器状态与内核日志已经足够定位。

## 更正：pm_humu 就是 pm8550

一度把 Android 的 `pm_humu_l10` 当成 PMH0101，理由是树里有 `pmh0101.dtsi`。实测否掉：

- `pmh0101.dtsi` 与 `pm8550.dtsi` **都占 SPMI SID 1**，同时引入会让后者节点被覆盖，
  表现为 `qcom,pm8550-gpio` 在新生成的 dtb 里整个消失。
- Android 的 `pm_humu_l10/l11/l12/l13` 电压分别是 1.8/1.0/1.8/3.0 V，
  与我们板级 `vreg_l10b/l11b/l12b/l13b` 完全对应。

因此 `pm_humu` 是厂商对 pm8550 的代号，主摄的三路电源我们本来就有：

```
cam_vana = camera_wide_avdd_ldo   2.8 V  GPIO127（新增 regulator-fixed）
cam_vio  = vreg_l10b_1p8          1.8 V
cam_vdig = vreg_l1i_1p104         1.104 V   ← 1.2 V 会整机复位，见下
```

`pmh0101.dtsi` 里 `&spmi_bus0` 的写法在本树里也不成立（本树用 `&spmi_bus`），
已一并修正；但这颗 PMIC 在 miro 上不应实例化。

## 按厂商接线重试的结果（2026-11-29 晚）

把主摄按厂商接线接好后，用逐路可控的探测模块分段使能，结果：

| 步骤 | 结果 |
| --- | --- |
| 加载时钟控制器 + 探测模块（不使能任何电源） | 正常，报告 vana=2800 vio=1800 vdig=1200 |
| `vana` = camera_wide_avdd_ldo（GPIO127，2.8 V） | **安全**，屏幕、网络、触摸都正常 |
| `vio` / `vdig`（pm8550 ldo10 1.8 V、pm8550ve ldo1 1.2 V） | **设备自行复位两次** |

两次复位都没有留下 pstore 记录，`journalctl -b -1` 的最后一行是 SSH 会话错误——
不是内核 panic，更像 PMIC 侧的保护性复位。

`regulator_summary` 显示这两路都没有消费者、状态 `unknown`，说明开机时它们本来
就是关的；强行打开触发了复位，因此**不能再靠盲试推进**。

### 下一步：拿时序，不是拿清单

已知的是"哪些轨被打开"，缺的是"按什么顺序、间隔多久、期间还动了哪些 GPIO"。
在 Android 下用 50 ms 粒度轮询 `/sys/class/regulator/*/state` 并记录状态翻转，
即可得到完整的上电序列，无需再在 Linux 里逐个试。采集脚本内容：

```sh
poll() { for r in /sys/class/regulator/regulator.*; do
    n=$(cat $r/name); case "$n" in camera_*|pm_humu_*|pm8010m_*|pmr_nalojr_*|*gdsc*) ;; *) continue;; esac
    echo "$n $(cat $r/state)"; done | sort; }
PREV=$(poll); am start -a android.media.action.STILL_IMAGE_CAMERA
while :; do CUR=$(poll); [ "$CUR" != "$PREV" ] && { echo "--- $(date +%H:%M:%S.%N)"; \
    diff <(echo "$PREV") <(echo "$CUR") | grep -E '^[<>]'; PREV="$CUR"; }; sleep 0.05; done
```

拿到时序后再回到 Linux 按同样顺序复现。

## M2：主摄上电齐了，I2C 上仍只有 EEPROM 应答（2026-11-29 深夜）

按厂商接线并修正电压后，主摄的电源、MCLK 与复位都能按预期拉起，但 CCI1 上应答的
仍然只有模组 EEPROM `0x54`，`0x20` 的 OVX8000 本体没有应答：

```
vana = camera_wide_avdd_ldo   2800 mV  (GPIO127)
vio  = vreg_l10b_1p8          1800 mV
vdig = pm8550ve ldo1          1104 mV   ← 厂商实测值，不能用 1.2 V
mclk = 24 MHz（cam_mclk1_default，GPIO90）
reset = GPIO6，可切电平
CCI1 上 0x54 有应答（另一条 master 整段为空；i2c 编号随探测顺序变化）
```

### 复位问题的真正原因

此前两次设备自行复位，都发生在把 `vdig` 拉到 **1.2 V** 时。厂商实测值是
**`pm_v8i_l1` = 1104000 µV**，把板级 DTS 里这一路（`vreg_l1i_1p2`，`1200000` µV，
见 `0241-EXTERNAL-arm64-dts-sm8750-piano.patch`）按厂商值改成 1104000 µV 后，单独
使能该轨完全正常，随后 vana / vio / mclk / reset 全开也稳定。补丁集里还没有这一步：
`0480-LOCAL-arm64-dts-qcom-sm8750-main-camera-wiring.patch` 的 `vdig-supply` 仍指向
`vreg_l1i_1p2`，节点里也还没有 `cam_vaf`。

电压差 96 mV 就够触发 PMIC 保护——**电源轨电压必须以厂商实测值为准，不能沿用
MTP 的模板数值**。

### 冷启动时序（Android，50 ms 粒度采集）

厂商打开相机时所有相关电源在**同一时刻**打开，没有先后约束：

```
+2.0 s  pm_humu_l8 / l10 / l11、pm8010m_l2 / l4 / l6 / l7
        camera_tele_avdd_ldo、camera_wide_avdd_ldo
        cam_cc_titan_top_gdsc、cam_cc_ipe_0_gdsc、cam_cc_ofe_gdsc
+2.2 s  cam_cc_tfe_2_gdsc、pm_humu_l2
```

`pm8010m_l1` 与 `l3` 全程未出现——它们是我们早期用错的两路。上面的稳压器快照同样没有
`pm_humu_l7`（后来的 `cam_vaf`），这一路的开关时机还没有采到。

### 待办

`0x54` 应答的器件身份与寄存器模型还没确认：`0x300A/0x300B` 读到 `0xff`，
`0x0100` 读到 `0x56`（与厂商日志 `sensor_id:0x5650` 的高字节吻合）。厂商 DT 里
`cam-sensor0` 没有 `reg` 属性，I2C 地址由 `camera.ko` 的 sensor_lib 决定，
因此只能靠探测确定。下一步需要确认寄存器宽度（8/16 位）与芯片 ID 寄存器位置，
再决定是否自写 OVX8000 驱动。

## 0x54 器件的分析结论

在主摄三路电源 + MCLK + 复位都就绪时，CCI1 上只有 **0x54** 应答，
且表现如下：

| 现象 | 观察 |
| --- | --- |
| 连续两次读 `0x00–0x0f` | **完全一致**（0x01 0x56 0x20 0x84 0x30 0x91 …），是稳定器件 |
| 16 位寻址读 `0x300A–0x300F` | 全部 `0xff`，说明不是 OV 常规 ID 区或寻址方式不对 |
| 16 位寻址读 `0x0100` 起 | 得到 `0x56 0x02 0x56 0x02 …` 交替，像 8 位地址被当作低字节 |
| 复位拉低／拉高 | **都不影响 0x54 的应答** |
| 厂商 DT 的地址表 | eeprom1=0x51、eeprom2=0x50、前摄=0x10、长焦=0x7a，**没有 0x54** |

推断：0x54 很可能是主摄模组的 **EEPROM**（不受传感器复位影响、8 位地址、数据静止），
真正的 OVX8000 还没有应答。

### 下一步要拿地址

厂商 DT 的 `cam-sensor0` 没有 `reg` 属性，I2C 地址在 `camera.ko` 的 sensor_lib 里。
要拿到它，需要从 `super` 分区（`/dev/sda33`）里解出 vendor 逻辑分区，
再在其中查相机配置：

- `/vendor/lib64/camera/*sensor*` 或 `sensor_lib*.so`
- `/vendor/etc/camera/` 下的 .xml 配置

本机已确认可用的读取方式：`super` 用 loop + 偏移读取（EROFS），不需要
device-mapper（内核里没有）。

## 地址曝光：厂商日志直接给出 slave_addr

从 Android 抓到的 dmesg 里，相机 probe 时每个传感器都打印了地址与芯片 ID：

```
miro_sunny_ovx8000_wide_i   slot:0  slave_addr:0x20  sensor_id:0x5650
miro_sunny_ov20b40_front_i  slot:1  slave_addr:0x20  sensor_id:0x2042
miro_ofilm_s5kjn5_tele3x_i  slot:3  slave_addr:0x5a  sensor_id:0x38e5
miro_ofilm_s5kkd1_ultra_i   slot:2  slave_addr:0x5a  sensor_id:0x4841
```

因此 Linux 侧探测过的 `0x54` 是模组 EEPROM（GT24P128F），主摄本体在 **0x20**；
0x54 不受复位影响也印证了它是 EEPROM。

## 还差一路电源：cam_vaf

厂商 `qcom,cam-sensor0` 的 `regulator-names` 是五项：

```
"cam_vio", "cam_vdig", "cam_clk", "cam_vana", "cam_vaf"
```

我们只做了 vio / vdig / vana / mclk 四项。`cam_vaf` 解析出来是
**`pm_humu_l7`**（即 pm8550 的 ldo7），是 VCM 马达那一路，从来没有上电过。

板级 DTS 里 ldo7 已经是 `vreg_l7b_1p8`（1.8 V），与厂商实测一致，不需要改电压，
接到探测节点上就行。早期按 MTP 模板猜的 2.8 V 是错的。

## 已试过的组合（0x20 均无应答）

| 组合 | 结果 |
| --- | --- |
| MCLK 先于电源 + 复位高 | 无 |
| MCLK 先于电源 + 复位低 | 无 |
| 电源先于 MCLK + 复位低 | 无 |
| 电源先于 MCLK + 复位高 | 无 |
| EEPROM 0x54（对照组） | 一直正常应答 |

四种时序组合都不行，加上 cam_vaf 缺失这个事实，下一步就是补上第四路电源再试。

## 补齐四路电源后的结果（2026-11-29 收尾）

按厂商 `regulator-names` 补齐第五项 `cam_vaf`（= `pm_humu_l7`，1.8 V，
板级已有 `vreg_l7b_1p8`，无需改电压），并核对了两个相机 LDO 的使能极性：
厂商 `gpio = <&tlmm 0x7f 0x00>` 的第三格 `0` 就是高有效，与
`0480-LOCAL-arm64-dts-qcom-sm8750-main-camera-wiring.patch` 里的 `GPIO_ACTIVE_HIGH`
加 `enable-active-high` 一致，这一项本来就没写反。

结果：

| 试验 | 结果 |
| --- | --- |
| 四路电源 + MCLK 19.2 MHz + 复位释放 | `0x20` 无应答 |
| 四路电源 + MCLK 24 MHz | 无应答 |
| 四路电源 + MCLK 26 MHz | 无应答 |
| 复位脉冲（高→低）后重试 | 无应答 |
| CCI1 master 1 / CCI2 两条总线 | 全空 |
| EEPROM `0x54`（对照组） | **始终正常应答** |

补丁里的 `miro-cam-probe` 节点目前只声明 vana／vio／vdig／mclk／reset，
`cam_vaf` 还没写进去。

EEPROM 走 `cam_vio`（1.8 V），传感器需要 `cam_vana`（2.8 V）——后者是我们唯一
无法验证是否真正加上的那一路（`camera_wide_avdd_ldo`，GPIO127）。EEPROM 一直正常
而传感器一直不应答，最合理的解释就是 VANA 实际没有输出电压。

## 剩下的可能原因（按可信度排序）

1. **`camera_wide_avdd_ldo` 的使能 GPIO 或极性仍然不对。** 厂商 `gpio` 第三格为 0，
   我们已按低有效改过一次；也可能这颗 LDO 并非经 tlmm 驱动，或宽角/长焦的
   GPIO 编号在 piano 上与 MTP 不同。
2. **还存在第六路电源。** 厂商 sensor_lib 的 power_setting 表可能包含 DT 里
   `regulator-names` 未覆盖的项。
3. **复位时序要求更严格**（例如复位必须在 MCLK 稳定 N ms 之后释放，且需要
   先拉低再拉高再拉低）。

要突破这一层，需要直接读厂商 `com.qti.sensor.miro_sunny_ovx8000_wide_i.so`
里的 power_setting 表（已从 vendor 分区抽出，位于 `/tmp/camlib/`），
或用万用表实测 GPIO127 与传感器 VANA 引脚的电平。
