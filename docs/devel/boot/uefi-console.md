# UEFI 设置页面

SimpleInit 提供面向触摸的图形菜单；TianoCore 设置页面使用 UEFI 文本控制台。
miro 的内屏是 1440×3200 竖屏（面板 `xiaomi,miro-o11u`，`o11u_42_02_0a_dsc_cmd`），
GOP（UEFI 的图形输出协议）帧缓冲同样是 1440×3200。默认 8×19 字形的 80×25 页面在竖屏上只占上部一块区域。

## 控制台缩放

产品构建只为 GraphicsConsole 的字符绘制增加两倍缩放。该驱动内部使用 720×1600 的
逻辑画布，把文本块放大到物理屏幕；公开 GOP 的模式和帧缓冲仍是 1440×3200，
SimpleInit、截图和操作系统使用原来的接口，不切换物理显示模式。
80×25 字符区放大后约为 1280×950，横向接近满宽、纵向只占上部。

倍率按实际 GOP 模式选择：1440×3200 用两倍，3200×2136 用四倍。后者是上游平板
横屏布局的模式，miro 不会产生，保留在同一份驱动里只为共用源码。
启动日志 `PIANO_CONSOLE_SCALE` 记录倍率、物理尺寸和逻辑尺寸。

设置页在 PCD 里仍带着上游的 3200×2136 默认值
（`PcdSetupVideoHorizontalResolution`／`PcdSetupVideoVerticalResolution`），
而 miro 的 GOP 只有 1440×3200；设置页最终选用的模式需要在 miro 上核对。

## 中文界面

构建工作副本中的 HII 字符串加入 `zh-CN`，常用设置页面默认中文，
技术设备名和未翻译的文字仍用英文。中文来自 Noto Sans CJK SC 的 16×19
宽字符位图，通过标准 HII 字体包注册；构建记录源字体和生成文件摘要。
没有修改固定的上游检出目录。

实体按键通过标准 `SimpleTextIn` 协议接入。按键设备同时安装
`ConsoleInDevice` 标记，让标准控制台汇聚驱动能够找到它。进入设置页时，
音量键映射上下移动，短按电源映射回车，同时按音量两键映射返回。
菜单里的“固件设置”一项也直接进入同一页面，不需要外接键盘。

源码位置：

* `uefi/components/product-support/Library/ConsoleScale/`：缩放和中文翻译。
* `tools/prepare_product_console.py`、`tools/prepare_product_ui.py`：在构建副本生成字形并接入 GraphicsConsole。
* `tools/prepare_gui_profile.py`：默认语言与设置页构建项。
* `uefi/core/PianoKeys.c`：标准按键设备与映射。

合体 BOOT 的实机检查确认菜单可见、可用音量键移动与电源键确认，常用菜单为中文。
菜单、设置和 Shell 切换时保留同一个 Fastboot 服务。
Shell 的第一次 bulk IN 响应可能停滞，重新连接行为还没修好。

SimpleInit 的键盘和触屏读取器始终注册，即使启动时尚无该设备。
每次读取先枚举标准协议，删除已经拔出的句柄；在 `TPL_CALLBACK` 内重新查找
协议并读取，防止 USB 拔出在查询和调用之间释放接口。不再留下指向已退出
SimpleInit 的协议安装通知。USB 键盘沿用 UsbKbDxe，固件设置和 Shell 沿用
标准控制台，不另外接入 HID。

键盘优先读取 `SimpleTextInEx`，没有该协议时读取 `SimpleTextIn`。Tab 和
Shift+Tab 切换焦点，方向键在编辑状态保留各自方向，Home、End、Delete
传给控件；每个键后向 LVGL 发送一次释放，连续相同按键不会合并。音量键
仍可代替左右调节，电源键确认；输入框编辑时空格保留为空格。
接 OTG 键盘时，右 Ctrl 加 `1` 到 `0`、`-`、`=` 输出 F1 到 F12，因此
右 Ctrl + `=` 是 F12，可以进入固件设置。

上游平板键盘套的 MCU 通路（`uefi/components/pogo-product/`、
`uefi/core/PianoPogoReport.c`）作为共用源码保留。miro 没有这类配件，
本文不再展开；没有键盘套时该通路不发布输入设备，实体音量键和电源键照常可用。

## 触屏

