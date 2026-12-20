---
name: rgb-video-to-sim
description: 从单目 RGB 或 Insta360 全景视频重建可漫游的三维场景，支持尺度估算、实拍贴图、URDF 关节、门与通道修订、跨楼层电梯和 Web 增量发布。交付 Blender 工程、GLB、离线 HTML 或静态网页。Trigger on RGB video to simulation, panoramic SfM, COLMAP, Xuzhuang Lab, 实拍反推三维场景、全景视频重建、机器人数字孪生、室内漫游、同机位复核。
metadata:
  version: "1.2.0"
---

# 从单目 RGB 与 360° 全景视频重建可漫游的多楼层场景

从视频恢复相机走过的路径，用多视角几何约束可编辑模型，再回到拍摄机位检查。需要操作机器人时导入有来源的 URDF。可直接体验[一层大堂](https://hongyuding.site/xuzhuang-lab/lobby/)和[十四层实验室](https://hongyuding.site/xuzhuang-lab/)。

**按任务选入口**

- 普通透视视频从第 1 节开始。已拼接的 Insta360 全景用第 2.1、2.2 节替换普通抽帧和求解步骤。未提供量尺时看第 4.1 节。
- 已有场景改门、改通道，先看第 5.1、8.1 节。增添楼层或接入电梯看第 7.1、8.2 节，保留原楼层的坐标和稳定入口。
- 实验室旧工程见第 10 节，全景实验室和一层大堂分别见第 10.1、10.2 节。导航与接触仿真还要做第 9 节的验证。
- 下载[原始 SKILL.md](https://hongyuding.site/skills/library/rgb-video-to-sim/SKILL.md)，按第 1 节提取第 11 节的 12 个文件。没有素材时先跑合成自测。

**交付边界。** 模板提供解算、锚点、房间和关节装配、两份 GLB、离线 HTML、可选网页打包和楼层切换。地标、布局、贴图选帧、资产身份与验收路线要按新素材确定。原片、私有工程和第三方网格不随文分发。合成自测只验证程序。

## 1. 建立一个可重跑的工作目录

记录源文件散列、镜头切换、物体清单、用户纠正、可用尺寸及精度、可分享范围。至少保留一份只读原片。先确认目标是视觉漫游、运动学演示、导航还是接触动力学。后两类另做第 9 节的试验。不要将估算坐标直接传给实体机器人。

示例环境使用 Python 3.12、uv、FFmpeg 和 ffprobe、Blender 5.3、Node.js 22.20 和 npm。也可用安装了 bpy 的独立环境运行 build.py，本次合成例用 bpy 5.0.1 验证。将 Blender 可执行文件加入 PATH。macOS 若找不到命令，可在下方脚本开头加入安装目录。在空目录执行下列 Bash 命令。先把 SKILL 指向已审阅的本地 Markdown。若只下载了原文，先运行 `export SKILL="/绝对路径/SKILL.md"`。提取器会检查版本，避免使用缺少全景参数的旧脚本。两个任务要分开建目录，避免同名输出互相覆盖。

```bash
set -eu
# macOS 可取消下一行注释
# export PATH="/Applications/Blender.app/Contents/MacOS:$PATH"
export SKILL="${SKILL:-$HOME/.codex/skills/rgb-video-to-sim/SKILL.md}"
test -f "$SKILL"
mkdir rgb-job
cd rgb-job
python3 - "$SKILL" <<'PY'
import re,sys
from pathlib import Path
doc=Path(sys.argv[1]).read_text(encoding="utf8")
if not re.search(r'(?m)^  version: "1\.2\.0"$',doc.split("---",2)[1]):
    raise SystemExit("Expected rgb-video-to-sim v1.2.0. Check SKILL before extracting.")
names="solve.py align.py demo.py demo.json robots.py build.py site.mjs walk.js web.mjs review.py pairs.py annotate.html".split()
for n in names:
    m=re.findall(r"^### "+re.escape(n)+r"\n\n```\w+\n(.*?)^```$",doc,re.M|re.S)
    assert len(m)==1,n
    with Path(n).open("x",encoding="utf8") as out:
        out.write(m[0])
PY
uv venv --python 3.12 .venv
uv pip install pycolmap==4.2.1 numpy==2.5.5 scipy==1.18.1 opencv-python-headless==5.1.0.95 trimesh==4.12.0 yourdfpy==0.0.60 pycollada==0.9.3
npm install --save-exact three@0.187.0 esbuild@0.28.2 gltf-validator@2.0.0-dev.3.10
blender --version
ffmpeg -version
node --version
```

**合成自测专用。** 只在一次性新目录执行。有真实视频时跳过本段，接第 2 节。下方把三个俯视相机的合成观测写入文件，能检出尺度、符号和单位错误。

```bash
.venv/bin/python demo.py
cp demo.json layout.json
.venv/bin/python align.py
.venv/bin/python robots.py
blender -b --factory-startup --python-exit-code 1 -P build.py
node site.mjs
```

期望 scale 为 0.5，A、B、D 分别约为 (0,0,0)、(2,0,0)、(0,1,0)，桌面点约为 (0.75,0.375,0.75)。Open 和 Room 的校验应各报 0 个错误和警告。打开 Walk.html，按 1、2 切换机位，单击画面后直接移动鼠标，Esc 释放。合成例只有桌子，接入机器人见第 6 节。

## 2. 审片、采样与相机假设

```bash
export VIDEO="/absolute/path/to/input.mov"
test -f "$VIDEO"
shasum -a 256 "$VIDEO" > source.sha256
ffprobe -v error -show_streams -show_format -of json "$VIDEO" > streams.json
ffprobe -v error -select_streams v:0 -show_entries frame=best_effort_timestamp_time -of csv=p=0 "$VIDEO" > pts.csv
mkdir sm
ffmpeg -nostdin -i "$VIDEO" -map 0:v:0 -vf 'fps=4,scale=1600:-2' -q:v 2 -start_number 0 sm/s%06d.jpg
```

先读 streams.json，核实所选流、拍摄方向、像素宽高比、分辨率、时长和帧率。检查首尾和转角处的抽帧，确定画面正立、没有黑边或裁切变化。这里仅使用彩色视频流，音轨、元数据轨、深度图、IMU 和设备的相机标定都不参与。传感器出现在画面里不等于有它的传感数据。

- 单段、固定镜头、固定焦距、方形像素、同一尺寸是模板假设。横屏样例输出 1600×900。竖屏按长边缩放，所有配置按最终分辨率填写。开启变焦、数字防抖引起内参变化、剪辑跳切或多镜头时先分段。需要联合标定时扩展为分组相机。
- 抽样编号从 0 开始。4 Hz 的近似采样中心是 `(i+0.5)/4` 秒，不能拿它替代真实 PTS。变帧率或要逐帧同步时，记录滤镜前后时间戳和选帧映射，保留原始索引。禁止按 COLMAP Image ID 排序。
- 先每秒 4 帧。快速转身或跨门丢跟踪的区间可重取 6 至 8 帧每秒，更新 fps。慢速近景去除重复帧时要同步重建时间映射。画面重叠之外还要有平移视差。纯旋转、全白墙或移动主体占满画面时，单目几何没有足够约束。可补拍横移、绕行、返回起点的片段。
- 标注人、运动机器人、镜子、显示器和玻璃反射，必要时用相同尺寸的二值掩码屏蔽。启用 COLMAP 掩码时在 ImageReaderOptions 中设 mask_path 并按文件名加 .png，黑色区域忽略。检查实际特征覆盖。不要把动态物体跨时刻的点当刚体锚点。

### 2.1 Insta360 与其他等距柱状全景

确认原片已经拼接为完整的经纬度全景，水平环绕 360°，垂直覆盖 180°。检查左右边界能否接续，画面顶底是否指向两极。2∶1 宽高比只是线索。双鱼眼原片应先用相机标定完成拼接，已导出的普通取景视频沿用透视流程。保留地平线校正和防抖设置。不要把同一时刻裁出的多个视角当成多处相机中心。

在空白工作目录提取第 11 节文件后，将 VIDEO 指向源片，保留第 2 节的源片散列与视频流检查，使用下面的命令代替普通抽帧与求解命令。这里用 4 Hz 采样后取偶数帧，anchors.json 中的 fps 填 2。默认示例为 2048 × 1024，可按细节和内存预算调整，例如大堂使用 2304 × 1152。需要精确同步时另存原始 PTS。

```bash
mkdir sm
ffmpeg -nostdin -i "$VIDEO" -map 0:v:0 -vf "fps=4,select='not(mod(n,2))',scale=2048:1024" -fps_mode passthrough -start_number 0 -q:v 2 sm/s%06d.jpg
.venv/bin/python solve.py --pano
```

- 这条分支使用 pycolmap 4.2.1 的 EQUIRECTANGULAR 模型。可在运行前把共享二值掩码保存成 mask.png，尺寸与抽帧一致。结合现场内容屏蔽三脚架、拍摄者和极区，不能把有效地面地标全部抹掉。
- 标注时使用完整全景坐标。以图像左上角为原点，首像素中心是 (0.5, 0.5)。第 11 节 align.py 按经纬度反投影，允许相机后方的点参与三角化，跨接缝的水平误差按最短距离计算。近极点还应比较两条单位射线的夹角。
- pairs.py 把球面照片投到与 Blender 相同的前向透视相机上，默认水平视场为 90°。查看侧方或后方时，必须同时旋转原图的采样射线与虚拟相机。可在前后方向各取一张验证左右是否镜像。门牌、标志墙等平面贴图要逐像素投影世界平面上的点，避开反光、运动人物和遮挡。记录来源帧、平面边界和分辨率。

### 2.2 识别回环并复核接缝

长路线经过相同门口两次时，先保留第 2.1 节的顺序解。以下第一条命令只生成候选，可在顺序解目录运行。它对全景中段做低分辨率高通滤波，用水平循环相关比较不同朝向。默认相隔至少 16 个样本，每帧最多保留 3 组，按分数排序。长片可按路线分段，候选比较的计算量随帧数平方增长。

```bash
.venv/bin/python solve.py --pano --suggest-loops --gap 16
head loop-candidates.tsv
```

逐对看两帧中的固定地标、侧墙和转角，排除镜像、相邻同款门及不同楼层。把确认过的两列文件名写入 `verified.txt`，每行如 `s000015.jpg s000278.jpg`，去掉分数。另建工作目录，复用同一组 sm、掩码、脚本和环境，在新目录执行以下命令。未找到可信的跨时段对应时保留顺序解。

```bash
.venv/bin/python solve.py --pano --loop-pairs verified.txt > solve.log 2>&1
```

脚本将额外的帧对送入描述子匹配和两视几何验证，再进行增量建图与束调整。对照两次的注册范围、重访门口相对位置、留出角点和轨迹连续性。全景解的 sfm.json 分别记录以下统计。

- `p50_p95_px` 对三维点的平均重投影误差取分位数。`observations_wrap_px_p50_p95` 对每条二维观测等权，水平差取 `(Δu+W/2) % W − W/2`。
- `edge_64px_count` 和 `edge_64px_p50_p95` 单列左右各 64 px 的接缝带。无观测时分位数为 null。接缝异常先看拼接错位和动态遮挡。两组像素统计都不能直接换算为米。

## 3. 从相邻 RGB 帧求相机和稀疏深度

```bash
.venv/bin/python solve.py > solve.log 2>&1
cat sfm.json
```

下列内参和匹配参数适用于普通透视画面。全景分支固定经纬度投影，每帧最多 1450 个特征，顺序重叠 5 帧，不启用二次间隔匹配。

有合理的水平视场角 θ 时用 `f0 = w / (2 tan(θ/2))`，单位像素，作为脚本的第一个参数。实验室的 1600×900 帧使用 `.venv/bin/python solve.py 710`。只选一种命令。未知时默认 1.1 倍图宽，宽角素材可能需要换初值。每次重跑用新目录，输入帧、数据库和重建要成套保存。

1. 用 SIMPLE_RADIAL 共享内参 [f,cx,cy,k]，主点初值在图像中心。对归一化坐标 x,y，像素为 `(cx,cy)+f(1+k(x²+y²))(x,y)`。强鱼眼或明显多项畸变须换对应相机模型，并同步改反投影和对照脚本。
2. 每帧做 SIFT，首层 0，峰值阈值 0.0035，最多 3500 个特征。顺序匹配 overlap 9，启用 quadratic_overlap，描述子比值阈值 0.81。用两视几何排除错误对应，再从足够视差的初始帧对三角化。
3. 增量加入相机，用已有三维点对新帧做绝对位姿估计。局部和全局光束法平差反复优化相机、内参和点，使各帧中的投影尽量靠近观测。脚本设置初始三角化角 6°、过滤角 1°，保留两视图轨迹。它们是该镜头的起始参数。
4. 读 solve.log 的连通分量及 sfm.json 中的注册率、缺帧、点数、观测数、轨迹长度和点误差分位数。脚本只取注册帧最多的分量。分别检查开头、结尾和关键工位。相邻帧全齐也可能发生重复纹理错位或长距离漂移。

**输出约定。** solve.npz 内的 T 是抽帧号，C 是世界坐标相机中心，R 是世界到相机的旋转，P 是稀疏点。RGB、E、N 分别是点色、各点的平均重投影误差和观测数。`Xcam=R(X−C)=RX+t`，所以 `C=−Rᵀt`。相机局部轴朝右、下、前。匹配点随相机平移产生视差，透视相机的轴向深度为 `Xcam.z`，全景射线距离用 `‖Xcam‖`。没有测量每个像素的深度，也没有用单帧网络猜距离。参见 [COLMAP 坐标与误差定义](https://colmap.github.io/format.html) 和 [相机模型](https://colmap.github.io/cameras.html)。

**停止条件。** 缺关键机位、相机跳墙、转弯处内参异常、重投影误差随半径变化时，先检查镜头模型、帧顺序、动态区域和视差。提高采样或加入经过核实的回环匹配。互不相连的分量须用分布良好的公共控制点估计各自的相似变换，用留出点验算。不能靠拼接数组对齐。模板要求输入连续，将不连续轨迹拆成独立段后再构建。

## 4. 建立尺度、地面和可复查的物体坐标

**单目尺度有歧义。** 把整个场景和相机平移同时放大两倍，像素投影不变。先找实测长边、标定板或确证版本的刚性物体，用其两端恢复尺度，再留独立的一段距离验算。只有估计桌高时，把 basis 写成 estimated，长度一律写“约”。至少用沿长、宽、高分布的多段独立实测检查漂移，报告绝对误差和百分比。可参考 [COLMAP 地理配准与相似变换](https://colmap.github.io/faq.html#geo-registration)。

**制作 anchors.json。** 用浏览器在本机打开 annotate.html，选择 sm 内多张六位编号的 JPG，输入点名，单击画面后换帧。工具会把显示位置换回原图坐标，自动按点名分组。把输出对象作为下方 pixels 的值，再手填 floor、x_axis、reference、check 和 on_plane。每个任务单独刷新页面，刷新前保存标注。也可以直接在原尺寸抽帧中标注同一静态角点，每点至少两个有平移的视角，推荐三个以上。地面选分散的非共线点，最好四个以上。保留未参与拟合的视角。若预览缩放，先减去边框偏移，再分别乘以原图与显示内容的宽高比。COLMAP 使用左上边界为原点，首像素中心是 (0.5,0.5)。记录 [帧号,u,v]。下方为合成格式示例，真片必须重选全部观测和长度。

```json
{
  "fps":4, "basis":"synthetic",
  "floor":["A","B","D"], "x_axis":["A","B"],
  "reference":["A","B",2.0], "check":[["A","D",1.0]],
  "pixels":{
    "A":[[0,800,450],[1,600,450],[2,800,650]],
    "B":[[0,1200,450],[1,1000,450],[2,1200,650]],
    "D":[[0,800,250],[1,600,250],[2,800,450]]
  },
  "on_plane":{"desk":[0,1000,350,0.75]}
}
```

运行 `.venv/bin/python align.py > alignment.log`，核对各观测误差、夹角、地板残差和 check 的长度差。结果保存到 metric.npz 和 track.json。后者的 marks 是世界坐标地标，raw 是几何复核用的原始位姿，path 是展示用的平滑轨迹。

- 透视像素先用 cam_from_img 去畸变。单位世界射线 `d = normalize(Rᵀ [x,y,1])`。多视角求同一点时，令 `Hᵢ = I − dᵢ dᵢᵀ`，解 `(Σ Hᵢ) X = Σ Hᵢ Cᵢ`，即最小化点到各射线的距离平方和。脚本拒绝最好一对夹角仍小于 2°、病态矩阵或位于透视相机后方的解。全景改用第 2.1 节的单位球射线与环绕误差。若单次人工点选误差远大于同批观测，回原图复点并用留出视角验证，不能靠删掉高误差项美化结果。
- 用地面点做 SVD，最小奇异值对应的法向朝向相机一侧，作为 +Z。把 x_axis 两点连线投到水平面得 +X，+Y=Z×X。原点 O 为 x_axis 第一点在地面的投影。B 的三行为 X、Y、Z。`s = 已知长度 / 两端重建距离`。点和相机中心均用 `X′=s B(X−O)`，世界到相机旋转用 `R′=R Bᵀ`。检查 det(B)=+1。不要对旋转乘尺度。
- 已知平面高度 h 时，on_plane 的格式为 [帧号,u,v,h_米]。在统一后的世界中用 `X=C+d(h−Cz)/dz`。一般平面 `n·X=b` 时参数为 `(b−n·C)/(n·d)`。近乎平行、交点在背后或高度来源不明时改用多视角。用桌面高度定位底座接触点，用地面高度定位桌腿，不能把顶端像素垂直投到地板。
- 复核时用 `x=R′(X′−C′)`，透视镜头只取 z 正的点，全景保留全部可见方向，经相同镜头函数投回原片。检查未参与标注的机位。把实测值分别加减其测量不确定度，像素坐标逐点扰动 ±1 至 2 px 重算，报告对象位置变化范围。远距离或小夹角通常更敏感。

**没有清晰地面时的方向估计。** 实验室原工程沿用正交墙假设。每隔 3 帧用 OpenCV LSD 提取长于 95 px 的线段，将两端反投影为世界射线，叉乘归一化得到平面法向 L。初始 Z 为 `−mean(R[:,1,:])` 的单位向量，X 取首尾相机中心差的水平分量。每条线选与法向点积绝对值最小的主轴，优化旋转向量使这些点积趋零。用 SciPy least_squares 和 Cauchy 损失，f_scale 按 0.08、0.04、0.015、0.006 细化。检查长墙、窗框与立柱，斜墙保留。此法只定方向，地面高度、原点和尺度仍要另求。

### 4.1 只有画面时怎样标注尺度

找能跨多个视角定位的刚性边界，如门洞两侧固定门框。用视觉估计的长度填 `reference`，保留估计依据。闸机间距、门高、相机离地高度可帮助识别明显不合理的比例。来自同一个估计尺度的尺寸不能互作独立量尺。若连参考长度也无法合理推断，先交付相对坐标，暂缓米制导出。

把以下字段合并到 anchors.json。示例的时间关系只适用于第 2.1 节的采样约定。用自己的地标替换示例，保留原来的 floor、x_axis 和 pixels。

```json
{
  "basis": "estimated",
  "reference": ["left_jamb", "right_jamb", 1.08],
  "assumption": "按固定门框净宽估算，并与闸机和相机高度对照",
  "independent_measurements": 0,
  "sampling": "2 Hz, nominal t = T/2, approximate source center = T/2 + 0.125 s"
}
```

align.py 将依据、换算系数及可选字段写入 track.json。图纸、说明和导出的尺寸表同步标注“约，按画面估算，绝对精度未知”。跟随机位可以平滑或避障。同机位对照始终用 raw，并保留帧号与原始时间的对应关系。

## 5. 从稀疏点恢复可编辑布局

先在 metric.npz 中筛选轨迹较长、重投影稳定的点，保留未过滤原件。将约 2 至 5 cm 的 XY 格网上落点计数，按高度分层检查。可用下面的命令输出坐标明确的立面和俯视切片。阈值随场景尺度、密度调整。

```bash
.venv/bin/python - <<'PY'
import numpy as np,cv2
a=np.load("metric.npz")
p=a["P"][(a["N"]>=3)&(a["E"]<1.5)]
assert len(p)>20
lo,hi=np.percentile(p,[.5,99.5],axis=0)
print("bounds",lo,hi)
for axes,mask,name in [([0,1],(p[:,2]>.15)&(p[:,2]<2.2),"plan"),
                       ([0,1],(p[:,2]>.68)&(p[:,2]<.82),"tables"),
                       ([0,2],np.ones(len(p),bool),"elevation")]:
    edges=[np.arange(lo[i],hi[i]+.04,.04) for i in axes]
    H=np.histogram2d(*p[mask][:,axes].T,bins=edges)[0]
    img=cv2.normalize(np.log1p(H.T[::-1]),None,0,255,cv2.NORM_MINMAX)
    cv2.imwrite(name+".png",img.astype("uint8"))
    print(name,"bottom left",lo[axes],"meters per pixel",.04)
PY
```

1. 大轮廓先定墙地顶、门窗、柱子和过道。对多层都出现的边线做直线拟合，取墙交点和门洞边为候选，再用原图射线确认。墙面点是饰面位置，建模需按墙厚偏移半厚到墙中心。透明、反射区域只用可信边框。空点区不等于开门或空旷。
2. 按语义拆分工位。设长边两端为 a、b，邻边向量为 v，长为 `||b−a||`，平面朝向为 `atan2(by−ay,bx−ax)`，中心为 `(a+b+v)/2`。在相对两侧机位确认长短边、左右和遮挡顺序。台面高是上表面高度，厚度 t 的台面中心高度为 `h−t/2`。
3. 把接触关系写进布局。桌腿到地、柜体到墙、设备底面到台面、机械臂法兰到安装板。机器人根坐标可能在机身中部，需用姿态下接触点反求根高度。不要直接把根节点放在地板。结构与装饰分层，未见背面标明推断。
4. 从 demo.json 的字段开始创建 layout.json。所有长度用米，Z 朝上，yaw 从 +X 朝 +Y 按度数为正。逐件把 marks 转成具名对象。输出 object-evidence.csv，列出对象 ID、依据帧、观测像素、约束平面、尺寸来源、位姿、用户修订、置信度和待核项。

| 字段 | 格式及含义 |
| --- | --- |
| floor | 逆时针、无自交、无重复终点的 XY 地板多边形 |
| height | 房间净高。多层、吊顶或局部高度变化需拆分 |
| walls | [x0,y0,x1,y1] 中心线段，默认厚 0.12 m，门洞用分段留出，门楣另加 |
| boxes | [唯一名称,中心 XYZ,局部长宽高,yaw,六位十六进制色]，颜色不带井号 |
| views | [标签,相机中心 XYZ,目标 XYZ,水平视场角度]，至少一个。目标不要与相机重合 |
| lights | 可选的 [x,y,瓦数] 列表，Blender 面光源位于顶面下方 |
| robots | 机器人实例列表，见下一节。无机器人时用空数组 |

**从体块做到展示级。** 先用灰模完成第 8 节对照，依次锁定轮廓、遮挡和接触，再细化。工位拆出台面、横梁、腿、脚轮和线槽。窗框、吊顶、灯板、显示器边框、柜缝与通风格栅按照片重复间距实例化。桌腿和横梁用真实截面，边缘做毫米级倒角，线缆用少量带半径的曲线。用灰色漫反射测试明暗，分开处理喷涂金属、拉丝金属、塑料、布和玻璃。粗糙度以同机位反光宽度为依据。给静态几何烘焙接触阴影或顶点色，能运动的连杆不烘进固定阴影。GLB 不能直接承载全部 Blender 着色节点，需烘焙并重新载入检查。模板只含基础材质和灯光，这些精修步骤需按场景实现。

### 5.1 实拍材质与门扇修订

**实拍材质。** 解算帧可缩小，最终贴图从对应原尺寸帧采样。为每块平面记录源帧号、原图尺寸、四角世界坐标、裁切范围和目标分辨率。按纹理像素中心插值世界点，变换到源相机，再按对应镜头投影。全景水平方向循环取样，垂直方向限制在两极之间。同一平面可从多帧采样。先用投影距离和表面朝向筛选，再按深度遮挡和清晰度取舍。拼接时校正重叠区曝光，将接缝移到低纹理处，避免在文字和门框上混合。优先选正视、无遮挡、反光少的帧，另用斜视机位检查左右、缩放、接缝和边缘重影。保留能独立移动的门扇和拉手，避免把旧门影烘焙在背景上。

**用户指定开门状态时**，记录对应时刻或明确的修订要求。固定门框和墙体，按每扇门自己的铰链转动。若闭门中心为 C、铰点为 H，则新中心为 `H + Rz(θ)(C−H)`。先用视频确认两侧转向及开启角，拉手随门一起变换。区分固定在一个时刻的场景与可交互开合的门。

同步修改碰撞边界、可通行区域、平面图与回放。分别检查门扇、拉手和门槛。回放避让只改 path，记录改动区间和最大位移。还要沿浏览器实际使用的插值曲线复核，防止样本之间穿门。若门外只有远景贴图，把步行边界设在已建模区域末端。

## 6. 用真实 URDF 构建机器人与外置相机

先建资产表。记录用户确认的系列、未确认的子型号、源仓库和固定提交、许可证、文件 SHA-256、变体、底座轴、工具与颜色。优先用已提供的原始描述和厂商模型。禁止用外观相近的通用机器人冒充已确认型号。缺某版本时明确标为替代。公开分发前单独核对模型、纹理和派生网格的权限。

在 layout.json 的 robots 数组中加入以下形式的对象。它要求工作目录中已有相应模型。示例关节名只适用于匹配的版本。两台相同机器人共用资产，使用不同 id。

```json
{
  "id":"PiPER_A",
  "urdf":"models/piper/robot.urdf",
  "xyz":[0.50,0.375,0.75],
  "yaw":90,
  "q":{"joint5":0.16,"joint7":0.012,"joint8":-0.012},
  "colors":{"link1":"e1e3e7"}
}
```

- 只使用可信来源的 URDF。对 xacro 先审阅依赖再展开，保留原件。将 package:// 依包名解析为离线副本中的相对路径，保留 visual、collision、纹理和许可证目录。逐条检查文件存在性、DAE 单位和 up_axis、STL 尺度、mesh scale、镜像后的面朝向。量一条已知连杆核实毫米和米。
- 按树遍历。`T世界,子 = T世界,父 · T关节原点 · Motion(axis,q)`，visual 的 origin 和 mesh 缩放只作用于该连杆的外观。关节 origin 的 RPY 用 Rz Ry Rx。旋转用弧度，滑动用米，mimic 用 `q从 = multiplier × q主 + offset`。关节值来自多视图姿态拟合或记录，单张图不能保证唯一反解。先锁定底座，再调肩、肘、腕、夹爪，从侧面核对末端高度。
- 模板支持树形 fixed、revolute、continuous、prismatic 和直接引用独立关节的单层 mimic。只在 q 中写独立关节，未写默认 0，超限需显式设定。脚本将联动限位反向映射到主关节范围并求交，再开放滑杆。多层联动、闭链、浮动基座需扩展。固定基座可增填 pitch 与 roll，按度数使用 Rz Ry Rx。不要默默删除不支持的关节。
- robots.py 将 visual 合入各自连杆坐标，简化为每连杆一种颜色。保留 UV 和多材质时拆成子网格。它把自行算出的 FK 与 yourdfpy 逐连杆比对。build.py 创建固定原点节点和动作节点，在动作节点保存 q、自定义轴和限位。Blender 用驱动器，网页按相对初值的增量更新，普通 GLB 阅读器默认只展示初始姿态。
- 外置相机作为独立的标定链。用安装支架到光学坐标的刚性变换求机位，光学系 +Z 朝前、+Y 朝下。只有真实彩色相机内外参才能做标定复核。手工俯角和近似视场属于演示镜头。

## 7. 在 Blender 中装配、导出与漫游

确保当前目录有 layout.json、track.json 和全部离线资产。先保留一版可工作的布局，再运行。

```bash
.venv/bin/python robots.py > fk.log
blender -b --factory-startup --python-exit-code 1 -P build.py > build.log 2>&1
node site.mjs
```

- Room.blend 有可编辑层级、面光、机位标记和轨迹相机。Room.glb 含屋顶，Open.glb 去屋顶便于俯视。两份 GLB 有固定机位，导出后才在 Blender 内添加轨迹相机。Walk.html 内嵌 Room.glb、Three.js 与控件，基础版适合桌面离线演示。单独打开 GLB 不会自动出现网页交互。
- Blender 相机局部 −Z 向前，+Y 向上。相机到世界的方向为 `R′ᵀ diag(1,−1,−1)`。水平传感器拟合时 `lens_mm = sensor_width_mm × f_px / width_px`。保持原画幅和主点。针孔渲染无法直接重现 k，所以先去畸变再比图。
- 四元数记录顺序为 xyzw，写入 Blender 改为 wxyz。相邻点积为负则取反。展示轨迹对平移和四元数分量分别用 σ=1.23 和 0.73 个样本的高斯滤波，再归一化。采样率改变时按时间换算。急转弯检查削角和穿墙。精确播放可用时间戳和 SLERP 重采样，避免跨缺帧和切镜平滑。模板要求抽样率不超过 24 Hz。24 fps 下预设机位占用前 N 帧，跟随帧为 `N+1+round((i−i0)×24/fps)`。
- Blender Z-up 转 glTF Y-up 的向量映射为 `(x,y,z) → (x,z,−y)`，导出器已处理场景。若另传轨迹，以该矩阵左乘世界位置与相机朝向。存成 extras 的 URDF 局部轴是原始数值，网页里转换一次。切机位取世界变换，避免把带父节点的局部姿态复制给漫游相机。
- 自由漫游采用 YXZ，移动鼠标向右减 yaw，向上增 pitch，俯仰限幅。W 沿水平前向，D 右移，斜向归一化，乘帧间秒数。单击申请 Pointer Lock，无需持续按键拖动。Esc 释放，失焦清空按键。禁用锁定时用方向键。上方菜单与 1 至 9 切换机位。
- 模板的墙体单射线只防正向穿墙。完整展示版用墙、桌、设备的简化碰撞体，按角色半径膨胀，按身高筛选，扫掠每步并沿接触面滑动。跟随轨迹逐帧检查，碰撞后修正路径或切换到明确标示的展示模式。若需要平移升降、开顶、自动跟随或手机操作，加入独立模式、屋顶开关、轨迹播放和双触控区。移动设备与桌面分别验收。

### 7.1 按楼层打包网页与接入电梯

`node site.mjs` 保留离线单文件。要另做静态站，在每个楼层各自的工作目录里执行以下命令。需要内嵌资源、未经其他网格压缩的 Blender GLB。站点通过 HTTP 或 HTTPS 提供文件，.bin 按原始字节发送，浏览器会自行解开 gzip。

```bash
npm install --save-exact meshoptimizer@1.3.0
node site.mjs --web
```

web.mjs 对适合压缩的缓冲区做 Meshopt 编解码并逐字节核对，保留贴图数据。输出 web/index.html、按内容散列命名的程序和模型。更换楼层关联只需重新打包受影响的页面。先部署新版资源，再替换引用它们的入口，保留仍在使用的旧版文件便于回退。

**楼层关联。** 分别重建的楼层各用自己的坐标系。先确认梯号、左右关系和可通行落点。将每部梯门外面向走廊的步行机位写入 layout.json 的 views，重新导出，在 GLB 中核对相机节点名。把下列两段分别存为两个工作目录里的 lifts.json，再各运行一次 `node site.mjs --web`。将生成的两个 web 目录内容分别放入同一站点的 lobby/ 和 lab/。

一层的 lifts.json

```json
[{"id":"A","view":"View01","to":"../lab/","label":"14F 实验室"}]
```

十四层的 lifts.json

```json
[{"id":"A","view":"View02","to":"../lobby/","label":"1F 大堂"}]
```

- id 是两层共用的梯号。view 是本层机位，to 是另一层的相对目录。可为不同电梯追加记录。每个 id 在本层只出现一次。没有 lifts.json 时不显示乘梯控件。
- 基础模板按距机位 1.5 个场景单位内的最近落点显示按钮，按 L 或点击后可选层或取消。到站按梯号定位并清除一次性链接参数。启动本地静态服务器，在两个方向测试。若墙后或相邻梯也会触发，收窄触发区或加入视线遮挡检查。
- 真实楼宇可将触发区改为电梯厅多边形，对门面和呼梯面板做射线检测。进梯时暂停轨迹、释放鼠标并清空移动输入。载入目标层后先放到同号梯门前的可行走点，开门后恢复步行。处理取消、重试、浏览器返回和减少动态效果。基础模板演示双层连接和开关门过渡，徐庄站点另有三维轿厢、楼层显示和触控摇杆。

## 8. 复核和交付

**几何对照。** 在真实视频任务的工作目录运行。review.py 在内存中切回未平滑机位，抽最多十个位置，输出 PNG。pairs.py 对透视图去畸变或对全景图取同向透视视图，拼出原片、半透明叠加和渲染三栏。检查关键工位时可把 indices 换成 T 数组中的行索引。不要在合成自测中伪造原片。

```bash
blender -b Room.blend --python-exit-code 1 -P review.py
.venv/bin/python pairs.py
for model in Room.glb Open.glb
do
  MODEL="$model" blender -b --factory-startup --python-exit-code 1 --python-expr 'import bpy,os,math
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=os.path.abspath(os.environ["MODEL"]))
objs=list(bpy.context.scene.objects)
assert any(o.type=="MESH" for o in objs) and any(o.type=="CAMERA" for o in objs)
assert all(math.isfinite(v) for o in objs for row in o.matrix_world for v in row)
assert any(o.name=="Roof" for o in objs)==(os.environ["MODEL"]=="Room.glb")
print(os.environ["MODEL"],len(objs),"objects")'
done
```

| 看到的问题 | 优先验证的量 | 修复顺序 |
| --- | --- | --- |
| 所有物体同向漂移 | 时间戳、主点、裁切、相机转置 | 查原始帧号与 raw，固定相机后再改模型 |
| 边缘误差大、中心小 | 径向畸变、镜头分组、FOV | 统一分辨率，去畸变，必要时重解 |
| 近处对、远处错 | 视差、尺度传递、回环、地平面 | 跨区复测并增加远端控制点 |
| 只有桌上设备漂移 | 台面高度、接触点、URDF 根偏移 | 从侧面复核支承和工具坐标 |
| 换机位后左右相反 | R 与 Rᵀ、两次换轴、镜像 | 检查三轴和正行列式，投影一个已知点 |
| 导出后关节散开 | 父子顺序、mesh 单位、重复应用 origin | 在零位和非零位逐连杆比较世界矩阵 |
| 解析器通过但 Blender 警告 | 退化面、重复面、零尺度、缺纹理 | 清理并重导，逐条处理回读日志 |

**验收分四层。** 每项记录通过、失败或未验证。关键处有缺口时交代原因及影响，不用单一数字代替整体验收。

1. 解算层记录注册帧、分量、点数、E 均值与 P50/P95、N、焦距、畸变。`mean(E)` 对三维点等权。它是参与求解的特征的图像残差，不能直接换算成绝对定位精度。
2. 布局层留出未参与布置的角点和长度。按墙角、桌沿、底座、末端和门洞分别报重投影中位数、P95 及最大偏差帧。物体评估只用可见部分。实际长度误差为 `||A′−B′||−L实测`。没有实测时明确写“绝对精度未知”。把交付容差与用途绑定，不能把示例数字当统一门槛。
3. 资产层核对全部 mesh 引用、连杆和关节数量。逐个改变独立 q，检查主从关节、末端方向、限位和回零。用独立 FK 实现复算初始与扰动后矩阵。验证 GLB 错误和警告、Blender 回读、相机数、材质和开顶差异。将高精度源、优化展示网格和碰撞代理分开保存。
4. 交互层禁网打开离线 HTML，检查控制台、机位、WASD、左右上下、Esc、失焦、分辨率变化、关节和初始姿态。带手机支持时实测竖横屏。获得发布授权后再上线。从公共 URL 无缓存重新下载，对比散列和页面功能。交叉审查时由另一位 Agent 或审阅者单独依据参考帧复核布置、机器人清单和运动方向，再由构建者逐项回归。

交付可编辑工程、两份 GLB、漫游页、运行脚本和锁文件、资产来源、测量与假设、授权范围内的对照图、验证记录及已知问题。对生成文件计算 SHA-256。若需清理中间文件，先在另一目录从交付包重建，确认哪些文件可重新生成。保留原片及无法重算的手工标注、模型与配置。对照图含原片，只在授权范围内分享。

### 8.1 复核没有走过的通道

1. 按房间、门洞、转角和电梯厅列出预期连通关系。从两端转头查看同一段空间，核对墙线、顶灯、地板和门框。把没走过但能看到的通道列入检查。对只能看见的关闭门扇保留门体，标明门后空间未知。
2. 在 Blender 和重新导入的 GLB 中，分别沿通路中心及两侧、不同高度检查遮挡，向下查连续地面，带顶模型再向上查顶棚。记录射线高度、间隔、覆盖宽度和命中物体。去顶模型单独处理。将碰撞边界、俯视地图与相机切换的可行走范围同步更新。
3. 用真实浏览器按键双向通过，分别进入门洞和转角，禁用穿墙飞行。检查手机摇杆、关节、复位、时间条、缩放及关节从动关系。通过采样不代表已验证整个人体或机器人包络。
4. 公开站与本地对照版分别打包。检查导出物中的实拍贴图、可识别人员、显示器、授权和源文件路径。向公开站只提交获准发布的静态资产。验证模型解码、网页请求和线上版本号。归档源片、参数、原始轨迹、版本锁、来源与许可，试解压并校验摘要。

### 8.2 增量发布与跨层验收

1. 区分建图掩码与交付贴图。前者只控制特征提取。根据本次获准发布的范围处理材质，要求保留原始细节时按图像索引和名称比较 GLB 与压缩包中各嵌入图片的字节摘要。公开清单和本地含原片的对照包分开管理。
2. 逐梯检查上行和下行。记录出发楼层、梯号、目标楼层、到站位置、朝向与能否步行离开。覆盖桌面按键、触屏点选、取消、重复乘梯、退出指针锁、加载失败和后退。旧入口、固定视角、机器人关节和回放路线也要回归。
3. 按变更清单发布。记录入口、脚本、模型的 SHA-256 和版本。区分冷加载、已校验缓存与本地模拟测试，未完整下载的资源单列。不同楼层以梯号连接只能证明交互可达，不能据此推算层高、井道位置或实体机器人的跨层导航能力。

## 9. 扩展为导航或接触仿真

原实验室的交付覆盖可视化和正向运动学。若目标需要仿真器，明确引擎、角色尺寸、动作范围和验证任务，单独提供可执行场景与测试日志。GLB 本身不能表达完整的物理系统。

- **导航**。将静态墙地、台阶、桌柜和固定设备生成简化碰撞网格，去掉浮空装饰与重复面。以实际移动底盘的半径、净高、可跨台阶和坡度生成 NavMesh。入口、主通道、各工作台前分别采样可达点，逐对寻路，检查门洞宽度、连通岛和最小净空。可接续 [Habitat-Sim 场景转 NavMesh](https://hongyuding.site/skills/#habitat-navmesh)。
- **动力学**。在目标引擎按米制世界建立静态碰撞体，用原始 URDF 的 collision、inertial、限位和已核实的基座变换加载机器人。固定臂锚定支承面，移动平台使用自由基座。禁止从拍摄画面臆造质量、惯量、摩擦或驱动参数。未知参数列入待标定清单，保留运动学模式。
- **复验**。用相同 q 对比 FK、可视网格、碰撞体和相机外参。检查初始穿透和悬空，随后做静置、关节小幅往返、可达性和接触试验。记录引擎版本、时间步、重力、求解器、场景初值和失败用例。所有这些验证独立于画面拟合。
- **可选宣传片**。在同一几何上另排分镜，先全景建立方向，再沿通道穿行，切双臂、传感器、四足和打印站，最后回全景。独立缓入缓出，逐帧检查近裁剪、连杆穿插与抖动。按交付预算采用 24 fps 和 H.264，例 `ffmpeg -framerate 24 -i film/%06d.png -vf scale=1280:-2 -c:v libx264 -preset slow -crf 22 -pix_fmt yuv420p -movflags +faststart film.mp4`。音乐、画面和外发范围另行核实。

## 10. Xuzhuang Lab 原版工程复现记录

**原工程怎么定位。** 约 56.055 秒的 1920×1080 HEVC 视频，4 Hz 抽 224 帧。只读取 RGB 画面。SIFT 匹配、三角化、增量 SfM 与光束法平差恢复相机轨迹及特征点。长直线用于方向对齐。常见桌高约 0.75 m 提供估计比例。通过稀疏点分层、图像射线与已知高度平面相交、跨视角比对和人工校正布置物体。部分点选来自宽 890 px 的 2 Hz 预览，按抽帧时间在相邻位姿间近似，未逐点消除微小畸变。第 4 节提供了新任务用的多视角标注和去畸变方法。

| 指标 | 原工程留存解 | 相同采样与参数的一次独立重跑 |
| --- | --- | --- |
| 注册帧数 | 224 / 224 | 224 / 224 |
| 三维点数 | 41,276 | 41,251 |
| 二维观测数 | 233,047 | 232,933 |
| 每点平均误差的均值 | 0.675825 px | 0.675044 px |
| 中位数 / P95 | 0.550 / 1.702 px | 0.549 / 1.698 px |
| f / cx / cy | 723.090 / 800 / 450 px | 722.995 / 800 / 450 px |
| k | −0.000604 | −0.000652 |

这些数字对应 1600×900 抽帧。随机采样和多线程会使点集略有不同。重复性不能证明绝对精度。原工程中 axes.py 输出已经主轴对齐的解，clicks.py 对点与相机中心再用 `q=1.52p`，然后 `qz += 1.484 + 0.0038 qx`。最后一项是针对该解的经验地面斜率修正，含轻微剪切。它只适用原始归档坐标。新解应重新配准并优先使用第 4 节的相似变换，切勿套用这三个常数。

**布局与资产决策。** 原版工程中的位置均为估计值。朝向、附件和支架均以参考画面复核。已知型号来自用户说明，具体变体和不可见部件保留假设。

- 开场横桌长边沿 X，约 1.20×0.776 m。两台 AgileX PiPER 的基座分别在 (8.205,−1.43,0.760) 和 (8.805,−1.43,0.760)，朝向 90°。中间的 Orbbec Gemini 336L 装配参考点为 (8.505,−1.507,1.226)，yaw 90°、pitch 56°。采用 335L/336L 共用网格，使用彩色光学坐标和约 94° 水平视场作展示。未用它采集深度。
- 光学台左臂参考 Franka Research 3，右臂为 xArm，按六轴版本建模。蓝色四足为云深处 Lite 系列，参考 Lite3。中间为 Go1，右边为 Go2。另有 G1、两台 NAO 和移动多臂平台。打印站按 Bambu Lab P1S 与独立 AMS 建模。架上无人机不在 URDF 替换范围。
- 来源线索见 [PiPER](https://github.com/agilexrobotics/piper_ros/tree/ac41fcbcdda598f01b51cf6175ed9a24d0dacadc/src/piper_description/)、[Orbbec](https://github.com/orbbec/OrbbecSDK_ROS1)、[xArm](https://github.com/xArm-Developer/xarm_ros/blob/64ee0e91d4f2cc38b69c6650f0328d7fc7e494af/xarm_description/urdf/xarm6/xarm6.urdf.xacro)、[Franka](https://github.com/frankarobotics/franka_description)、[云深处](https://github.com/DeepRoboticsLab/deep_robotics_model/tree/d87167d022441480821c5b952781b51ff7521b4c/Lite3/urdf)、[Unitree](https://github.com/unitreerobotics/unitree_ros/tree/42af0795621533717003885bdcbe1c88266a1ce4/robots/)、[NAO](https://github.com/bulletphysics/bullet3/tree/d3afe76132fc76b0f9b2359cbaef47a3766e7fbb/data/humanoid)、[移动平台](https://github.com/agilexrobotics/mobile_aloha_sim/tree/f799ae0192c0c2bbd502ec4d9bbec8c2633acd1a/)。精确提交、网格、配色和改动以对应归档中的模型清单为准。

**有权访问原工程包时。** 这是独立路径，以下命令使用包内 work 脚本、原版轨迹和网格。在新的空目录先检查可信的压缩包内容，再执行。不要与第 11 节的同名模板混用。

```bash
set -eu
export ARCHIVE="/absolute/path/to/机器人URDF与工程.zip"
python3 -m zipfile -l "$ARCHIVE"
mkdir replica
mkdir replica/Scene
python3 -m zipfile -e "$ARCHIVE" replica
cd replica/work
uv venv --python 3.12 .venv
uv pip install -r requirements.txt
.venv/bin/python convert.py blue go1 go2 g1 piper gemini fr3 xarm nao aloha
.venv/bin/python place.py
.venv/bin/python validate_sources.py
blender -b --factory-startup -t 6 --python-exit-code 1 -P build.py
blender -b ../Scene/Lab.blend -t 3 --python-exit-code 1 -P validate_drivers.py
(cd viewer && npm ci && node build.mjs Combined.glb)
(cd validate && npm ci)
node validate/test.cjs
node validate/open.cjs
blender -b --factory-startup --python-exit-code 1 -P validate_import.py
```

原版由 convert.py 解析模型、place.py 生成摆位、rigs.py 建驱动、furniture.py 与 robotics.py 建细节、shade.py 烘焙，build.py 统一装配和导出。结果在 ../Scene。核对 11 台机器人和一个外置相机、455 个连杆、194 个独立关节和 52 个联动关节。原 Lab.glb 为 1,218,506 个三角形、10 台相机，Lab-Open.glb 为 1,191,542 个三角形、11 台相机。修改几何后重新建立回归基准。原 Blender 时间线为 24 fps、1,348 帧，前 9 帧是预设，第 10 帧起沿轨迹播放，另有两台辅助相机。

**有原片时进一步复核。** 先将 VIDEO 设为原片绝对路径。在原包 work 中使用三位编号。下面前两项检查归档轨迹，最后一项生成机器人索引，需要本机 Chrome。对照抽帧号为 0、9、26、55、91、122、132、151、192、214。核对开场、双臂、光学台、窗边、人形、中央工位、打印站、陈列、移动平台及办公区。

```bash
mkdir sm
ffmpeg -nostdin -i "$VIDEO" -map 0:v:0 -vf 'fps=4,scale=1600:900' -q:v 2 -start_number 0 sm/s%03d.jpg
blender -b ../Scene/Lab.blend --python-exit-code 1 -P validate_blend.py
.venv/bin/python compare.py
(cd viewer && node gallery.mjs)
```

要重跑原版 SfM，在另一份工作副本且有上述 sm 时执行 `.venv/bin/python sfm.py sm map.db sparse`。核实最大分量目录，按需调整 axes.py 的 sparse/0，再运行 `.venv/bin/python axes.py`。以共同帧号配对新旧相机中心，取分布全程的部分点解正尺度、无镜像的 Sim(3)，对留出帧检查位置和方向差。把新解映入原工程坐标并复核地面后才能重建 track.py 路径。直接替换 solve.npz 会让已编辑物体与相机错位。

### 10.1 徐庄十四层实验室全景扩展版

[进入门外走廊](https://hongyuding.site/xuzhuang-lab/#corridor) · [查看天机 Marvin Pro](https://hongyuding.site/xuzhuang-lab/#MarvinPro) · [俯视布局](https://hongyuding.site/xuzhuang-lab/#overview)

本例另用约 180 秒的 3840 × 1920 全景视频，以 2 Hz 解算。回环后注册 361 个机位，得到 48,815 个稀疏点。按旧工程两门中心距 11.61 米定标。该值没有独立量尺复核，重投影像素误差也不能直接给出绝对尺寸精度。

- 对照去程和回程发现，只按拍摄者经过的轨迹铺设地面会遗漏实验室两扇门之间的横廊。补齐地板、顶棚和外侧墙线后，从两个方向检查开口，并核对侧廊、办公室、会议室和电梯厅。保留原始位姿，末段约四秒的回放沿 X 轴最多校正约 0.55 米。
- 新版包含 11 个场景机位、12 台机器人和 210 个独立关节。天机采用[厂商提供的模型](https://docs.gentorobotics.ai/zh-CN/resources/downloads/)，M6-696 为展示配置，实机臂长未独立确认。保留工具坐标系，缺失的占位网格单独处理。核对双臂和夹爪的初始姿态、上下限以及从动指的位移。
- 公开版提供三维漫游、拍摄路径与关节操作。原片及实拍对照保留在本地。第 10 节的旧工程命令复现早期版本。通用脚本需要为每条新视频重新提供地标、布局、资产和验收路线。

### 10.2 徐庄一层大堂与双向乘梯

[一层电梯厅](https://hongyuding.site/xuzhuang-lab/lobby/#lift) · [十四层电梯厅](https://hongyuding.site/xuzhuang-lab/#lobby) · [双开大门](https://hongyuding.site/xuzhuang-lab/lobby/#door)

- 一层另用约 148.75 秒的 3840 × 1920 等距柱状视频，以 2 Hz 抽样、2304 × 1152 解算。项目版使用每帧最多 2300 个 SIFT 特征、顺序重叠 6 帧并加入回环。注册 298/298 帧，得到 66,047 个稀疏点。384,298 个观测的环绕残差中位数为 0.794 px，P95 为 2.710 px。每个重建单位约 1.60 米，按门洞、闸机和相机高度估计，无独立量尺。通用模板的参数与候选筛选不同，点数会有差异。
- 保留 71 处实拍投影，选 19 个机位做原片、叠图与渲染对照。中央两扇玻璃门采用约 82.5 秒的状态，各向内开约 89°。在 Blender 和两份回读 GLB 中分别检查 15 条纵线、6 个高度，逐份通过 90 条射线。仅调整 13 个回放样本，最大位移约 0.345 米。
- A 至 E 梯按梯号匹配，两层共 10 个到站位置。点左上角电梯图标或按 L 前往电梯厅，再点梯门或按 L 选层。轿厢内部与运行时间为模拟。公开模型保留一层 74 张和十四层 44 张嵌入图片，原始视频与全景帧库留在本地。

## 11. 可提取的通用实现

代码块标题就是文件名。第 1 节从原始 Markdown 严格按标题提取。运行前检查依赖、路径和模型来源。模板将生成文件写到当前目录，使用默认开启断言的 Python。

### solve.py

```python
# file: solve.py
from pathlib import Path
import sys, json, math
import cv2, pycolmap as p, numpy as np

frames = sorted(Path("sm").glob("s*.jpg"))
assert all(x.name==f"s{i:06d}.jpg" for i,x in enumerate(frames))
assert len(frames) >= 6, "Check input frames"
h,w = cv2.imread(str(frames[0])).shape[:2]
import argparse
parser=argparse.ArgumentParser()
parser.add_argument("focal",nargs="?",type=float)
parser.add_argument("--pano",action="store_true")
mode=parser.add_mutually_exclusive_group()
mode.add_argument("--suggest-loops",action="store_true")
mode.add_argument("--loop-pairs",type=Path)
parser.add_argument("--gap",type=int,default=16)
args=parser.parse_args()
pano=args.pano
if pano and args.focal is not None: parser.error("Panoramas do not take a focal length")
if args.suggest_loops and (not pano or args.gap<1): parser.error("Use --pano and a positive --gap")
f=args.focal if args.focal is not None else 1.1*w
model = "EQUIRECTANGULAR" if pano else "SIMPLE_RADIAL"
if pano and w != 2*h:
    raise ValueError("Use a stitched full 2:1 equirectangular panorama")
assert all(cv2.imread(str(x),0).shape == (h,w) for x in frames)
if args.suggest_loops:
    # Compare distant views, allowing horizontal wraparound and changes of yaw.
    desc=[]
    for file in frames:
        x=cv2.resize(cv2.imread(str(file),0),(96,48),interpolation=cv2.INTER_AREA)[9:36].astype("f")
        x-=cv2.GaussianBlur(x,(0,0),2)
        desc.append(x/max(1.,np.linalg.norm(x)))
    F=np.fft.rfft(np.stack(desc),axis=-1)
    out=[]
    for i in range(len(F)-args.gap):
        j=i+args.gap
        corr=np.fft.irfft((F[j:]*F[i].conj()).sum(axis=1),n=96,axis=1)
        scores=corr.max(axis=1)
        kept=[]
        for k in np.argsort(-scores):
            if scores[k]<=0: break
            if any(abs(k-q)<4 for q in kept): continue
            kept.append(k)
            out.append((float(scores[k]),frames[i].name,frames[j+k].name))
            if len(kept)==3: break
    with open("loop-candidates.tsv","x") as f0:
        for score,a,b in sorted(out,reverse=True): print(a,b,f"{score:.4f}",sep="\t",file=f0)
    print(len(out),"candidates, review before matching")
    sys.exit(0)
if args.loop_pairs:
    names={x.name for x in frames}
    rows=[line.split() for line in args.loop_pairs.read_text().splitlines() if line.strip()]
    if not rows or any(len(row)!=2 or len(set(row))!=2 or not set(row)<=names for row in rows):
        raise ValueError("Expected two distinct sm filenames per line, without scores")
assert not any(Path(n).exists() for n in ["map.db","sparse","solve.npz"]), "Use a fresh run folder"
Path("sparse").mkdir()
r = p.ImageReaderOptions(camera_model=model, camera_params=f"{w},{h}" if pano else f"{f},{w/2},{h/2},0")
if Path("mask.png").exists():
    assert cv2.imread("mask.png",0).shape==(h,w)
    r.camera_mask_path="mask.png"
e = p.FeatureExtractionOptions(max_image_size=max(w,h),num_threads=6)
e.sift.first_octave = 0
e.sift.peak_threshold = .0035
e.sift.max_num_features = 1450 if pano else 3500
p.extract_features("map.db","sm",camera_mode=p.CameraMode.SINGLE,reader_options=r,
                   extraction_options=e,device=p.Device.cpu)
m = p.FeatureMatchingOptions(num_threads=6)
m.sift.max_ratio = .81
p.match_sequential("map.db",matching_options=m,device=p.Device.cpu,
    pairing_options=p.SequentialPairingOptions(overlap=5 if pano else 9,quadratic_overlap=not pano))
if args.loop_pairs:
    extra=p.ImportedPairingOptions(match_list_path=str(args.loop_pairs))
    p.match_image_pairs("map.db",matching_options=m,pairing_options=extra,device=p.Device.cpu)
o = p.IncrementalPipelineOptions(num_threads=6,min_model_size=6,
    ba_global_frames_ratio=1.22,ba_global_points_ratio=1.22,ba_global_max_num_iterations=25,
    ba_local_max_num_iterations=15,ba_global_max_refinements=2,extract_colors=True)
if pano:
    o.ba_refine_focal_length=False
    o.ba_refine_extra_params=False
o.mapper.init_min_tri_angle = 6.
o.mapper.abs_pose_min_num_inliers = 20
o.mapper.abs_pose_min_inlier_ratio = .15
o.mapper.filter_min_tri_angle = 1.
o.triangulation.ignore_two_view_tracks = False
models = p.incremental_mapping("map.db","sm","sparse",options=o)
if not models:
    raise RuntimeError("No connected reconstruction")
for k,v in models.items():
    print("component",k,v.num_reg_images(),v.num_points3D())
k = max(models,key=lambda i: models[i].num_reg_images())
rec = models[k]
ims = sorted(rec.images.values(),key=lambda i:i.name)
assert len(rec.cameras)==1 and rec.num_points3D()>0
T = np.array([int(Path(i.name).stem[1:]) for i in ims])
C = np.array([i.projection_center() for i in ims])
R = np.array([i.cam_from_world().rotation.matrix() for i in ims])
pts = list(rec.points3D.values())
P = np.array([q.xyz for q in pts])
RGB = np.array([q.color for q in pts])
E = np.array([q.error for q in pts])
N = np.array([q.track.length() for q in pts])
cam = ims[0].camera.params
assert np.allclose(np.linalg.det(R),1) and np.all(np.isfinite(E)) and cam[0]>0
np.savez("solve.npz",model=model,C=C,R=R,T=T,P=P,RGB=RGB,E=E,N=N,cam=cam,wh=[w,h])
report = dict(camera_model=model,component=int(k),frames=len(frames),registered=len(T),points=len(P),
 missing=sorted(set(range(len(frames)))-set(map(int,T))),cam=cam.tolist(),
 mean_point_px=float(E.mean()),p50_p95_px=np.percentile(E,[50,95]).tolist(),
 median_track=float(np.median(N)),observations=int(N.sum()))
if pano:
    # Weight individual image observations, including the longitude seam.
    errors=[]; edge=[]
    for im in ims:
        seen=[p2 for p2 in im.points2D if p2.has_point3D()]
        if not seen: continue
        uv=np.array([p2.xy for p2 in seen])
        xyz=np.array([rec.points3D[p2.point3D_id].xyz for p2 in seen])
        x,y,z=(im.cam_from_world()*xyz).T
        u=w*(.5+np.arctan2(x,z)/(2*np.pi))
        v=h*(.5+np.arctan2(y,np.hypot(x,z))/np.pi)
        err=np.hypot((u-uv[:,0]+w/2)%w-w/2,v-uv[:,1])
        errors.extend(err)
        edge.extend(err[(uv[:,0]<64)|(uv[:,0]>=w-64)])
    assert len(errors)==report["observations"] and np.isfinite(errors).all()
    report.update(observations_wrap_px_p50_p95=np.percentile(errors,[50,95]).tolist(),
                  edge_64px_count=len(edge),edge_64px_p50_p95=np.percentile(edge,[50,95]).tolist() if edge else None)
Path("sfm.json").write_text(json.dumps(report,indent=2))
print(report)
```

### align.py

```python
# file: align.py
import json, sys
from pathlib import Path
import numpy as np
import pycolmap as pc
from scipy.spatial.transform import Rotation
from scipy.ndimage import gaussian_filter1d

a = np.load("solve.npz")
C,R,T,P,E,N,cam,wh = (a[k] for k in "C R T P E N cam wh".split())
idx = {int(t):i for i,t in enumerate(T)}
model = str(a["model"]) if "model" in a else ("EQUIRECTANGULAR" if len(cam)==2 else "SIMPLE_RADIAL")
pano = model=="EQUIRECTANGULAR"
K = None if pano else pc.Camera(model=model,width=int(wh[0]),height=int(wh[1]),params=cam)
def unit(v):
    if np.linalg.norm(v)<1e-8: raise ValueError("Degenerate axis")
    return v/np.linalg.norm(v)
def ray(obs):
    t,u,v = obs
    i = idx[t]
    if pano:
        lon,lat = (u/wh[0]-.5)*2*np.pi,(v/wh[1]-.5)*np.pi
        return C[i], R[i].T @ np.array([np.cos(lat)*np.sin(lon),np.sin(lat),np.cos(lat)*np.cos(lon)])
    xy = K.cam_from_img(np.array([u,v],float))
    return C[i], unit(R[i].T @ np.r_[xy,1.])
def triangulate(name,rows):
    assert len(set(r[0] for r in rows))>=2
    c,d = map(np.array,zip(*(ray(r) for r in rows)))
    H = np.eye(3)-d[:,:,None]*d[:,None,:]
    angle = np.degrees(np.arccos(np.clip(np.abs(d@d.T).min(),0,1)))
    if angle<2 or np.linalg.cond(H.sum(0))>1e5: raise ValueError((name,"weak baseline",angle))
    p = np.linalg.solve(H.sum(0),np.einsum("nij,nj->i",H,c))
    residuals = []
    for t,u,v in rows:
        i = idx[t]
        x = R[i] @ (p-C[i])
        if pano:
            u1 = wh[0]*(.5+np.arctan2(x[0],x[2])/(2*np.pi))
            v1 = wh[1]*(.5+np.arctan2(x[1],np.hypot(x[0],x[2]))/np.pi)
            residuals.append(float(np.hypot((u1-u+wh[0]/2)%wh[0]-wh[0]/2,v1-v)))
            continue
        if x[2]<=0: raise ValueError("behind camera")
        residuals.append(float(np.linalg.norm(K.img_from_cam(x)-[u,v])))
    print(name,"angle_deg",round(angle,2),"errors_px",np.round(residuals,2))
    return p

cfg = json.load(open("anchors.json"))
land = {k:triangulate(k,v) for k,v in cfg["pixels"].items()}
floor = np.array([land[k] for k in cfg["floor"]])
center = floor.mean(0)
_,s,V = np.linalg.svd(floor-center,full_matrices=False)
assert len(floor)>=3 and s[1]>.02*s[0] and s[1]>1e-8
z = V[-1]
if np.median((C-center)@z)<0: z = -z
a0,b0 = (land[k] for k in cfg["x_axis"])
origin = a0-z*((a0-center)@z)
y = unit(np.cross(z,b0-a0))
B = np.array([np.cross(y,z), y, z])
i,j,L = cfg["reference"]
scale = float(L)/np.linalg.norm(land[i]-land[j])
assert np.isfinite(scale) and scale>0 and np.isclose(np.linalg.det(B),1)
metric = lambda p: (p-origin)@B.T*scale
print("scale",scale,"floor residuals",metric(floor)[:,2])
marks = {n:metric(p).tolist() for n,p in land.items()}
for i,j,l in cfg.get("check",[]):
    print("check",i,j,"signed error",np.linalg.norm(metric(land[i])-metric(land[j]))-l)
for name,(t,u,v,h) in cfg.get("on_plane",{}).items():
    c,d = ray((t,u,v))
    c,d = metric(c), B@d
    if abs(d[2])<.03 or (h-c[2])/d[2]<=0: raise ValueError((name,"bad intersection"))
    marks[name]=(c+d*((h-c[2])/d[2])).tolist()
P,C,R = metric(P),metric(C),R@B.T
np.savez("metric.npz",P=P,C=C,R=R,T=T,RGB=a["RGB"],E=E,N=N,cam=cam,wh=wh,B=B,O=origin,scale=scale)
Q = Rotation.from_matrix(R.transpose(0,2,1) @ np.diag([1,-1,-1])).as_quat()
for i in range(1,len(Q)):
    if Q[i-1]@Q[i]<0: Q[i]*=-1
raw = np.c_[C,Q].tolist()
for g in np.split(np.arange(len(T)),np.where(np.diff(T)>1)[0]+1):
    C[g] = gaussian_filter1d(C[g],1.23,axis=0,mode="nearest")
    Q[g] = gaussian_filter1d(Q[g],.73,axis=0,mode="nearest")
Q /= np.linalg.norm(Q,axis=1)[:,None]
out=dict(model=model,wh=wh.tolist(),cam=cam.tolist(),fps=cfg["fps"],T=T.tolist(),marks=marks,
         raw=raw,path=np.c_[C,Q].tolist(),reference=cfg["reference"],basis=cfg["basis"])
out.update(unit="estimated meters" if cfg["basis"]=="estimated" else "meters",
           meters_per_sfm_unit=float(scale))
for field in ("assumption","independent_measurements","sampling"):
    if field in cfg: out[field]=cfg[field]
Path("track.json").write_text(json.dumps(out,ensure_ascii=False))
print(marks)
```

### demo.py

```python
# file: demo.py
import numpy as np, json
from pathlib import Path
assert not any(Path(f).exists() for f in ("solve.npz","anchors.json","layout.json","map.db","sm"))
C = np.array([[0.,0,6],[2.,0,6],[0.,2,6]])
np.savez("solve.npz",C=C,R=np.tile(np.diag([1.,-1,-1]),(3,1,1)),T=np.arange(3),
         P=np.empty((0,3)),RGB=[],E=[],N=[],cam=[600.,800,450,0],wh=[1600,900])
d=dict(fps=4,basis="synthetic",floor=["A","B","D"],x_axis=["A","B"],
       reference=["A","B",2],check=[["A","D",1]],
       pixels={"A":[[0,800,450],[1,600,450],[2,800,650]],
               "B":[[0,1200,450],[1,1000,450],[2,1200,650]],
               "D":[[0,800,250],[1,600,250],[2,800,450]]},
       on_plane={"desk":[0,1000,350,.75]})
json.dump(d,open("anchors.json","w"))
```

### demo.json

```json
{
 "floor":[[-3,-2],[3,-2],[3,2],[-3,2]],
 "height":3.2,
 "walls":[[-3,-2,-3,2],[-3,2,3,2],[3,2,3,-2],[3,-2,0.5,-2],[-0.5,-2,-3,-2]],
 "boxes":[["Desk",[0.75,0.375,0.72],[1.2,0.75,0.06],0,"dfdcca"],
          ["Base",[0.75,0.375,0.345],[0.95,0.55,0.69],0,"43505b"]],
 "views":[["Entry",[-1,-1.4,1.5],[0.75,0.375,0.8],72],
          ["Side",[2.2,-1,1.3],[0.75,0.375,0.9],58]],
 "robots":[]
}
```

### robots.py

```python
# file: robots.py
import json, sys
from pathlib import Path
import numpy as np, trimesh as tr
from scipy.spatial.transform import Rotation
from yourdfpy import URDF

layout=json.load(open("layout.json"))
ids=[j["id"] for j in layout.get("robots",[])]
assert len(ids)==len(set(ids))
for n,job in enumerate(layout.get("robots",[])):
    path=Path(job["urdf"]).resolve()
    u=URDF.load(str(path),load_meshes=False,build_scene_graph=True)
    cfg=job.get("q",{})
    assert set(cfg)<=set(u.actuated_joint_names), "Configure independent joints only"
    q={key:float(cfg.get(key,0)) for key in u.actuated_joint_names}
    u.update_cfg(q)
    I=np.eye(4)
    J={j.child:j for j in u.robot.joints}
    data={}
    for name,link in u.link_map.items():
        geom=[]
        for vis in link.visuals:
            g=vis.geometry
            if g.mesh:
                file=path.parent/g.mesh.filename
                if not file.is_file(): raise FileNotFoundError(file)
                m=tr.load_scene(str(file)).to_geometry()
                if g.mesh.scale is not None:
                    scale=np.broadcast_to(g.mesh.scale,(3,))
                    assert np.all(scale!=0)
                    m.apply_transform(np.diag([*scale,1.]))
            elif g.box: m=tr.creation.box(g.box.size)
            elif g.sphere: m=tr.creation.icosphere(radius=g.sphere.radius)
            elif g.cylinder: m=tr.creation.cylinder(radius=g.cylinder.radius,height=g.cylinder.length)
            else: raise ValueError(name)
            m.merge_vertices(digits_vertex=7)
            m.update_faces(m.nondegenerate_faces(height=1e-8) & m.unique_faces())
            m.remove_unreferenced_vertices()
            if not len(m.faces) or not np.isfinite(m.vertices).all(): raise ValueError(name)
            geom.append(m.apply_transform(vis.origin if vis.origin is not None else I))
        d=data[name]={"parent":None,"origin":I.tolist(),"type":"fixed"}
        if geom:
            mesh=tr.util.concatenate(geom)
            np.savez(f"mesh{n}_{len(data)}.npz",v=np.asarray(mesh.vertices),f=np.asarray(mesh.faces))
            d["mesh"]=f"mesh{n}_{len(data)}.npz"
        if name not in J: continue
        j=J[name]
        O=j.origin if j.origin is not None else I
        d.update(parent=j.parent,origin=O.tolist(),type=j.type)
        if j.type=="fixed": continue
        assert j.type in ("revolute","prismatic","continuous")
        ax=np.array(j.axis,dtype=float)
        ax/=np.linalg.norm(ax)
        if j.mimic:
            r=j.mimic
            mul=1. if r.multiplier is None else float(r.multiplier)
            off=0. if r.offset is None else float(r.offset)
            value=mul*q[r.joint]+off
            d.update(driver=r.joint,mul=mul,offset=off)
        else: value=q[j.name]
        lo,hi=(-np.pi,np.pi) if j.type=="continuous" else (j.limit.lower,j.limit.upper)
        if j.type=="continuous": lo,hi=value+lo,value+hi
        assert lo-1e-7<=value<=hi+1e-7
        d.update(joint=j.name,axis=ax.tolist(),q=value,lo=float(lo),hi=float(hi))
    drivers={d["joint"]:d for d in data.values() if "joint" in d and "driver" not in d}
    for d in data.values():
        if "driver" not in d or d["mul"]==0: continue
        master=drivers[d["driver"]]
        lo,hi=sorted((d[k]-d["offset"])/d["mul"] for k in ("lo","hi"))
        master["lo"]=max(master["lo"],lo)
        master["hi"]=min(master["hi"],hi)
        assert master["lo"]<=master["hi"]
    poses={}
    def fk(name):
        if name in poses: return poses[name]
        d=data[name]
        M=np.eye(4)
        if "q" in d:
            v=np.array(d["axis"])*d["q"]
            if d["type"]=="prismatic": M[:3,3]=v
            else: M[:3,:3]=Rotation.from_rotvec(v).as_matrix()
        parent=fk(d["parent"]) if d["parent"] else I
        poses[name]=parent@np.array(d["origin"])@M
        assert np.max(np.abs(poses[name]-u.get_transform(name)))<2e-5, name
        return poses[name]
    for name in data: fk(name)
    assert len(data)==len(J)+1 and all(np.isfinite(m).all() for m in poses.values())
    job["links"]=data
    print(job["id"],len(data),"links",sum("mesh" in d for d in data.values()),"visual links")
json.dump(layout,open("ready.json","w"),allow_nan=False)
```

### build.py

```python
# file: build.py
import bpy, json, math, numpy as np
from mathutils import Vector, Matrix
from pathlib import Path

bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s.unit_settings.system="METRIC"
d=json.load(open("ready.json"))
tr=json.load(open("track.json"))
assert tr["fps"]>0 and np.all(np.diff(tr["T"])==1), "Split discontinuous tracks first"
assert 0<len(tr["T"])==len(tr["path"]) and tr["fps"]<=24 and len(d["views"])>0
s.render.resolution_x,s.render.resolution_y=tr["wh"]
s.render.resolution_percentage=100
s.render.fps=24
s.render.engine="CYCLES"
s.cycles.samples=16
s.cycles.use_denoising=True
def node(name,parent=None,geo=None):
    o=bpy.data.objects.new(name,geo)
    s.collection.objects.link(o)
    o.parent=parent
    return o
def paint(o,c):
    m=bpy.data.materials.get(c)
    if not m:
        m=bpy.data.materials.new(c)
        m.use_nodes=True
        m.diffuse_color=[(v/255)**2.2 for v in bytes.fromhex(c)]+[1]
        m.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value=m.diffuse_color
    o.data.materials.append(m)
def polygon(name,z,c,reverse=False):
    me=bpy.data.meshes.new(name)
    pts=[(x,y,z) for x,y in d["floor"]]
    me.from_pydata(pts,[],[list(range(len(pts)))[::-1 if reverse else 1]])
    me.update()
    o=node(name,geo=me)
    paint(o,c)
    return o
roof=polygon("Roof",d["height"],"dadada",True)
polygon("Floor",0,"97989c")
def box(name,pos,dim,yaw,color):
    assert min(dim)>0
    bpy.ops.mesh.primitive_cube_add(size=1,location=pos)
    o=bpy.context.object
    o.name=name
    o.dimensions=dim
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    o.rotation_euler.z=math.radians(yaw)
    paint(o,color)
    bevel=o.modifiers.new("Edge","BEVEL")
    bevel.width=min(.006,min(dim)*.09)
    bevel.segments=2
for i,(x,y,u,v) in enumerate(d["walls"]):
    h=d["height"]
    box("Wall"+str(i),[(x+u)/2,(y+v)/2,h/2],[math.hypot(u-x,v-y),.12,h],
        math.degrees(math.atan2(v-y,u-x)),"edeae5")
for b in d["boxes"]: box(*b)
def drive(o,prop,idx,src,coef,offset=0):
    c=o.driver_add(prop,idx) if idx is not None else o.driver_add(prop)
    dr=c.driver
    v=dr.variables.new()
    v.name="value"
    v.type="SINGLE_PROP"
    v.targets[0].id=src
    v.targets[0].data_path='["q"]'
    dr.expression=f"value*({coef})+({offset})"
for job in d.get("robots",[]):
    base=node(job["id"])
    base.location=job["xyz"]
    base.rotation_euler=tuple(math.radians(x) for x in (job.get("roll",0),job.get("pitch",0),job["yaw"]))
    links,by={},{}
    def attach(k):
        if k in links: return links[k]
        a=job["links"][k]
        parent=attach(a["parent"]) if a["parent"] else base
        fixed=node("origin_"+k,parent)
        fixed.matrix_basis=Matrix(a["origin"])
        me=None
        if "mesh" in a:
            m=np.load(a["mesh"])
            me=bpy.data.meshes.new(k)
            me.from_pydata(m["v"].tolist(),[],m["f"].tolist())
            if me.validate(): print("Repaired mesh",k)
            me.update()
        o=links[k]=node(job["id"]+"_"+k,fixed,me)
        if me: paint(o,job.get("colors",{}).get(k,"abb5bc"))
        if "q" in a:
            by[a["joint"]]=o
            o["robot"]=job["id"]
            for key in ("joint","axis","q","lo","hi","driver","mul","offset","type"):
                if key in a: o[key]=a[key]
            o.id_properties_ui("q").update(min=a["lo"],max=a["hi"])
            if a["type"]=="prismatic":
                for i,k0 in enumerate(a["axis"]): drive(o,"location",i,o,k0)
            else:
                o.rotation_mode="AXIS_ANGLE"
                o.rotation_axis_angle=(a["q"],*a["axis"])
                drive(o,"rotation_axis_angle",0,o,1)
        return o
    for k in job["links"]: attach(k)
    for o in by.values():
        if "driver" in o: drive(o,'["q"]',None,by[o["driver"]],o["mul"],o["offset"])
for x,y,watts in d.get("lights",[[0,0,180]]):
    l=bpy.data.lights.new("Panel","AREA")
    l.energy=watts
    l.size=1.4
    node("Lamp",geo=l).location=(x,y,d["height"]-.07)
views=[]
for i,(name,eye,target,hfov) in enumerate(d["views"]):
    c=bpy.data.cameras.new(name)
    c.sensor_fit="HORIZONTAL"
    c.lens=c.sensor_width/(2*math.tan(math.radians(hfov/2)))
    o=node("View%02d"%(i+1),geo=c)
    o.location=eye
    o.rotation_euler=(Vector(target)-Vector(eye)).to_track_quat("-Z","Y").to_euler()
    views.append(o)
    s.timeline_markers.new(name,frame=i+1).camera=o
s.camera=views[0]
s.frame_set(1)
bpy.context.view_layer.update()
for o in s.objects:
    if "q" not in o: continue
    v=Vector(o["axis"])
    M=Matrix.Translation(v*o["q"]) if o["type"]=="prismatic" else Matrix.Rotation(o["q"],4,v)
    assert np.max(abs(np.array(o.matrix_basis)-np.array(M)))<1e-5
for cut,name in [(False,"Room"),(True,"Open")]:
    roof.hide_viewport=cut
    bpy.context.view_layer.update()
    bpy.ops.export_scene.gltf(filepath=str(Path(name+".glb").resolve()),export_format="GLB",
        export_apply=True,export_extras=True,export_cameras=True,export_lights=False,export_animations=False,use_visible=True)
roof.hide_viewport=False
w,h=tr["wh"]
f,cx,cy,k=(w/2,w/2,h/2,0) if tr.get("model")=="EQUIRECTANGULAR" else tr["cam"]
c=bpy.data.cameras.new("Walk")
c.sensor_fit="HORIZONTAL"
c.lens=c.sensor_width*f/w
c.shift_x=(w/2-cx)/w
c.shift_y=(cy-h/2)/w
walk=node("Walk",geo=c)
walk.rotation_mode="QUATERNION"
start=len(views)+1
s.timeline_markers.new("Walk",frame=start).camera=walk
for t,(x,y,z,i,j,k0,r) in zip(tr["T"],tr["path"]):
    frame=start+round((t-tr["T"][0])*24/tr["fps"])
    walk.location=(x,y,z)
    walk.rotation_quaternion=(r,i,j,k0)
    for prop in ("location","rotation_quaternion"): walk.keyframe_insert(data_path=prop,frame=frame)
s.frame_end=frame
s.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=str(Path("Room.blend").resolve()),compress=True)
```

### site.mjs

```javascript
// file: site.mjs
import fs from "node:fs"
import {build} from "esbuild"
import validator from "gltf-validator"
let all={}
for(let n of ["Open","Room"]){
  let b=fs.readFileSync(n+".glb")
  let result=await validator.validateBytes(new Uint8Array(b),{uri:n+".glb"})
  console.log(n,result.issues.numErrors,result.issues.numWarnings,result.info.totalTriangleCount)
  if(result.issues.numErrors || result.issues.numWarnings) throw Error(JSON.stringify(result.issues.messages.slice(0,4)))
  let j=JSON.parse(b.subarray(20,20+b.readUInt32LE(12)))
  if(j.nodes.some(o=>o.name==="Roof")!==(n==="Room"))throw Error("Roof mismatch")
  all[n]=b
}
const web=process.argv.includes("--web")?await import("./web.mjs"):null
const tour=web?await web.prepare(all.Room):null
const code=await build({define:{__TOUR__:JSON.stringify(tour)},entryPoints:["walk.js"],bundle:true,write:false,minify:true,
  format:"iife",legalComments:"inline",charset:"utf8"})
const js=code.outputFiles[0].text.replace(/<\/script/gi,"<\\/script")
const script=web?'<script src="./'+web.emit("tour",".js",code.outputFiles[0].contents)+'"></script>':
  '<script id="model" type="application/octet-stream">'+all.Room.toString("base64")+'</script><script>'+js+'</script>'
const html=`<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Room</title><link rel="icon" href="data:,"><style>body{margin:0;background:#142025;color:#eee;font:14px system-ui}
nav{position:fixed;left:16px;top:16px;background:#152329ed;border-radius:10px;padding:14px;max-width:85vw}
select,input{max-width:38vw}canvas{display:block;touch-action:none}
button,dialog{background:#17322e;color:white;border:1px solid #83ceb5;padding:12px 18px;border-radius:12px}
button{cursor:pointer}dialog::backdrop{background:#0007}
#call{position:fixed;bottom:8%;left:50%;transform:translateX(-50%)}
#cover{position:fixed;inset:0;pointer-events:none}
#cover:before,#cover:after{content:"";position:absolute;inset:0 50% 0 0;background:linear-gradient(95deg,#4e4237,#ad927d,#766150);transition:transform .48s ease}
#cover:after{inset:0 0 0 50%}#cover.open:before{transform:translateX(-101%)}#cover.open:after{transform:translateX(101%)}
@media(prefers-reduced-motion:reduce){#cover:before,#cover:after{transition:none}}
</style>
<nav><span id="state">Loading</span> <select id="cam"></select>
<select id="j" hidden></select> <input id="q" hidden type="range" step="any"></nav>
<!-- ${fs.readFileSync(new URL('../LICENSE',import.meta.resolve('three')),"utf8")} -->
<button id="call" hidden></button>
<dialog id="panel" aria-label="选择楼层"><button id="go"></button> <button id="cancel">取消</button></dialog>
<div id="cover" hidden></div>
${script}`
fs.writeFileSync(web?"web/index.html":"Walk.html",html)
```

### walk.js

```javascript
// file: walk.js
import * as T from "three"
import {GLTFLoader} from "three/addons/loaders/GLTFLoader.js"
const $=id=>document.getElementById(id)
async function start(){
 const tour=__TOUR__
 const loader=new GLTFLoader()
 let data
 if(tour){
   const {MeshoptDecoder}=await import("three/addons/libs/meshopt_decoder.module.js")
   loader.setMeshoptDecoder(MeshoptDecoder)
   const res=await fetch(tour.file,{cache:"force-cache"})
   if(!res.ok)throw Error("HTTP "+res.status)
   let count=0
   const stream=res.body.pipeThrough(new TransformStream({transform(chunk,ctrl){
     count+=chunk.length
     $("state").textContent="载入场景 "+Math.floor(100*count/tour.length)+"%"
     ctrl.enqueue(chunk)
   }})).pipeThrough(new DecompressionStream("gzip"))
   data=await new Response(stream).arrayBuffer()
   if(count!==tour.length)throw Error("Incomplete model download")
 }else{
   data=Uint8Array.from(atob($("model").textContent),x=>x.charCodeAt(0)).buffer
   $("model").remove()
 }
 const {scene:s,cameras}=await loader.parseAsync(data,"")
 const renderer=new T.WebGLRenderer({antialias:true})
 const canvas=renderer.domElement
 document.body.append(canvas)
 renderer.setPixelRatio(Math.min(devicePixelRatio,2))
 const c=new T.PerspectiveCamera(55,1,.025,200)
 c.rotation.order="YXZ"
 const sun=new T.DirectionalLight(0xfff7ed,1.5)
 sun.position.set(2,5,3)
 s.add(sun,new T.HemisphereLight(0xf4faff,0xd5ccbe,1.5))
 s.background=new T.Color(0x19232c)
 s.updateMatrixWorld(true)
 let walls=[],joints=[],keys=new Set(),last=performance.now()
 s.traverse(o=>{
   if(/^Wall\d+$/.test(o.name)&&o.isMesh)walls.push(o)
   let d=o.userData
   if(!d.joint || d.q==null)return
   let [x,y,z]=d.axis
   joints.push({o,d,axis:new T.Vector3(x,z,-y),p:o.position.clone(),r:o.quaternion.clone(),v:d.q})
 })
 const independent=joints.filter(j=>!j.d.driver)
 if(independent.length){
   $("j").hidden=$("q").hidden=false
   independent.forEach(({d},i)=>$("j").add(new Option(d.robot+" / "+d.joint,i)))
   const current=()=>independent[+$("j").value]
   $("j").onchange=()=>{
     let {d,v}=current()
     Object.assign($("q"),{min:d.lo,max:d.hi,value:v})
   }
   $("j").onchange()
   function apply(j,value){
     const {o,d,axis,p,r}=j
     j.v=value
     if(d.type==="prismatic")o.position.copy(p).addScaledVector(axis,value-d.q)
     else o.quaternion.copy(r).multiply(new T.Quaternion().setFromAxisAngle(axis,value-d.q))
   }
   $("q").oninput=()=>{
     let j=current()
     apply(j,+$("q").value)
     for(let a of joints)if(a.d.robot===j.d.robot && a.d.driver===j.d.joint)
       apply(a,a.d.mul*j.v+a.d.offset)
   }
 }
 cameras.sort((a,b)=>a.name.localeCompare(b.name,"en",{numeric:true}))
 cameras.forEach((o,i)=>$("cam").add(new Option(o.name,i)))
 function resize(){
   renderer.setSize(innerWidth,innerHeight)
   c.aspect=innerWidth/innerHeight
   c.updateProjectionMatrix()
 }
 function jump(i){
   const a=cameras[i]
   if(!a)return
   $("cam").value=i
   a.getWorldPosition(c.position)
   a.getWorldQuaternion(c.quaternion)
   c.fov=a.fov
   resize()
 }
 $("cam").onchange=()=>jump(+$("cam").value)
 jump(0)
 function lifts(){
   if(!tour?.stops.length)return ()=>{}
   const call=$("call"),panel=$("panel"),go=$("go"),cover=$("cover")
   const stops=tour.stops.map(stop=>{
     const i=cameras.findIndex(o=>o.name===stop.view)
     if(i<0)throw Error("Missing lift camera "+stop.view)
     return {...stop,i,p:cameras[i].getWorldPosition(new T.Vector3())}
   })
   let current,departing=false
   const arrival=stops.find(s=>location.hash==="#lift-"+s.id)
   if(location.hash.startsWith("#lift-")&&!arrival)throw Error("No matching lift on this floor")
   if(arrival){
     jump(arrival.i)
     history.replaceState(null,"",location.pathname+location.search)
     cover.hidden=false
     requestAnimationFrame(()=>requestAnimationFrame(()=>cover.classList.add("open")))
   }
   function refresh(){
     if(panel.open||departing)return
     let nearest=null,d=1.5
     for(const stop of stops){
       const distance=c.position.distanceTo(stop.p)
       if(distance<d){nearest=stop;d=distance}
     }
     if(nearest!==current){
       current=nearest
       call.hidden=!current
       if(current)call.textContent="乘坐 "+current.id+" 梯 · L"
     }
   }
   call.onclick=()=>{
     if(!current||departing||panel.open)return
     keys.clear()
     if(document.pointerLockElement)document.exitPointerLock()
     go.textContent="前往 "+current.label
     panel.showModal()
   }
   $("cancel").onclick=()=>panel.close()
   go.onclick=()=>{
     const url=new URL(current.to,location.href)
     url.hash="lift-"+current.id
     departing=true;panel.close();cover.hidden=false
     cover.classList.add("open")
     void cover.offsetWidth
     cover.classList.remove("open")
     setTimeout(()=>location.assign(url),matchMedia("(prefers-reduced-motion:reduce)").matches?0:500)
   }
   addEventListener("pageshow",e=>{
     if(e.persisted){departing=false;cover.hidden=true;keys.clear()}
   })
   addEventListener("keydown",e=>{
     if(panel.open||departing){e.stopImmediatePropagation();return}
     if(e.code==="KeyL"&&current&&!e.repeat&&!e.ctrlKey&&!e.metaKey&&!e.altKey){
       e.preventDefault();call.click()
     }
   },true)
   return refresh
 }
 const refreshLift=lifts()
 addEventListener("resize",resize)
 addEventListener("keydown",e=>{
   if(["INPUT","SELECT"].includes(e.target.tagName) && e.code.startsWith("Arrow"))return
   if(/^Digit[1-9]$/.test(e.code))jump(+e.code.slice(-1)-1)
   keys.add(e.code)
 })
 addEventListener("keyup",e=>keys.delete(e.code))
 addEventListener("blur",()=>keys.clear())
 function look(x,y){
   c.rotation.y-=x*.002
   c.rotation.x=T.MathUtils.clamp(c.rotation.x-y*.002,-1.545,1.545)
 }
 canvas.onclick=()=>canvas.requestPointerLock?.()?.catch(()=>{})
 addEventListener("mousemove",e=>{
   if(document.pointerLockElement===canvas)look(e.movementX,e.movementY)
 })
 let ray=new T.Raycaster()
 function loop(now){
   let dt=Math.min(.05,(now-last)/1000)
   last=now
   let k=code=>Number(keys.has(code))
   look(520*dt*(k("ArrowRight")-k("ArrowLeft")),520*dt*(k("ArrowDown")-k("ArrowUp")))
   let v=new T.Vector3(k("KeyD")-k("KeyA"),0,k("KeyS")-k("KeyW"))
   v.applyAxisAngle(new T.Vector3(0,1,0),c.rotation.y)
   if(v.lengthSq()){
     v.normalize()
     ray.set(c.position,v)
     ray.far=.19+dt*1.7
     if(!ray.intersectObjects(walls,false).length)c.position.addScaledVector(v,dt*1.7)
   }
   refreshLift()
   renderer.render(s,c)
   requestAnimationFrame(loop)
 }
 $("state").textContent="WASD · 单击环顾 · Esc 释放 · 方向键转头"
 requestAnimationFrame(loop)
}
start().catch(e=>{
 $("state").textContent=String(e)
 for(const [text,fn] of [["重试",()=>location.reload()],["返回",()=>history.back()]]){
   const b=document.createElement("button")
   b.textContent=text;b.onclick=fn;$("state").append(b)
 }
 console.error(e)
})
```

### web.mjs

```javascript
// file: web.mjs
import fs from "node:fs"
import {gzipSync} from "node:zlib"
import {createHash} from "node:crypto"
import {MeshoptEncoder as enc,MeshoptDecoder as dec} from "meshoptimizer"
import assert from "node:assert/strict"

const ext="EXT_meshopt_compression"
export function emit(prefix,suffix,data){
  const hash=createHash("sha256").update(data).digest("hex")
  const file=prefix+"-"+hash.slice(0,12)+suffix
  fs.mkdirSync("web",{recursive:true})
  fs.writeFileSync("web/"+file,data)
  console.log(hash," web/"+file)
  return file
}
export async function prepare(b){
  await Promise.all([enc.ready,dec.ready])
  const off=b.readUInt32LE(12)+28,j=JSON.parse(b.subarray(20,off-8))
  assert(j.buffers.length===1&&!j.buffers[0].uri&&
    !(j.images||[]).some(x=>x.uri)&&!(j.extensionsUsed||[]).some(e=>/meshopt|draco/i.test(e)),
    "Use a single uncompressed, self-contained Blender GLB")
  const chunks=[]
  let size=0
  function append(bytes){
    const start=size,pad=(-bytes.length)&3
    chunks.push(bytes,Buffer.alloc(pad));size+=bytes.length+pad
    return start
  }
  let saved=0
  for(const [i,v] of j.bufferViews.entries()){
    const begin=off+(v.byteOffset||0),raw=b.subarray(begin,begin+v.byteLength)
    const refs=j.accessors.filter(a=>a.bufferView===i),a=refs[0]
    const stride=a&&raw.length/a.count
    const mode=v.target===34962?"ATTRIBUTES":v.target===34963?"INDICES":null
    const supported=mode==="ATTRIBUTES"?stride%4===0&&stride<=256:[2,4].includes(stride)
    if(!mode||!supported||refs.length!==1||a.byteOffset||a.sparse||v.extensions||
       (v.byteStride&&v.byteStride!==stride)){
      v.byteOffset=append(raw);continue
    }
    const compressed=enc.encodeGltfBuffer(raw,a.count,stride,mode)
    const check=new Uint8Array(raw.length)
    dec.decodeGltfBuffer(check,a.count,stride,compressed,mode)
    assert.equal(Buffer.compare(raw,check),0,"Meshopt round trip failed")
    if(compressed.length>=raw.length){v.byteOffset=append(raw);continue}
    v.buffer=1
    v.extensions={[ext]:{buffer:0,byteOffset:append(compressed),byteLength:compressed.length,
      byteStride:stride,count:a.count,mode}}
    saved+=raw.length-compressed.length
  }
  const original=j.buffers[0].byteLength
  j.buffers=[{byteLength:size}]
  if(saved>0){
    j.buffers.push({byteLength:original,extensions:{[ext]:{fallback:true}}})
    ;(j.extensionsUsed??=[]).push(ext)
    ;(j.extensionsRequired??=[]).push(ext)
  }
  let json=Buffer.from(JSON.stringify(j))
  json=Buffer.concat([json,Buffer.alloc((-json.length)&3,32)])
  const data=Buffer.concat([Buffer.from("glTF"),Buffer.alloc(12),Buffer.from("JSON"),json,
                           Buffer.alloc(4),Buffer.from("BIN\0"),...chunks])
  for(const [i,v] of [[4,2],[8,data.length],[12,json.length],[20+json.length,size]])data.writeUInt32LE(v,i)
  const stops=fs.existsSync("lifts.json")?JSON.parse(fs.readFileSync("lifts.json","utf8")):[]
  assert(Array.isArray(stops)&&new Set(stops.map(s=>s.id)).size===stops.length,"Duplicate lift IDs")
  for(const {id,view,to,label} of stops){
    assert(typeof id==="string"&&/^[A-Za-z0-9_-]+$/.test(id)&&typeof view==="string"&&
      j.nodes.filter(n=>n.camera!=null&&n.name===view).length===1,"Check lift ID and camera node")
    assert(typeof to==="string"&&/^(?:\.\.?\/|[A-Za-z0-9_-]+\/)+$/.test(to)&&
      typeof label==="string"&&label.trim(),"Use a relative directory and a destination label")
  }
  const gz=gzipSync(data,{level:8})
  return {file:emit("room",".bin",gz),length:gz.length,stops:stops.map(({id,view,to,label})=>({id,view,to,label}))}
}
```

### review.py

```python
# file: review.py
from pathlib import Path
import bpy,json,numpy as np
from mathutils import Matrix, Quaternion, Vector
s=bpy.context.scene
tr=json.load(open("track.json"))
out=Path("qa")
out.mkdir(exist_ok=True)
cam=next(o for o in s.objects if o.type=="CAMERA" and o.data.name=="Walk")
s.timeline_markers.clear()
cam.animation_data_clear()
s.camera=cam
s.render.image_settings.file_format="PNG"
s.cycles.samples=6
indices=np.linspace(0,len(tr["T"])-1,min(10,len(tr["T"])),dtype=int)
for n in indices:
    x,y,z,i,j,k,r=tr["raw"][n]
    cam.location=(x,y,z)
    cam.rotation_quaternion=(r,i,j,k)
    bpy.context.view_layer.update()
    s.render.filepath=str((out/("%06d.png"%tr["T"][n])).resolve())
    bpy.ops.render.render(write_still=True)
```

### pairs.py

```python
# file: pairs.py
from pathlib import Path
import json,cv2,numpy as np
tr=json.load(open("track.json"))
pano=tr.get("model")=="EQUIRECTANGULAR"
w,h=tr["wh"]
f,cx,cy,k=(w/2,w/2,h/2,0) if pano else tr["cam"]
if pano:
    y,x=np.mgrid[:h,:w]
    a,b=x+.5-cx,y+.5-cy
    mapx=(w*(.5+np.arctan2(a,f)/(2*np.pi))-.5).astype("f")
    mapy=(h*(.5+np.arctan2(b,np.hypot(a,f))/np.pi)-.5).astype("f")
# COLMAP puts the top-left pixel center at (0.5,0.5), OpenCV at (0,0).
K=np.array([[f,0,cx-.5],[0,f,cy-.5],[0,0,1.]])
for n in tr["T"]:
    path=Path("qa/%06d.png"%n)
    if not path.exists(): continue
    im=cv2.imread("sm/s%06d.jpg"%n)
    assert im is not None
    if pano:
        im=cv2.remap(im,mapx,mapy,cv2.INTER_LINEAR,borderMode=cv2.BORDER_WRAP)
    else:
        im=cv2.undistort(im,K,np.array([k,0.,0.,0.]),None,K)
    render=cv2.imread(str(path))
    assert im.shape==render.shape
    blend=cv2.addWeighted(im,.5,render,.5,0)
    assert cv2.imwrite(str(path.with_suffix(".jpg")),np.hstack([im,blend,render]))
```

### annotate.html

```html
<!doctype html>
<meta charset="utf-8"><title>RGB · 地标标注</title>
<style>
body{background:#172024;color:#eee;font:15px system-ui;margin:1.5rem}
canvas{display:block;max-width:100%;margin:1rem 0;cursor:crosshair}
textarea{width:100%;font:14px monospace}input,select,button{padding:.4rem}
</style>
<input id="files" type="file" multiple accept=".jpg">
<select id="frame"></select>
<label>点名 <input id="mark" value="A" size="10"></label>
<button id="undo">撤销</button>
<p>选择多张抽帧，在同一点上单击。换帧时点名保持不变。同名同帧再次单击会更新。复制下方 JSON 到 pixels 字段。刷新前保存。</p>
<canvas id="view" width="1" height="1"></canvas>
<textarea id="result" rows="7" readonly>{}</textarea>
<script>
const get=id=>document.getElementById(id)
const view=get("view"),frame=get("frame"),ctx=view.getContext("2d")
let files=[],points=[],image=null,seq=0
get("files").onchange=e=>{
 files=Array.from(e.target.files).filter(f=>/^s\d{6}\.jpg$/.test(f.name)).sort((a,b)=>a.name.localeCompare(b.name))
 frame.replaceChildren(...files.map((f,i)=>new Option(f.name,i)))
 loadFrame()
}
async function loadFrame(){
 let t=++seq
 image?.close()
 image=null
 ctx.clearRect(0,0,view.width,view.height)
 if(!files.length)return
 let img=await createImageBitmap(files[+frame.value])
 if(t!==seq){img.close();return}
 image=img
 view.width=img.width
 view.height=img.height
 draw()
}
frame.onchange=loadFrame
const sample=()=>Number(files[+frame.value].name.slice(1,-4))
function draw(){
 let pixels=Object.create(null)
 if(image)ctx.drawImage(image,0,0)
 for(let [name,n,u,v] of points){
   let rows=pixels[name]??=[]
   let i=rows.findIndex(r=>r[0]===n)
   rows[i<0?rows.length:i]=[n,u,v]
 }
 for(let [name,rows] of Object.entries(pixels))for(let [n,u,v] of rows){
   if(!image || n!==sample())continue
   ctx.strokeStyle="#ff542d"
   ctx.lineWidth=3
   ctx.beginPath()
   ctx.arc(u,v,7,0,2*Math.PI)
   ctx.stroke()
   ctx.font="bold 20px system-ui"
   ctx.fillStyle="yellow"
   ctx.fillText(name,u+9,v-9)
 }
 get("result").value=JSON.stringify(pixels)
}
view.onpointerdown=e=>{
 if(e.button!==0)return
 let name=get("mark").value.trim()
 if(!image||!name)return
 const b=view.getBoundingClientRect()
 const x=(e.clientX-b.left)*view.width/b.width,y=(e.clientY-b.top)*view.height/b.height
 points.push([name,sample(),+x.toFixed(2),+y.toFixed(2)])
 draw()
}
get("undo").onclick=()=>{points.pop();draw()}
</script>
```
