# 运行检查


本地通过 `./build.sh check` 运行主机端检查，不需要连接手机。涉及写入和硬件交互的改动，还需要在实际手机上验证。

## 主机检查

日常改动只需 Python 3，不触碰设备：

```sh
./build.sh check
```

这条命令检查产品配置、日志大小上限、用模拟 ADB 收集 RAM 日志的流程、构建产物是否过期、DMA 日志、USB 诊断读取，以及测试脚本本身。输出里每个测试文件单独显示结果和跳过数。`portable` 组出现跳过按失败处理。

需要查看范围或运行完整 Python 单元测试时：

```sh
# 只查看测试文件列表，不运行
./build.sh check --list
./build.sh check --group python-all --list

# 运行 tests/unit/ 下的全部 Python 测试
./build.sh check --group python-all
```

`python-all` 运行 `tests/unit/test_*.py` 中的全部测试，默认每文件 120 秒超时。部分测试依赖上游头文件、C 编译器或特定输入文件，条件不足时会跳过或报错，输出里会说明原因。加 `--no-skips` 后，有测试跳过或指定的 `--pattern` 没匹配到文件，都按失败处理。

`./build.sh check --group ci --list` 列出 CI 运行的主机检查，包括无需私有样本的原生 Shell 测试。
需要本地固件、工具链或采集样本的其他检查按测试脚本的说明单独运行。

## 设备验证

声称某个功能在设备上可用，需要说明：

* 运行的镜像版本或提交号；
* 启动方式（合体 BOOT、`fastboot boot` 临时启动、或从已安装系统启动）；
* 实际现象，例如屏幕显示了什么、按键和触屏是否有响应、能否正常回到 Android。

主机检查只能证明解析和模拟逻辑正确，编译通过或协议已注册不代表硬件功能可用。

### 标准 rootfs 的硬件验收

这一节是把硬件结论从项目专用组件剥出来用的标准：使用匹配内核、设备树和标准固件
目录，安装发行版自带的 libinput、PipeWire、BlueZ 和 V4L2 工具，不先安装项目专用
服务再把结果算作标准组件支持。在运行中的旧系统临时执行新程序，只能证明该程序对应
的检查。

目前只有 Debian sid + GNOME 在 miro 上验证过；`debian-kde`、`debian-denial`、
`nyarch-gnome`、`arch-denial`、`steamos` 只是 CI 的构建目标，没有在 miro 上验证，
不随发布提供，因此下表的结论只对 Debian sid + GNOME 成立。用完整产品镜像首次启动
来验证“下载 → 安装 → 首次开机”这条流程也还没有做：项目尚未发布版本，安装器
`tools/install_piano.py` 按 `ro.product.device == 'piano'` 校验，在 miro 上被拒绝。

| 链路 | 检查与操作 | 必须满足的结果 |
| --- | --- | --- |
| 显示与触控 | `libinput list-devices`、`libinput debug-events`；切换刷新率与分辨率，按电源键熄屏三秒再亮屏，十指同时按下并逐指抬起，检查边缘坐标和自动旋转 | 面板按 120 Hz 出图，十指各自独立上报、无鬼点；唤醒后回到原画面，无花屏、无内核显示报错 |
| 音频 | `pactl info`、`wpctl status`、`speaker-test -c2`、`arecord -f S16_LE -c2`；外放左右声道、双麦录音、USB-C 耳机插拔 | UCM2 自动选中 TFA9865 双扬声器和 WCD9395 麦克风，左右声道可分辨，录音两路都有数据，插拔耳机后切换不重启会话 |
| 相机 | `cam -l`、`v4l2-compliance`；主摄、前摄、长焦、超广角逐模式拍照与录像，检查曝光、增益和恢复 | libcamera 直接配置 TFE，IPA 使用硬件统计，实际曝光和增益按帧生效；标准路径不依赖 loopback、控制 socket 或软件 ISP。当前四颗传感器都不在 I2C 上应答，主摄 OVX8000 从未出图，这一行等出图后再执行，缺项见[相机接口](hardware/camera-controls.md#内核接口与-libcamera) |

记录实际软件版本、物理操作、设备节点和结果。只出现设备、驱动 probe 成功或
`v4l2-compliance` 的非开流检查通过，都不能替代上述功能验收。

miro 没有触控笔、红外发射、RGB 灯效、侧边指纹和磁吸键盘，上游 piano
平板对应的验收项在这里不适用。

相机切到标准路径后还要检查全新安装和旧版升级：那次检查要求全新安装不包含
`piano-camerad`、`v4l2loopback` 或项目控制 socket，旧版升级后卸载这些组件，再通过
发行版的 libcamera 和 PipeWire 用普通应用打开摄像头。现在的 BSP 仍然带
`linux/bsp/manifest.json` 里的 `camera` 组（`piano-camerad.service`、`70-piano-camera.rules`、
`50-piano-camera.conf`），主摄出图之前这项检查也无法执行。

## CI 检查

GitHub Actions 的 **Build products** 首先运行 `./build.sh check --group ci`。
它用固定的公开源码检查启动回退、Fastboot、NVRAM 掉电恢复、运行时变量、
整机重启、相机相关的主机解析和原生打包。内核更新检查用系统自带的 `kernel-install`、
`bootctl` 和 `ukify` 生成和清理启动项，并检查更新失败时旧项仍可用。
发往 `main` 的 PR 只跑这一步，不使用发布密钥，不构建镜像。

这些检查不连接手机，测试跳过也会报错。选择构建时同时检查改名前后的路径，移出产品目录也算改动。

开头的检查也会核对补丁目标、来源、删除条件、文件摘要和重复引用。可单独运行
`./build.sh check --pattern test_check_patch_series.py`，规则见[补丁管理](patches.md#软件包补丁与产品目标)。