miro 的触控芯片是 FocalTech FT3683，挂在 `spi@a88000`（`focaltech_ts@0`）上。
固件用 TLMM GPIO 位操作 SPI 读点，坐标就是 1440×3200 竖屏，以标准
`AbsolutePointer` 发布，SimpleInit 直接用它点按，不需要绝对坐标以外的换算。

* 引脚：MISO 40、MOSI 41、CLK 42、CS 43；AVDD 114、RESET 161、IRQ 162。
* 每次从寄存器 `0x01` 读 14 字节；`mode 0` 与 `mode 2` 两种上报格式，
  高 2 位事件字段区分按下、移动和抬起，单点上报，抬起保留最后坐标。
* 原始坐标先夹到 1439×3199，再换算成 `AbsolutePointer` 的 0..65535 量程。
* IRQ 读 GPIO162 的边沿状态，置位时清掉再读；没有边沿也逐次轮询，
  菜单推进期间不依赖中断。
* 退出时按启动前保存的 mux、输出方向、AVDD、复位和 IRQ 配置恢复，
  不向触控芯片发送关机命令；Linux 的 `focaltech-ft3683-spi` 探测会重新初始化。
* 日志 `SUNUEFI_MIRO_TOUCH` 汇总状态、芯片 ID、帧数、事件数、坏帧和传输次数，
  `SUNUEFI_MIRO_TOUCH_ID` 记录读到的芯片 ID。

现有记录里还没有 miro 上的点按实测。判读方式是点按菜单后在 ramlog 里看
`frames`／`events` 是否增长、`bad` 是否稳定；`bad` 持续增长说明读帧失败，
而不是坐标换算问题。

上游平板的 NT36532 触控固件下载与 GPI DMA 通路
（`uefi/components/touch-product/`、`vendor/firmware/piano-touch/`）仍在源码中
供追溯，miro 构建不使用这条通路。触控笔与压感不在 miro 的支持范围内。

## 启动项

SimpleInit 默认旋转 0°，直接使用 GOP 的 1440×3200 竖屏画布，与触屏坐标一致。
界面旋转由 SimpleInit/LVGL 处理，物理显示模式保持原样。

