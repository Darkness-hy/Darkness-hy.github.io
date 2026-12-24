---
name: panorama-to-3dgs
description: 从已拼接的 360° 全景视频和相机轨迹重建纯 3D 高斯场景，或使用已有模型复现离线漫游。适用于 Insta360、全景 3DGS、Gaussian Splatting、悬浮点清理、玻璃反射、分时照明、SH3 / SPZ 导出与同机位画质验证。需要可编辑网格、关节或物理仿真时另选建模流程。
metadata:
  version: "1.0.0"
---

# 从全景视频重建纯 3D 高斯场景

[下载完整 Skill 和源码](https://hongyuding.site/skills/library/panorama-to-3dgs/panorama-to-3dgs.zip) · [下载 SHA-256 校验文件](https://hongyuding.site/skills/library/panorama-to-3dgs/panorama-to-3dgs.zip.sha256) · [查看原始 SKILL.md](https://hongyuding.site/skills/library/panorama-to-3dgs/SKILL.md)

把视频、相机和几何先验转成可漫游的三阶球谐高斯，再用原片检验。公开包包含可运行的代码、依赖锁文件和实验记录。实拍、相机轨迹、预训练场景与深度图由场景所有者提供。只复制这一页时，请先下载完整包，检查散列并解压。

## 先确定手里的材料

| 已有材料 | 任务 | 入口 |
|---|---|---|
| 第五版成果包 | 原样恢复全部交付和对照 | restore、verify，仅需 Python |
| 成果包和私有复现包 | 重建离线网页，或用 CUDA 独立复测 | pack、replay |
| 私有复现包和两段相同原片 | 从第四版冻结起点重做第五版 | refine、pack |
| 新的全景视频 | 求解相机、拟合静态 SH3，再评估局部修正 | new_scene.py 和新场景指南 |

只要求恢复已有成果时，到文件校验和浏览器复核为止。重训会消耗资源，浮点运算、内核和随机采样也可能造成差异。先检查输出目录和空间，所有新任务都用新的目录。私有输入、登录信息与中间缓存留在用户授权的环境。

## 原样恢复或重做第五版

将下载包解压到任意受信目录。以下命令在包含 panorama-to-3dgs 目录的父目录运行。将同一批次的两个私有压缩包及各自的 .zip.sha256 放在当前目录。只有成果包时执行前三条命令即可。

```bash
S="$PWD/panorama-to-3dgs/scripts"
python3 "$S/run.py" restore --zip 徐庄-纯3DGS-V5-成果.zip --out restored
python3 "$S/run.py" verify --result restored/成果
python3 "$S/run.py" restore --zip 徐庄-纯3DGS-V5-复现.zip --out inputs
python3 "$S/run.py" check-kit --kit inputs/private
python3 "$S/run.py" pack --kit inputs/private --result restored/成果 --out rebuilt
```

打开 restored/成果/index.html 查看完整总览。rebuilt/site 中是重新打包的两个漫游页和简易入口。两个楼层页内嵌高斯与状态数据。单独把 PLY 或 SPZ 放进普通查看器只能看到静态基础层。

需要复测或训练时先读包内 `references/reproduction.md`。线上可查看[环境、复现命令与文件约定](https://hongyuding.site/skills/library/panorama-to-3dgs/references/reproduction.md)。用 `replay` 复测成品，使用 `refine` 才会训练。缺少私有包时，明确列出缺少的输入，不把另一个场景的结果当成同一实验。

## 从新视频开始

先读包内 `references/new-scene.md` 或[新场景操作指南](https://hongyuding.site/skills/library/panorama-to-3dgs/references/new-scene.md)。保留原视频、帧号、真实时间戳、拼接方式和已知尺寸。双鱼眼素材先校准并拼接。确认画面覆盖完整球面，跨越接缝的墙线能接上。

1. 用球面 SfM 恢复轨迹和尺度，固定坐标轴与拍摄中心。每次从同一全景裁出四个方向时，共用相机中心。先验证机位和方向，再增加高斯数量。
2. 在取样前固定留出时刻，整组排除各方向、上下视角和相同原始帧号。短段比较使用相同相机、步数、初始模型与采样分辨率。需要检验新路径泛化时，额外留整段未参与选型的路线。
3. 先得到干净的静态 SH3 模型。使用透视切面训练与球面微调，按多视角支持限制漂浮点。Blender 估计尺寸只能作为弱先验。评估相机、颜色和对照图保持固定。
4. 观察误差分布。暗场和亮场互相污染时单独学习颜色增量。反射需要明确的平面、多角度证据及开关对照。对远离目标的区域保留原模型。新场景须重新测定范围、时间窗与反射平面。
5. 分开导出静态模型、状态扩展、实拍对照和验证表。纯高斯漫游不投影实拍、不嵌入全景底图或视频。曝光和光流的训练修正不进入测试相机。

## 按证据选版本

同时报告静态 PLY、启用扩展后的原生渲染和浏览器截图。至少记录逐机位 PSNR、SSIM、像素绝对误差、变差机位和对应原片。局部光照提升要与其余视角分开统计。已参与模型选择的结果标为验证集。另检查连续前进、回头、玻璃边缘、机械臂线束、地面和近处大面积半透明高斯。

这次两层室内案例的 92 个留出方向，第四版平均 PSNR 为 25.677 dB，第五版静态为 25.711 dB，启用扩展后为 26.289 dB。两个光照时段贡献了主要增益。其余 84 个方向只提高了 0.021 dB。这个结果可用于复核同一组输入，无法保证其他素材的上限。详见包内 `references/experiments.md` 或[五轮实验和失败记录](https://hongyuding.site/skills/library/panorama-to-3dgs/references/experiments.md)。

## 交付前复查

- 关闭网络后打开离线页。验证相机路径、光照切换、反射开关、跨楼层往返和移动布局。网页截图的渲染器和分辨率单独标明。
- 原件、能重做最后一轮的起点、依赖、脚本、坐标定义、真值与模型分开归档。用一个新目录还原，逐文件核验散列。仅在获得清理授权且复查通过后处理多余副本。
- 描述实际运行了哪些步骤。缺少双鱼眼标定、近景视差或被遮挡表面时，指出需要补拍的区域。数字改善不等于逐像素相同。
