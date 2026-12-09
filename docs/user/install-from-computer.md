# 从电脑刷写镜像

> [!IMPORTANT]
> [v0.1.0](https://github.com/PhorusYu/SunUEFI-miro/releases/tag/v0.1.0) 是实验性预发布版，目前还没有在 miro 实机上完整走过"下载 → 助手安装 → 首次开机"这条链路。
> 本页写的是设计流程，除明确标注"实机验证"的部分外都还需要验证。


手机上的引导助手不能用时，在电脑上更新手机里已有的 `sunuefi_esp` 和 `sunuefi_root` 分区。这两个分区只能由手机上的引导助手创建，见[安装指南](install-from-artifact.md)。

> [!WARNING]
> 刷写 `sunuefi_root` 会覆盖独立系统里的所有文件，先备份自己的数据。不要把这些镜像刷进 Android 的其他分区。

## 准备

* 手机已解锁 Bootloader，并且用引导助手创建过独立分区，也就是已有 `sunuefi_esp` 和 `sunuefi_root`。没有的话先在助手的 **存储** 页点 **创建独立分区**。
* 电脑装有 Android platform-tools（`adb` 和 `fastboot`），并有一根 USB-C 数据线。
* 按[下载说明](install-from-artifact.md#下载)取得启动镜像和系统镜像，解压后得到 `esp.sparse.img` 和 `root-debian-gnome.sparse.img`。两者都是 Android 稀疏镜像，请用原厂 Fastboot 刷写。

仓库里还有命令行安装器 `./build.sh install`（`tools/install_piano.py`），它提供 `inspect`、`plan`、`apply --execute` 三步。这个安装器目前按 `getprop ro.product.device` 等于 `piano` 校验设备，在 `miro` 上会被拒绝，所以本页按原厂 Fastboot 手动刷写。安装器适配 `miro` 后再用它。

## 刷写

1. 在 Android 里打开 USB 调试，连接电脑，进入原厂 Fastboot 并查看设备序列号：

   ```sh
   adb reboot bootloader
   fastboot devices
   ```

2. 把下面命令里的 `SERIAL` 换成上一步看到的序列号，两个文件名换成自己构建的镜像：

   ```sh
   fastboot -s SERIAL -S 128M flash sunuefi_root root-debian-gnome.sparse.img
   fastboot -s SERIAL -S 128M flash sunuefi_esp esp.sparse.img
   fastboot -s SERIAL reboot
   ```

3. 手机重启回到 Android 后，在助手的 **启动** 页选 **UEFI** 和 **Linux**，保存并重启。

引导本身仍通过手机上的助手安装和维护，这里不处理。合体 BOOT 没装好或已经被 HyperOS 更新覆盖时，先在 **维护** 页点 **重新安装引导**。

## 怎样确认成功

刷写成功时 Fastboot 会逐分区报告写入完成，手机随后按助手保存的路线重启。
镜像里预设的账户是 `piano`，密码 `piano123456`，桌面默认自动登录（取自 `config/release.json` 的 `login` 段）。
`sunuefi_esp` 和 `sunuefi_root` 的容量在助手创建分区时确定，刷写不会改变分区大小。
这条流程还没有在 miro 上完整执行过，不能把"看到桌面"当作已完成验证的依据。

## 出问题怎么办

启动失败或想回 Android，见[故障恢复](recovery.md)。