产品驻留核心在 BDS 的控制台初始化完成后启动，先恢复变量和安装安全退出协议。
普通自动启动先消费 `BootNext`，再按 `BootOrder` 读取 `Boot####` 的设备路径。
如果 `BootNext` 的长度不符合 UEFI 规范，忽略它并沿用 `BootOrder`。
如果一次性请求来自无法写入的变量快照，固件保留该请求并沿用 `BootOrder`，
避免每次重启都执行同一个一次性启动项；仍可手动选择该项。
如果保存时才遇到空间用尽或写保护，固件也沿用 `BootOrder`。跳转到内核前冻结变量写入，
并继续核验文件系统已卸载、存储和 DMA 已退出。底层存储故障仍会阻止跳转。
从 SimpleInit 选“启动 Linux”时，沿用系统启动顺序，但跳过 SimpleInit 自身，
也不消费为下次开机设置的 `BootNext`。没有指定文件的设备启动项由上游库尝试标准后备文件，
不绑定某个加载器名称或分区标签。产品安装的 systemd-boot 继续发现
`EFI/Linux/` 中的版本化 UKI。不使用 Android 格式的 Linux `boot.img`
或固件内的 Linux 替代项。通用启动管理的剩余工作见[开发清单](../release.md#标准-uefi-启动与存储)。具体内存与退出身份见
[UEFI 核心](../uefi-core.md#esp-启动文件与系统交接)。

普通非易失变量通过下文的文件后端保存。
UKI 内含内核、initramfs、DTB 和参数，systemd-stub 调用 Linux EFI stub；
固件提供完整内存描述、设备树修正与安全退出。

## 内置菜单与自动保存

[`config/simpleinit.static.uefi.cfg`](../../../config/simpleinit.static.uefi.cfg)
原样内置在 SimpleInit 的 rootfs 中，先作为静态配置加载，再加载
`persist/sunuefi/simpleinit.uefi.cfg` 中的用户设置。首次使用不需要复制
任何文件：目录由固件创建，修改后的设置由 SimpleInit 自动保存。
静态配置里的默认值不会整份复制到用户文件。

默认中文、旋转 0°（竖屏）、DPI 600，开启动画；菜单显示后无操作五秒自动启动，
按键、触摸或滚动取消自动启动。“启动 Linux”排在
第一项并默认选中；Windows 沿用扫描 `EFI/Microsoft/Boot/bootmgfw.efi`
的方式发现。菜单保留从文件启动、固件设置、UEFI Shell、文件管理器和
通用工具。菜单内的 Linux、设置、Shell 与重启动作交给同一个驻留核心处理，
不会为每个页面重新创建 USB 或存储服务。

菜单顺序使用 `boot.configs.<入口>.order` 整数。
`tools/prepare_simpleinit.py` 负责配置与保存路径，
`tools/prepare_product_ui.py` 负责动作分发和上游 EFI 文件扫描适配。
文件系统 URL 使用完整设备路径，查找对应 SimpleFileSystem，不把父磁盘
误当成分区文件系统。

## persist 中的 UEFI 变量

SimpleInit 设置与 UEFI 变量分开保存：

```text
persist/sunuefi/
├── simpleinit.uefi.cfg
├── nvram-a.bin
└── nvram-b.bin
```

变量文件包含普通非易失变量的名字、GUID、属性和数据。写入使用递增序号、
CRC32 和两个交替副本；刷新后独立读回比较，再使用新的序号。启动时选择
完整且序号最大的副本，通过标准 `SetVariable()` 恢复，不替换已经初始化
的变量缓存。跳转到内核前完成保存并禁止新的非易失变量修改。退出 Boot
Services 后不再访问 UFS，NV 写入返回不支持；带认证属性的 Secure Boot
变量不通过这个普通文件后端持久化。

ext4 驱动用固定的 lwext4 源码读取变量文件、`persist/bluetooth/.bt_nv.bin`
和 `persist/time/ats_2`。只允许创建项目目录并写入两个变量文件，写入还会更新
必要的 ext4 元数据。发现卷需要恢复时只读挂载，变量修改留在内存中，日志由
Android 恢复。ext4 驱动在产品核心内部访问 UFS，UEFI 应用只能经文件接口写入
变量快照。标准 Block I/O 和 Fastboot 不提供原厂 `persist` 的原始写入。
文件系统先停止日志、卸载并同步，再停止 USB、UFS、SMMU 和时钟。
存在未关闭文件或无法确认 DMA 已停止时拒绝跳转到内核，不强行释放。

lwext4 的固定来源在 [`config/uefi-ext4.json`](../../../config/uefi-ext4.json)，
不编译分区或格式化工具。完整原始 `persist` 备份在
[`vendor/piano/backups/`](../../../vendor/piano/backups/)，不参与固件构建。

实现位于 `uefi/components/ext4/` 和 `uefi/components/nv/`，由
`tools/firmware/prepare_ext4.py`、`tools/prepare_nv_runtime_guard.py` 接入构建。
实机已完成保存、重启恢复和启动现有 Linux；退出后只读导出的分区副本通过
`e2fsck -fn`，两个变量副本的 CRC32 均一致。

上游 `SecureBootHandlerLib` 的文件系统扫描曾遗漏关闭根目录，导致 ext4
拒绝卸载。修正在 `patches/firmware/series.json` 中登记的补丁里：每个扫描
句柄都配对关闭，通知缓冲只释放一次，不绕过文件系统的打开文件检查。

## 电源动作与退出

“电源与重启”提供关机、普通重启、Recovery、Bootloader 和 EDL（9008）。
动作先在菜单中登记。界面退出后，驻留核心保存设置、关闭文件系统，并完成存储、
输入、USB 和显示资源的安全退出。`ExitBootServices` 成功后才调用 `ResetSystem`。
Shell 的 `reset` 和 `drvcfg` 发出的重启请求也交给驻留核心。固件拒绝在交接前直接调用
`ResetSystem` 的请求，退出启动服务后的系统重启继续使用标准接口。

Recovery／Bootloader 使用原厂设备树的 PMK8550 SDAM 重启原因字段；
EDL 使用 TCSR／SCM 下载模式，代码位于 `uefi/components/reset/`。
普通重启已完成实机检查；Recovery、Bootloader 和关机尚未执行实机检查，
EDL 未在设备上执行。

启动和退出失败时，屏幕说明失败步骤及返回 Android 的方法，状态码作为
补充。USB 和固件服务仍正常时，错误页单独处理 Fastboot 的状态、日志和截图，
错误页只执行诊断。资源仍可安全退出时，Fastboot 也可请求重启，驻留核心在发送
`OKAY` 后按正常重启流程退出。检测到未能安全退出的资源时，固件保留可能
仍在使用的 DMA 缓冲区。USB 已关闭或其状态无法确认时保持断开。
软件重启无法完成时长按电源，在早期选择器按音量上选 Android。

USB 初始化与 Linux 加载结果会保存在固件内存中，并在菜单运行时每五秒输出摘要，
避免早期日志被 UFS 文件读取记录覆盖。摘要只重发已保存的状态，不重新访问 USB
寄存器。读取失败时可区分 ESP 文件读取、镜像解析和后续启动交接阶段。

## 中文默认语言与 FAT 挂载

固定 Mu_Basecore 的 `FatPkg/EnhancedFatDxe/UnicodeCollation.c` 在启动驱动前
使用 `PlatformLang` 与模块的默认语言匹配 UnicodeCollation2。
固件提供的 EnglishDxe 只声明 `en`，全局默认 `zh-CN` 时两种语言均无法匹配，
FAT 驱动返回 Unsupported，不发布 SimpleFileSystem。

产品 DSC 只为 `Fat.inf` 设置 `PcdUefiVariableDefaultPlatformLang="en-US"`，
提供文件名比较服务的回退语言；中文界面与全局 `PlatformLang` 保持不变。
菜单已通过此回退挂载 ESP 并启动现有 Linux。

## USB 复位与供电

正常 BOOT 进入 UEFI 时，ABL（原厂二级引导程序）已经关闭 PHY，DWC31 2.00a 的 `DCTL.CSFTRST` 持续置位，200 ms 后超时；只开控制器时钟或清除 SUSPHY／ENBLSLPM 不能恢复。

`PianoUsbPhy.c` 按同机 `mu_wide_platforms` 的 UsbConfigDxe 和原厂 XBL 表初始化 M31／QMP PHY，并通过原厂 RPMh 协议申请 `ldod2`、`ldog3`、`ldof1`、`ldob5`、`ldob15` 供电。中继器原先虽有使能位，但 `FD08=00`，缺少供电；补齐后正常 BOOT 可枚举，`CSFTRST` 在 20 ms 内完成。

PHY 是 8 位寄存器，32 位读取会复制字节，例如写入 `1` 返回 `0x01010101`。退出时按有效位校验，不能把这种正常读回误报为失败。设备核心先停止 DMA、释放缓冲并撤销 SMMU，再停 PHY、恢复 RPMh 原投票和归还时钟；任何一步无法确认完成仍拒绝跳转。

合体 BOOT 已完成身份、日志、1440×3200 截图读取和 Fastboot 普通重启，
重启后重新枚举并启动原有 Linux。Linux 保留日志记录 PHY 停止、15 项供电
恢复及 UFS／USB 资源退出成功。

正常文件读取不再逐块写入默认 RAM 日志：`BLOCKIO_READ` 的成功提交、完成和
协议内容改为 `DEBUG_VERBOSE`，需要逐次 DMA 记录时可在调试构建中开启。
分配、映射、退出和错误记录继续保留，失败请求与响应仍会输出。
这样可以避免读取 Linux 文件时覆盖前面的 USB 初始化现场。

## USB 主机

在 SimpleInit、固件设置或 Shell 里插上 OTG 转接头连接的键盘、鼠标、Hub 或
U 盘，固件把手机的 USB 口从设备模式切换为主机模式，拔下后切回 UEFI
Fastboot。实现已编译进产品镜像，尚未在手机上验证。

角色由 PMIC 的 Type-C 状态决定。固件通过 SPMI 只读通道读取 PMIH010X
充电模块的 Type-C 寄存器，布局取自本机原厂 UEFI 的 PmicDxe：类型 `0x02`、
子类型 `0x7f`/`0xa8`/`0xba` 的充电外设之后 `+0x600` 是 Type-C 块，`+0x08`
的 Rd 位表示接入的是 USB 设备，`+0x0B` 的位 0、位 1 是接入和插头方向。
只有 PMIC 型号为 `0x47` 或 `0x56` 时才这样读取，其他型号保持设备模式。
连续两次、相隔 250 ms 读到“接入 USB 设备”才切到主机，切回时同样需要两次。
切换只在界面通过 `WaitForEvent` 等待输入时进行；开机倒计时和读取启动文件
不经过这个等待，不会切换，Shell 命令只有在等待按键时才可能切换。PMIC 同时
报告对方的 Rp（电脑或充电器在供电）时，始终保持设备模式。

切到主机时，常驻 USB 服务先按原有流程停止 Fastboot，释放 9 个 DMA 缓冲区并
确认控制器停下；时钟、PHY 和 USB0 的 SMMU 页表继续由同一个 USB 服务持有。
随后按原厂 UsbConfigDxe 的 `Usb30InitHost` 写 DWC3 全局寄存器（另按 Linux
对本机设备树的处理设置 `GCTL.DSBLCLKGTNG` 和 `GUCTL.HSTINAUTORETRY`），把 xHCI
寄存器窗口（`0x0A600000` 起 32 KiB）通过 `PianoUsbHostPci` 交给标准
XhciDxe，再由 UsbBus、UsbKb、UsbMouse、UsbMassStorage 接管设备。DMA 只经过
USB0 的 SMMU 页表：XhciDxe 的环和上下文放在改成非缓存（`EFI_MEMORY_WC`）的
页上，数据传输经由每次主机会话只映射一次的 1 MiB 中转区复制，并显式维护缓存。

U 盘在 UEFI 里只读。固件补丁让 UsbMassStorageDxe 的 `WriteBlocks` 直接返回
写保护，并把介质报告为只读，不会向 U 盘发送 WRITE 命令。

固件尚未控制 VBUS 或 Type-C 端口模式。原厂 PmicDxe 的 VBUS 开关函数为空；
实机进入 UEFI 时 Type-C `+0x44` 为 `0x02`（只受电），仅检测 Rd 不能补齐
普通 OTG 设备的供电和角色切换。Linux 则通过 ADSP 的 PMIC GLINK／UCSI 和
MCA 控制充电及 OTG 通路，不能直接用旧版 PMIC 的升压寄存器布局替代。
每次 Type-C 状态变化时，`SUNUEFI_USB_TYPEC_POWER` 记录 DCDC 和 USBIN
的只读状态，`SUNUEFI_USB_TYPEC_MODE` 记录端口模式。外设供电及枚举仍未验证。

不做 USB PD 协商，也不交换数据角色：带电源的 USB-C 扩展坞给手机供电时，
手机是受电方和设备，扩展坞上的设备不会出现。同一次启动中翻转插头时，
在等待输入的过程中连续两次确认新方向，待原连接的传输和 DMA 停稳后再切换
QMP PHY 高速通道。新方向配置失败时，恢复原通道后允许 USB 2 连接，
下一次拔插再重试。实际速度以重新枚举后的主机或设备报告为准。

从内部存储启动时，USB 服务在加载引导文件之前退出主机模式。还有文件或驱动占用
U 盘时，固件返回菜单并提示拔下设备后重试。从 U 盘启动时，主机会话保持到引导程序
完成文件读取并调用 `ExitBootServices`。程序在跳转前返回时，恢复 Type-C 角色检测。

退出主机模式时，先断开 XhciDxe 及其上层驱动，确认 PCI I/O 层没有剩余映射和分配，
停止并复位 xHCI，撤销中转区映射，再恢复 DWC3 寄存器。跳转到内核时还会关闭 SMMU、
PHY 和时钟。无法确认 DMA 已停下时，固件保留资源并拒绝跳转。

日志里 `SUNUEFI_USB_TYPEC`、`SUNUEFI_USB_ROLE`、`SUNUEFI_USB_HOST_*` 记录
检测结果、切换过程和 xHCI 能力寄存器。主机模式下 UEFI Fastboot 不在线，
拔下 USB 设备、接回电脑后用 `fastboot -s SunUEFI-piano oem ramlog` 取回。

源码位置：

* `uefi/components/usb-host/PianoUsbTypec.c`：Type-C 状态读取。
* `uefi/components/usb-host/PianoUsbHost.c`：主机模式寄存器、DMA 和退出。
* `uefi/core/PianoUsbController.c`：设备与主机角色切换。
* `uefi/core/PianoUsbHostPci.c`：PCI I/O 层，控制器运行中释放的共享缓冲区保留到 xHCI 停下后再释放。
* `patches/firmware/mu-basecore/cfb9372/`：U 盘只读。
