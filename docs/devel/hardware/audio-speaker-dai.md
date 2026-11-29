# 扬声器 DAI 引用错误（2026-11-29）

现象：声卡完全不 probe。

```
snd-sc8280xp sound: error -EINVAL: Speaker Playback: error getting cpu dai name
snd-sc8280xp sound: probe with driver snd-sc8280xp failed with error -22
/proc/asound/cards: --- no soundcards ---
```

## 原因

声卡节点由 `tools/build_miro_ram_boot.py` 的覆盖层生成，修复前 Speaker Playback
的 DAI 引用用的是**裸 phandle 数字**（下面是修复前的样子，现在文件里已经是
`PH_Q6APM_BEDAIS` / `PH_Q6APM` 占位符）：

```dts
speaker-dai-link {
        link-name = "Speaker Playback";
        codec    { sound-dai = <0x7f04 0x7f05>; };   /* TFA9865 双功放，正确 */
        cpu      { sound-dai = <0x17b 0x28>;  };     /* 指向了 SoundWire 控制器 */
        platform { sound-dai = <0x17c>;        };    /* 指向了扬声器从设备 */
}
```

`0x7f04` / `0x7f05` 这些 `0x7f0x` 是覆盖层里**显式写死**的 phandle，所以一直有效；
而 `0x17b` / `0x17c` 是 dtc 自动分配的编号，只要设备树里节点增删，编号就会整体
平移，引用随之指错。

实测解析结果（`dtc` 反编译）：

```
0x179 -> soc@0/remoteproc@6800000/glink-edge/gpr/service@1/bedais   ← Q6 后端 DAI
0x17a -> soc@0/remoteproc@6800000/glink-edge/gpr/service@1          ← q6apm
0x17b -> soc@0/soundwire@7630000                                   ← 错：只有 WCD TX 的 SoundWire 总线
0x17c -> soc@0/soundwire@6b10000/speaker@0,1                       ← 错：扬声器从设备
```

把 SoundWire 控制器当 CPU DAI、把从设备当 platform，驱动自然拿不到 DAI 名字。
同时 `qcom-soundwire 7630000.soundwire: dout-ports (0) mismatch with controller (1)`
也是这条错误引用带来的噪声。

## 修法

同一份覆盖层里 WCD Playback 的写法是对的，照它改：

```dts
cpu      { sound-dai = <0x179 0x28>; };   /* bedais，索引 40 是扬声器这一路 */
platform { sound-dai = <0x17a>;        };  /* q6apm */
```

改完声卡正常 probe，左右扬声器出声。

## 教训

覆盖层里凡是引用**自动编号**的 phandle 都不稳定。更稳的做法是改用 label
（`<&q6apm>` 这类），或者在设备树里给被引用节点显式指定 `phandle` 值。
本次先按语义对齐数值，后续应把整份覆盖层的自动编号引用都换成 label。

## 后续：把数字引用改成构建期解析

`dtb → dts` 反编译会丢掉标签，所以覆盖层里不能写 `<&q6apm>`。改成在构建时按节点
路径查 phandle 再注入：

```python
def phandle_for(dts, suffix):       # 在反编译结果里定位节点并读出 phandle
    ...
overlay = overlay.replace('PH_Q6APM_BEDAIS', hex(phandle_for(dts_text, 'gpr/service@1/bedais')))
overlay = overlay.replace('PH_Q6APM',        hex(phandle_for(dts_text, 'gpr/service@1')))
overlay = overlay.replace('PH_Q6PRMCC',      hex(phandle_for(dts_text, 'gpr/service@2/clock-controller')))
```

`dai@28` 的 `clocks` 引用同样改成 `PH_Q6PRMCC`。其余 `0x7f0x` 引用保持不变——那些
节点由覆盖层自己定义并写死了 phandle，不会漂移。

改造后生成的 dtb 与改造前逐字节相同，说明替换没有改变语义，只是把"恰好指对"变成
"构造上正确"。以后增删设备树节点不再影响声卡。
