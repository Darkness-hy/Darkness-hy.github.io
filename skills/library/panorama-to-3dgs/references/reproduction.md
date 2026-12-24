# 第五版复现

## 文件与执行环境

以下示例的 S 是解压后脚本目录的绝对路径，R 是还原的成果目录，K 是私有包的 private 目录，V 是存放两段原始 MP4 的目录。请保留输入目录，训练工作区通过符号链接只读引用输入文件。Linux 训练机在本地磁盘运行，毋需向第三方上传任何文件。

| 操作 | 依赖 | 输出 |
|---|---|---|
| restore、verify | Python 3.9 以上标准库、对应 ZIP 及旁边的 SHA-256 文件 | 校验后的原文件及分组分数 |
| check-kit | 加 NumPy | 校验相机索引、帧数、深度与留出时刻 |
| pack | 加 Node 22、npm，重训 PLY 路径还用 plyfile | site 下的两份单页及简易入口 |
| replay | Linux、CUDA、PyTorch、gsplat、SciPy、OpenCV、plyfile | 原生重渲染、误差热图、compare.csv |
| refine | 同上，加 FFmpeg 和 ffprobe | 分阶段 PLY、状态、验证表和可选短片 |

参考环境为 Linux、Python 3.10、PyTorch 2.7.1 + cu126、gsplat 1.5.3、NumPy 1.24.4、SciPy 1.14.1、plyfile 1.1.3。实测机器可用显存约 48 GiB，未验证较小显存的全量缓存。安装编译工具、匹配 PyTorch 的 CUDA 工具链和 Ninja。分配约 60 GiB 可用工作空间，另计原始资料和输出。两个楼层解码缓存合计约 35 GiB。本包把缓存写入各自的新任务目录。

```bash
python3.10 -m venv .venv
source .venv/bin/activate
python -m pip install torch==2.7.1 torchvision==0.22.1 --index-url https://download.pytorch.org/whl/cu126
python -m pip install numpy==1.24.4 scipy==1.14.1 opencv-python-headless==4.11.0.86 plyfile==1.1.3 ninja==1.11.1.1 gsplat==1.5.3
python -c "import torch,gsplat,cv2,scipy,plyfile; print(torch.__version__,gsplat.__version__,torch.cuda.is_available())"
ffmpeg -version
ffprobe -version
```

使用已有兼容环境时可跳过安装。旧环境同时装有多个 OpenCV 分发包，干净环境只装 headless 一种。Node 参考版本 22.20.0。pack 在独立目录按 package-lock.json 运行 npm ci，锁定 Spark 2.4.0、Three.js 0.187.0、esbuild 0.28.2。断网时可用 `--modules /绝对路径/node_modules` 指向同一平台上按锁文件安装的依赖。打包完成后浏览器无需联网。

## 三条可独立使用的路径

### 1. 恢复精确成品

按 SKILL.md 解压，检查清单后打开原始 index.html。对照原图、预览片、20 个展示预设、92 个留出方向和误差图都在成果包中。复现包是独立的训练起点。两份 ZIP 的散列及包内每个文件的散列都应通过检查。

```bash
S="$PWD/panorama-to-3dgs/scripts"
R="$PWD/restored/成果"
K="$PWD/inputs/private"
python3 "$S/run.py" verify --result "$R"
python3 "$S/run.py" check-kit --kit "$K"
python3 "$S/run.py" pack --kit "$K" --result "$R" --out viewer-build
```

pack 从冻结 SPZ、状态增量和机位重新生成两份 HTML，输出文件是否与原件逐字节一致。打包工具、依赖版本或平台变化可能造成二进制差异。要精确交付第五版总览请使用原件。重打包只生成简易入口。

### 2. 在 CUDA 重测原始 PLY

```bash
python "$S/run.py" replay --kit "$K" --result "$R" --out replay
```

replay 将成品的基础 PLY、镜面与光照数据挂接到新工作目录，调用 v5/review.py。没有训练和原片依赖。读取 replay/compare.csv，检查按楼层和机位匹配的差异。脚本会打印两项指标相对冻结结果的最大绝对偏差。逐项检查显著差异的方向、模型散列、像素半格、颜色空间、抗锯齿和驱动。不要用测试图像再拟合相机或曝光。加 --film 可渲染两段 1080p、24 fps 静音短片，十四层短片使用基础照明。

### 3. 重做最后一轮训练

```bash
V="$PWD/videos"
python "$S/run.py" refine --kit "$K" --videos "$V" --out retrain --film
python "$S/run.py" pack --kit "$K" --trained retrain --out preview
```

预期输入为 insta360-v1.MP4 和 insta360-v2.MP4。脚本匹配源文件散列，只重封装视频轨。重做本轮不需要下载早期的球面 CUDA 内核或深度网络。程序用相同检查点、真实帧号与时间窗，逐阶段生成下列产物。

1. lens.py 用第四版非留出帧的残余光流和径向距离拟合两投影中心的近似残差。decode.py 使用对齐轨迹插值，在目标区间加密，剔除原始留出帧。十四楼 895 个时刻，一楼 738 个。
2. tidi.py 基于重要性、几何与可见性控制剔除。focus.py 以 1160 × 992、焦距 558 的切面训练 3 轮，曝光增益限制为 ±12%。仅当透明度超过 0.9、深度在 0.7 到 10 之间且相对差小于 6% 时施加弱先验。zones.py 按空间及高斯半径平滑合并更新。
3. light.py 在两个时段学习稀疏颜色增量。mirror.py 训练镜像高斯的附加辐射。再调用 review.py，保持渲染与选型分开。结果在 retrain/v5 下，基础模型名以 -zones.ply 结尾。
4. pack 将 PLY 编码为 SPZ v3，修正三阶球谐的系数量化后打包。检查两楼电梯往返、手动切换光照、反射开关及特殊机位。与冻结结果比较画面和分数，复训无需达到文件级一致。

## 数据合同

- v2 的 JSON 中 frame 是原视频解码序号，hold 是注册机位的下标，R 是世界到相机旋转，eye 是世界坐标中心。相机局部右、下、前，世界 Z 向上。V 的旋转为 R，平移为 −R C。原轨迹约每秒两个位置，光照状态用轨迹下标判定。
- v4 的 real.ply 为四版最终起点。每行有 62 个小端 float32。按位置 3、占位法线 3、球谐 DC 3、高阶分通道 45、透明度 logit 1、对数尺度 3、四元数 wxyz 4 排列。cal-vits.npz 中有帧序、位姿、尺度比、六自由度校正和残差流。depth-vits.npy 是 512 × 1024 径向距离。
- v5 的 geo.npz 是每个基础机位的 128 × 256 Blender 射线距离。hold 目录是 896 × 800 的固定无损实拍图。input 的 cameras.json 决定取景。viewer 内的相机数据决定前端路线。两组相机用途不同。
- dim.bin 和 hall.bin 每条为 uint32 高斯下标、三个 int8 增量和一字节填充，增量单位 1/128。mirror.bin 每条 8 个 float32，依次为三维位置、尺度、平面编号和 RGB。不可对基础高斯重排后直接套用原状态。
- 一层静态 2,777,215 个高斯，另有 26,130 个近似反射高斯。十四层静态 3,251,752 个高斯。两层共 6,028,967 个基础高斯。核对原件时可用这些计数，重新训练或新场景应按实际输出统计。
