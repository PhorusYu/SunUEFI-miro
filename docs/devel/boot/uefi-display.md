# UEFI 物理白屏对照

合体 BOOT 进入 UEFI 的白屏已定位在原厂 ClockDxe 的启动阶段：延后 CESTA/media 和
DCD 启动初始化后，实机可以显示并操作 SimpleInit 菜单。下面保留定位方法与改动范围。
定位过程的物理观察来自上游平板（Project-SunUEFI）：该设备抽出的原厂 `ClockDxe.efi`
与仓库固定的 miro 副本是同一份二进制（`vendor/miro/` 与 `vendor/piano/` 记录的
SHA256 都是下文给出的值），所以修正是按字节派生，miro 的产品构建使用同一份派生结果。

miro 的帧缓冲沿用 ABL 留下的扫描缓冲：基址 `0xFC800000`、1440×3200、BGRA、
没有行填充，与 `miroPkg` 的 GOP PCD 和早选择页绘制代码一致。
产品核心不替换 GOP，也不关闭 UFS、USB。

## 物理检查点

对照使用同一产品核心，不关闭 UFS、USB 或替换 GOP。显式启用诊断时，通过启动日志所用的同一个 GOP 绘制彩色背景和阶段名称，每个检查点保留三秒：

| 阶段 | 背景 | 作用 |
| --- | --- | --- |
| BEFORE DRIVERS / BEFORE CLOCK | 蓝 | 原厂驱动基础层、ClockDxe 启动前 |
| AFTER CLOCK | 绿 | ClockDxe 返回后 |
| AFTER DRIVERS | 橙 | 基础层全部返回后 |
| AFTER UFS | 紫 | 存储初始化后 |
| BEFORE SIMPLEINIT | 青蓝 | 调用菜单前 |

每次绘制记录 `PIANO_DISPLAY_CHECKPOINT`，包括阶段、GOP 地址、帧缓冲地址、模式和返回状态。绘制成功仅证明 GOP 接受操作，是否扫描到屏幕仍需观察物理面板。

```sh
SUNUEFI_DISPLAY_DIAGNOSTIC=1 ./build.sh uefi
```

该开关默认关闭，构建清单记录 `display_diagnostic` 与编译标志。普通构建不增加色块或等待，也不改变功能集合。测试选择菜单路线 `target=1`，不自动启动 Linux；原厂 Android 直通和 Recovery 行为保留。

如果色块在进入 SimpleInit 前消失，先定位最后可见的驱动阶段；如果所有检查点均可见、菜单接管才消失，再针对 SimpleInit 的 GOP 选择、模式和刷新路径做对照。RAM 截图不能代替物理屏幕结果。

## 修复为什么是这一处

原厂 `ClockDxe.efi` 的 `0xc540` 初始化先调用 `0xc420` 申请每个 CESTA
实例的临时时钟，再检查 `+0xd8` 的自动初始化标志。只关掉显示实例的
自动初始化标志时，驱动仍会通过正常 EnableClock 路径申请四个显示时钟
（`gcc_disp_ahb_clk`、non-GDSC AHB、RSCC AHB／VSYNC），涉及父时钟与供电状态，
物理屏幕仍停在 `BEFORE CLOCK`：延后这四个申请不足以修复显示。
把整段启动初始化调用跳过后菜单才正常显示，所以派生改的是这一条 `BL`，
不是逐个资源开关。

检查点结果保存在产品内存中，由现有 GUI pump 周期性重发，避免被 UFS
日志覆盖；默认非诊断构建没有这一输出。

## ClockDxe 内部对照

`SUNUEFI_DISPLAY_DIAGNOSTIC=2` 在模块初始化、核心初始化、供电资源注册、
显示模块地址整理、显示源注册、CESTA 和 CPU 初始化的八个固定调用点前后绘制检查点。
显示模块的两个调用点只观察 display 模块，其他模块原样调用，不增加等待。

诊断在 LoadImage 前修改拥有的临时文件缓冲：使用原件中已确认的零填充可执行空间
放置转接指令，检查每个原始 BL 目标以及重定位条目，将调用转到产品中的包装函数。
包装函数原样转发八个整数参数、调用原始目标，并原样返回结果。
它不修改采集文件、不写正在运行的驱动代码、不更换时钟协议，也不直接操作硬件寄存器。
载入后使用 LoadedImage 提供的基址定位原调用，构建清单记录 `clock_init_trace`。

这种插桩会延长初始化时间，只用于定位；`SUNUEFI_DISPLAY_DIAGNOSTIC=0` 的默认
发布构建完全不包含这些转接或停顿。实机结果仍以最后可见检查点和保留日志交叉判断。

诊断画面带大号两位编号与大字阶段名，预览帧缓冲按 1440×3200 生成。
每个阶段额外只读采样已验证的 GCC `0x127004` 与 `0x127008`，各读两次并
检查稳定性，将状态和 AHB／AXI 值一起重发。不会借此读取尚未证明供电访问条件的
DISPCC 或 DPU，也不修改时钟寄存器。

用大号编号对照时，推进停在 `14 BEFORE CESTA`。仅延后 CESTA/media
启动调用后，后续 CPU 阶段可见，但菜单仍黑屏且背光亮着；再延后 DCD
启动依赖块后，SimpleInit 菜单显示并能操作。因此白屏出现在原厂时钟初始化阶段，
早于 SimpleInit；不是菜单绘图自身导致。尚未定位到初始化块中某个单独的
PLL 或寄存器操作。这些阶段编号来自上面那份原件上的对照；miro 只沿用
派生结果，没有单独重做逐阶段对照。

## 修复与构建

正式构建通过 `tools/piano_inherited_clock.py` 在工作副本派生 ClockDxe：

* RVA `0xc784`：将启动时调用 `0xc540` 的 `BL` 改为 `MOV w0,#0`，延后整个
  CESTA/media 自动初始化过程。
* RVA `0x3ead0`：DCD 启动依赖开关从 1 改为 0。

相对固定原件总计改变五字节，派生 SHA256 为
`abb63e6cc5d96dc2c3256f5a09ba0a30216150fa7aea595743d84ef067686f60`。
保留 CPU/SCMI 初始化、时钟协议回调、资源描述和后续显式申请接口。
没有关闭 UFS/USB，也没有加入猜测的显示寄存器写入；安全退出规则保留。

派生工具的输入固定为原厂 `ClockDxe.efi`，SHA256 为
`f9e85aa758932b4366c55ec83b58e0176f58fba2944cc2fdd34875a46fdb769e`，
来自仓库固定的原厂固件采集（`vendor/miro/manifest.json` 的 `native/ClockDxe.efi`）。
pin 不符、启动调用上下文变化或自动初始化指令
被替换时，派生直接拒绝，不会生成来路不明的驱动副本。

## 仍未解决

菜单显示成功不代表 USB 已修复：冷启动在进入设置页面之前没有枚举 UEFI USB
设备，仍需单独定位。物理检查点的可见性只能目视确认，RAM 截图与软件绘制
成功都不能代替它；本文不引用其他机型的检查点记录。
