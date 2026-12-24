# 新场景从哪里开始

## 输入与相机

准备一段连续的等距柱状全景视频、一组按时间排序的注册相机、对应的原片解码帧号，以及同坐标系的三阶球谐 PLY 或带 RGB 的稀疏点。当前训练代码针对 3840 × 1920 编写。其他分辨率先保存原件，再按相同球面覆盖缩放工作副本，保持原始帧号。镜头切换或不同楼层分开处理。拼接缝、滚动快门、运动模糊和快门曝光会直接影响可复原的细节。

有视频但缺少相机时，可使用[全景 SfM 与尺度对齐流程](https://hongyuding.site/skills/#rgb-video-to-sim)中的第 2.1、2.2 和 4 节。已有等价输入可直接跳过。对照门牌方向、左右顺序、相机高度与重访点。尺度来自画面估算时记录假设。若无法从一段纯旋转视频确定深度，说明缺口并要求带平移视差的素材。

- metric.npz 需含 C，形状 N × 3，世界坐标相机中心。R 为 N × 3 × 3 的 OpenCV 世界到相机旋转。坐标以米为单位、Z 向上。相机轴右、下、前。若使用点云初始化，提供 P 和 RGB 两个 M × 3 数组，颜色取值 0 至 255，另可提供观测数 N 和重投影误差 E。
- frames.json 是与 C 逐行对应的零基原视频帧号数组，例如 `[3,18,33,48,63]`。先用提取日志与 PTS 映射到解码顺序，再和原始抽帧缩略图逐帧核对。注册丢帧时只保留已解算的行。不能把抽帧后的序号、COLMAP 图像 ID 或播放秒数当原帧号。相邻下标至少差 2，以便插值取中间帧。
- 图像像素中心取 x+0.5、y+0.5。全景经度为 2π((x+0.5)/W−0.5)，纬度为 π((y+0.5)/H−0.5)，纵轴向下，水平循环。相机内方向为 (cos纬度 sin经度, sin纬度, cos纬度 cos经度)。同一时刻的所有切面共用同一个 C。
- 训练前在全程均匀选代表性时刻，另覆盖玻璃、低纹理和暗场。--hold 传入已注册相机的行号。留出期间生成四个测试方向，不为该时刻生成训练方向。相邻时刻仍可能很接近，另留一段新路线有助于判断泛化。

## 可执行的静态起点

按 reproduction.md 配环境。以下示例的 2、19、41 为注册行号示意，改成自己的分组。先在短时间窗核对几何、帧序和显存。用 --initial 传入已对齐、顺序正确的 SH3 模型效果更可控。省略该参数会按近邻距离和稀疏点颜色生成高斯种子。稀疏点起步属实验路径，覆盖较差的初始点云易留下空洞。

```bash
S="$PWD/panorama-to-3dgs/scripts"
python "$S/new_scene.py" --poses metric.npz --frames frames.json --video stitched.mp4 --initial aligned.ply --hold 2 19 41 --out room-job
cd room-job/v3
python prepare.py room
python fit.py room 6
python refine.py room 3
cd ../v4
ln -s ../v3/room-finish.ply room-finish.ply
python model.py room finish
```

prepare.py 对轨迹插值，裁 1232 × 1100 切面并改变朝向。fit.py 拟合训练用的低频位移、共享曝光和 SH3，按反复出现的高梯度细分。refine.py 用更小学习率收尾。整组数据可能驻留显存，预算不足时先分区再拼接或按帧加载。验证图为 896 × 800，逐视角分数在 room-finish-hold.json，首三列依次为视图名、PSNR 和 SSIM。逐组核对画质，先修复镜像、尺度、相机顺序和失准问题。

## 可选的原生球面阶段

这部分依赖外部 CUDA 源码与权重。仅重做归档的最后一轮时可跳过。安装到独立工作副本，记录以下版本及编译参数，遵守各自许可。

- [PFGS360](https://github.com/zcq15/PFGS360/tree/e79413f767d164c4228f7f4fc686e0a4dba66d78) 提供 nerfstudio360 的球面深度包装。
- [gsplat360](https://github.com/zcq15/gsplat360/tree/5a2f81524a91db4b340e78e5d3c41ba2be9e091f) 提供原生球面光栅化。标准 gsplat 单独用于透视训练和验证。
- [UniK3D](https://github.com/lpiccinelli-eth/UniK3D/tree/29f7862f3c3ee79c53ef0153dfc901ce511df575) 和 [ViT-S 权重](https://huggingface.co/lpiccinelli/unik3d-vits) 用于径向距离估计。range_prior.py 离线运行，先准备好本地权重与配置。

在 gsplat360 独立源码目录执行 `python setup.py build_ext --inplace`，让 TORCH_EXTENSIONS_DIR/v4/gsplat360 指向该工作副本的已编译 Python 包。将 TORCH_EXTENSIONS_DIR/v4、PFGS360 和 UniK3D 的源码根目录放入 PYTHONPATH，确保能导入 gsplat360 和 nerfstudio360.thirdparty.monocular_depth_unik3d。原实验在 v4/lpiccinelli/unik3d-vits 放置本地权重目录。center.py 对该版本的工作副本补偿半像素，只有 XZ_CENTER=1 时生效。其他版本先查像素约定，避免重复校正。

在上一步的 room-job/v4 中运行下列命令。原生球面优化与标准透视验证分进程，避免同名 CUDA 类型冲突。

```bash
python frames.py room
python range_prior.py vits room
python center.py
python calibrate.py vits room
python support.py vits room
python refit.py room vits sphere 4
python model.py room sphere
python stereo.py room sphere
python polish.py room 3
python model.py room polish
python coverage.py room
```

深度输入为 0 到 255 的 RGB，启用网络内归一化，球面预测按每帧中位比例对齐。光流残差用于鲁棒的六自由度估计与低频校正。stereo.py 沿射线试 25 个距离，前后六个邻居中至少四个支持且两侧都有支持才补点。没有足够的邻帧和可用候选时跳过补点，保留已有模型。coverage.py 用透视相机抑制近处大块透明高斯。选择在同一验证组和漫游中实际更好的版本。

## 迁移局部精调

若有同坐标系 GLB，可用 trimesh 和 embreex 求每条射线首次命中表面的距离。按 glTF 的 Y 向上转换到世界 Z 向上，先检查是否已转换。以下命令在 room-job/v4 中执行。

```bash
python "$S/geometry.py" --glb /path/to/Room.glb --cal room-cal-vits.npz --out ../room-geo.npz
```

第五版的 v5 脚本是两楼层实例，run.py refine 校验固定资产。迁移到新场景时在工作副本中修改下列位置。没有足够证据的分支可保留关闭状态。

| 模块 | 需要替换的场景参数 |
|---|---|
| decode、focus | 轨迹行号、额外采样时段、局部相机方向。确保原始留出帧始终排除 |
| tidi、zones | 把几何单位、空间盒、过渡距离和高斯尺度限制改为本场景数值 |
| light、review、v5-pure.js | 从训练时段确定开灯、关灯或不同曝光区间，同步评估与浏览器的状态条件 |
| mirror、v5-layers.js | 反射平面法线、位置、有效边界、相机侧别与镜像源范围。调整两侧平面相交算法 |
| v5-pack.mjs、viewer | 替换机位、路线、楼层名称、状态、入口及电梯目标。单层不要保留旧跳转 |

静态模型可用本包的 viewer/encode.mjs 将 SH3 PLY 编码为 SPZ，再用 viewer/spz.py 恢复高阶球谐的完整字节量化。需先在 viewer 的独立副本运行 npm ci。转换后检查高斯数量、顺序和同机位差异。没有几何依据时不应从缺失画面臆造表面。
