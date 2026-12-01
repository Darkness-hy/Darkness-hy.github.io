---
name: robot-camera-calibration
description: Platform-agnostic dual-arm and single-arm robot RGB-D camera calibration standard, solver blueprint, remote web visualization UI design, runtime consumption contract, and validation runbook. Use when designing, implementing, executing, debugging, or verifying checkerboard camera intrinsics check/override, RGB-D depth alignment and inverse-disparity depth_corr fitting, fixed head/external camera extrinsics (Eye-to-Hand), wrist camera hand-eye calibration (Eye-in-Hand AX=XB, known-board method, and coupled multi-camera Bundle Adjustment), incremental drift refit, or browser-based calibration capture/diagnostic frontends. Trigger on camera-calibration、hand-eye、eye-in-hand、eye-to-hand、depth_corr、bundle adjustment、棋盘格、相机标定、手眼标定、深度修正.
keywords:
  - camera-calibration
  - rgbd
  - hand-eye
  - eye-in-hand
  - eye-to-hand
  - bundle-adjustment
  - chessboard
  - depth-corr
  - 相机标定
  - 手眼标定
  - 深度修正
packageType: instruction-skill
instructionOnly: true
metadata:
  version: 1.0.0
---

# 机器人 RGB-D 相机标定通用工程规范（Robot Camera Calibration）

本技能沉淀了一套跨平台可复用的**标准棋盘格 RGB-D 相机标定全链路规范**，兼顾两类场景：
1. **代码与前端开发**：在新仓库从零编写标定求解器、远程可视化采集前端、运行时相机消费包装器与离线合成自检；
2. **现场标定与排障**：按依赖顺序执行采样、门控验收、增量重拟合与故障定位。

---

## 1. 适用边界与前置依赖

### 1.1 聚焦范围（Camera-Only Core）
- **纳入本规范**：单/多相机内参验证与覆盖（`K_override` / `dist_override`）、深度尺度/RGB-D 对齐核验与二次视差修正（`depth_corr`）、固定外参（Eye-to-Hand）、腕部手眼（Eye-in-Hand）、多相机联合 Bundle Adjustment、轻量增量漂移重拟合、远程可视化采集 UI、运行时重采样/去畸变消费契约与合成端到端自检。
- **不在此展开**：任务级在线物体/容器局部校准；特定硬件的 CAD 轮廓 ICP 或定制探针触碰几何推导。

### 1.2 前置耦合依赖（标定相机前必须已满足）
腕部手眼与固定外参强依赖机器人运动学链与配置门控，启动相机标定前须确认：
1. **FK 与关节零位/符号一致**：策略或标定程序自算 FK（正运动学）必须与控制器内部关节方向（`joint_sign`）和零位偏移（`joint_offset_rad`）一致；单关节微动测试方向正确，多姿态末端偏差 ≤ 2 mm。
2. **底座/桌面/TCP 先验可用或同步约束**：
   - 若直接用固定参考系下的棋盘格做腕部手眼或联合 BA，需保证已知 `base_T_world` 与 `table_z`（至少误差量级清楚，或由外参标定阶段同步解出）。
   - 全流程中涉及机械臂自动运动时，**必须先过运动学限位余量与桌面/双臂碰撞安全层检查**。
3. **硬件通道与串口/USB 独占确认**：停掉任何后台 HMI / 相机预览守护进程，避免多进程抢占 USB/ROS2 图像流；确认深度相机与主机直连且满足 USB 3.x 带宽。

### 1.3 标准标定板物理约束
| 参数 | 要求与原因 |
|---|---|
| 网格形状 | **必须使用非正方形内角点网格**（`inner_cols != inner_rows`，如 `12×9` 方格 = `11×8` 内角点）。正方形网格存在 90° 旋转四重歧义。 |
| 黑白奇偶 | 推荐外圈方格数为**一奇一偶**（如 `12×9`），对角外侧方格黑白相反，可纯靠灰度破除 180° 翻转歧义。 |
| 物理尺寸 | 实测连续 ≥ 5 格总长反算单格边长 `square_mm`（避免打印缩放误差）；测量并记录板厚 `thickness_mm`（桌面高度 = 板面高度 − 板厚，漏填会引入整倍板厚系统误差）。 |
| 平整与材质 | 刚性哑光平板（翘曲 ≤ 0.5 mm），强反光塑料/亮面纸会严重恶化被动双目深度空洞与亚像素角点精度。 |

---

## 2. 坐标系契约与角点消歧

### 2.1 统一变换语义与四大坐标系
所有 4×4 齐次矩阵遵循 **`T_a_b` = 坐标系 `b` 在坐标系 `a` 中的位姿**（即 `p_a = T_a_b @ p_b`）：
- **`world`（世界系）**：`+Z` 竖直向上，桌面位于 `z = table_z`，机器人基座面向 `+Y`，左右对称分布于 `(-X, -Y)` 与 `(+X, -Y)`。
- **`vlink6`（虚拟末端法兰）**：为隔离不同品牌机械臂原生末端的轴向差异，统一定义虚拟法兰：`+X` 为夹爪接近方向（Approach），`+Y` 为手指开合方向，`+Z` 满足右手系。由各机器人 `RobotSpec` 用固定旋转矩阵映射原生 link6。
- **`cam_cv`（OpenCV 光学系）**：`+X` 向右，`+Y` 向下，`+Z` 沿光轴朝前。**标定文件（`calib_config.json`）中全部外参与手眼矩阵均以 OpenCV 约定存储**（如 `head_T_cam2world_cv`、`wrist_T_vlink6_cam_cv`）。
- **`cam_usd`（渲染/仿真外参系）**：若下游感知或仿真引擎使用 `+Y` 向上、`-Z` 朝前的 USD 相机约定，运行时按以下公式固定转换，严禁在标定文件中混存 USD 矩阵：
  ```python
  CV2USD = np.diag([1.0, -1.0, -1.0, 1.0])
  T_world_cam_usd = T_world_cam_cv @ CV2USD
  ```
- **`board`（棋盘格系）**：原点在第一个内角点（或网格几何中心，须全链路统一），`X` 沿行方向，`Y` 沿列方向，`+Z` 指向板内（平放朝上时 `+Z_board` 指向桌面下方，与相机 `+Z_cam` 同向）。

### 2.2 180° 翻转与手性歧义消歧（可移植模板）
OpenCV `findChessboardCornersSB` 对非正方形网格仍可能输出翻转 180° 的角点顺序，在跨相机（头相机 vs 腕相机）或跨视角匹配时必须统一角点编号：

```python
import cv2
import numpy as np

def inv_T(T: np.ndarray) -> np.ndarray:
    R = T[:3, :3]
    t = T[:3, 3]
    out = np.eye(4, dtype=np.float64)
    out[:3, :3] = R.T
    out[:3, 3] = -R.T @ t
    return out

def detect_board_canonical(
    rgb: np.ndarray,
    cols: int,
    rows: int,
    even_odd_parity: bool = True,
) -> np.ndarray | None:
    """
    通用棋盘格检测与规范化排序（返回 (N, 2) float64，失败返回 None）：
    1. 优先用 CALIB_CB_EXHAUSTIVE | CALIB_CB_ACCURACY 的 SB 检测器；失败回退传统角点 + cornerSubPix。
    2. 强制 2D 图像手性 cross(dx, dy) > 0（保证 +Z_board 始终背向相机朝内）。
    3. 当棋盘外圈方格数为一奇一偶（如 12x9 格 -> 11x8 内角点）时，利用对角外方格亮度差消除 180° 翻转。
    """
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY) if rgb.ndim == 3 else rgb
    ok, c = cv2.findChessboardCornersSB(
        gray, (cols, rows),
        cv2.CALIB_CB_NORMALIZE_IMAGE | cv2.CALIB_CB_EXHAUSTIVE | cv2.CALIB_CB_ACCURACY,
    )
    if not ok or c is None or len(c) != cols * rows:
        ok, c = cv2.findChessboardCorners(
            gray, (cols, rows), cv2.CALIB_CB_ADAPTIVE_THRESH | cv2.CALIB_CB_NORMALIZE_IMAGE
        )
        if not ok or c is None or len(c) != cols * rows:
            return None
        c = cv2.cornerSubPix(
            gray, c, (5, 5), (-1, -1),
            (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 50, 1e-4),
        )
    pts = c.reshape(rows, cols, 2).astype(np.float64)
    dx = pts[0, 1] - pts[0, 0]
    dy = pts[1, 0] - pts[0, 0]
    if float(dx[0] * dy[1] - dx[1] * dy[0]) < 0.0:
        pts = pts[::-1, :, :].copy()
    if even_odd_parity:
        H, W = gray.shape
        def _outer_val(p00, p10, p01) -> float:
            q = p00 - 0.5 * (p10 - p00) - 0.5 * (p01 - p00)
            u, v = int(round(q[0])), int(round(q[1]))
            if 3 <= u < W - 3 and 3 <= v < H - 3:
                return float(np.mean(gray[v - 2 : v + 3, u - 2 : u + 3]))
            return -1.0
        v_tl = _outer_val(pts[0, 0], pts[0, 1], pts[1, 0])
        v_br = _outer_val(pts[-1, -1], pts[-1, -2], pts[-2, -1])
        if v_tl >= 0 and v_br >= 0 and v_br > v_tl:
            pts = pts[::-1, ::-1].copy()
    return pts.reshape(-1, 2)

def solve_pnp_with_prior(
    objp: np.ndarray,
    corners: np.ndarray,
    K: np.ndarray,
    dist: np.ndarray | None,
    prior_T_cam_board: np.ndarray | None = None,
) -> tuple[np.ndarray | None, float, np.ndarray]:
    """
    通用 PnP + 先验 180° 消歧（若网格不满足一奇一偶奇偶性，必须传入 prior_T_cam_board）：
    用 SOLVEPNP_IPPE + solvePnPRefineLM，分别评估正序与逆序角点并选与先验 X 轴点积最大者。
    """
    d = np.zeros(5, dtype=np.float64) if dist is None else np.asarray(dist, dtype=np.float64)
    best = None
    for cand in (corners, corners[::-1].copy()):
        ok, rv, tv = cv2.solvePnP(objp, cand, K, d, flags=cv2.SOLVEPNP_IPPE)
        if not ok:
            continue
        rv, tv = cv2.solvePnPRefineLM(objp, cand, K, d, rv, tv)
        proj, _ = cv2.projectPoints(objp, rv, tv, K, d)
        rms = float(np.sqrt(np.mean(np.sum((proj.reshape(-1, 2) - cand) ** 2, axis=1))))
        T = np.eye(4, dtype=np.float64)
        T[:3, :3] = cv2.Rodrigues(rv)[0]
        T[:3, 3] = tv.reshape(3)
        score = float(T[:3, 0] @ prior_T_cam_board[:3, 0]) if prior_T_cam_board is not None else float(T[0, 0])
        if best is None or score > best[0]:
            best = (score, T, rms, cand)
    if best is None:
        return None, float("inf"), corners
    return best[1], best[2], best[3]
```

---

## 3. 静态采集契约与标定可视化前端设计蓝图

### 3.1 零硬件同步的静态采样契约
对于无硬件外触发同步的 RGB-D 与机械臂系统，绝对禁止边动边采。通过**静止门控 + 缓冲排空**从构造上保证时空同步：
1. 记录点击时刻 `t0`，读取所有相关臂的起始关节角 `q_before`；
2. 等待**晚于 `t0` 且跳过至少 `N>=2` 帧的全新图像**（丢弃相机 SDK / ROS2 缓冲区内滞留旧帧；多帧中值滤波可用于静态平均降噪，RGB 取最后一帧或中值，深度按有效掩码逐像素取 `nanmedian`）；
3. 再次读取关节角 `q_after`，若 `max(|q_after - q_before|) > still_rad`（推荐 `0.002 rad ≈ 0.11°`）则**拒绝保存并提示重试**；
4. 样本持久化规范（单文件 `.npz` + `meta` JSON）：
   - `img_<cam>` (uint8 RGB), `depth_<cam>` (float32, **单位 m**), `K_<cam>` (3×3), `dist_<cam>`, `t_<cam>`
   - `q_<arm>` (策略空间弧度), `q_raw_<arm>` (SDK 原始弧度), `t_q`
   - **非破坏性撤销（Undo）**：撤销样本只重命名为 `.npz.discarded`（并保留原因后缀如 `.discarded_occluded`），禁止直接 `rm`，方便离线复盘误删与异常排查。

### 3.2 远程无头标定可视化前端通用架构（Web UI Blueprint）
工控机通常无显示器，运行 OpenCV GUI（`cv2.imshow`）会因无 X11/Display 崩溃。在新项目中构建标定前端时，统一采用 **零外部前端依赖的 Python 单文件 Web 服务**，监听 `127.0.0.1:<port>` 并通过 SSH 隧道（`ssh -N -L 8770:127.0.0.1:8770 user@robot`）在本机浏览器操作：

```text
[相机线程 CamWorker]                     [HTTP 服务 ThreadingHTTPServer]
  ├─ _read(): 独占读帧 + 断线3s自动重开      ├─ GET  /            -> 单页 HTML+CSS+JS（暗色自适应，大按钮，空格快捷键）
  └─ _detect(): 降采样640px FAST_CHECK     ├─ GET  /stream/<c>  -> multipart/x-mixed-replace MJPEG 实时叠加流
                                          ├─ GET  /api/state   -> 700ms 轮询状态JSON（覆盖率/倾角/静止灯/误差/报错）
[机械臂只读接口 control=False] ───────────┼─ POST /api/save    -> 静止门控存帧 + 更新4x4覆盖网格
                                          └─ POST /api/undo    -> 重命名为 .discarded + 重建网格状态
```

#### 前端核心交互与可视化要素（必须包含）
1. **实时预览与 4×4 空间覆盖热力格**：
   - 后台检测线程对帧降采样至宽 ~640 px 并使用 `CALIB_CB_FAST_CHECK` 保证 10+ FPS 流畅预览（正式保存时再在原图跑高精度 `detect_board_canonical`）。
   - 将图像均分为 4×4 网格，未覆盖格绘制红框，已采集有效角点覆盖的格半透明绿色填充（`addWeighted` 0.18）；UI 实时高亮 `cov >= 12/16` 与倾斜角范围 `tilt_min° ~ tilt_max°`（目标 `0° ~ ±45°`）。
2. **目标摆放引导框（Placement Overlay）**：
   - 已知先验或已标定固定相机外参时，将期望的桌面棋盘格四角点与中心点投影到实时画面绘制橙色虚框（如目标位置 `C` / `L` / `R`），实时计算当前检测到棋盘格中心相对目标的偏差（`dx_cm`、`dy_cm`、`yaw_deg`），在 `±3 cm / ±5°` 内显示绿色 `✓`。
3. **防遮挡误报的桌面防移监控（Board-Shift Watchdog）**：
   - 在必须保证棋盘格固定不动的阶段（如手眼、外参多视角采集），后台线程每 2 秒重检一次固定相机中的棋盘格。
   - **关键坑点**：机械臂或人手从板上方掠过时，角点检测可能出现少数角点跳变（实测单点最大偏移可达 15 px，但板子根本没动）。因此**禁止用 `max` 偏移报警**！必须：
     1. 仅采信重投影误差 `pnp_rms <= 0.6 px` 的干净帧；
     2. 计算所有角点相对参考帧像素位移的 **中位数（`median`）**；
     3. 只有**连续两次**检测中位数偏移均超过 `1.5 px`（即 `min(hist[-2:]) > 1.5`）才触发板移动锁定报警。
4. **CamWorker 核心线程与断线自愈模板**：

```python
import threading, time, cv2
import numpy as np

class CamWorker:
    """单相机独占读取 + 异步快速角点预览 + USB断线自动重连"""
    def __init__(self, name: str, cam, cols: int, rows: int, reopen_fn=None):
        self.name, self.cam, self.cols, self.rows, self.reopen_fn = name, cam, cols, rows, reopen_fn
        self.lock = threading.Lock()
        self.fr, self.t, self.seq, self.err = None, 0.0, 0, ""
        self.det, self.det_t = None, 0.0
        self.alive = True
        threading.Thread(target=self._read_loop, daemon=True).start()
        threading.Thread(target=self._detect_loop, daemon=True).start()

    def _read_loop(self):
        t_bad = None
        while self.alive:
            try:
                fr = self.cam.read()
            except Exception as e:
                self.err = f"{type(e).__name__}: {e}"
                t_bad = t_bad or time.time()
                if self.reopen_fn is not None and time.time() - t_bad > 3.0:
                    try:
                        if hasattr(self.cam, "close"): self.cam.close()
                        self.cam = self.reopen_fn(self.name)
                    except Exception as e2:
                        self.err = f"reopen failed: {e2}"
                    t_bad = time.time()
                time.sleep(0.2)
                continue
            t_bad = None
            with self.lock:
                self.fr, self.t, self.seq, self.err = fr, time.time(), self.seq + 1, ""

    def _detect_loop(self):
        last_seq = -1
        while self.alive:
            with self.lock:
                fr, seq = self.fr, self.seq
            if fr is None or seq == last_seq:
                time.sleep(0.02)
                continue
            last_seq = seq
            img = np.asarray(fr["color"])
            s = min(1.0, 640.0 / img.shape[1])
            small = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
            gray = cv2.cvtColor(small, cv2.COLOR_RGB2GRAY)
            ok, c = cv2.findChessboardCorners(
                gray, (self.cols, self.rows),
                cv2.CALIB_CB_ADAPTIVE_THRESH | cv2.CALIB_CB_NORMALIZE_IMAGE | cv2.CALIB_CB_FAST_CHECK,
            )
            with self.lock:
                self.det = (c.reshape(-1, 2) / s) if ok else None
                self.det_t = time.time()

    def wait_new(self, after_t: float, skip_frames: int = 2, timeout: float = 3.0):
        t_end = time.time() + timeout
        while time.time() < t_end:
            with self.lock:
                fr, t, seq0 = self.fr, self.t, self.seq
            if fr is not None and t > after_t:
                while time.time() < t_end:
                    with self.lock:
                        fr2, _, seq2 = self.fr, self.t, self.seq
                    if seq2 >= seq0 + skip_frames - 1:
                        return fr2
                    time.sleep(0.005)
            time.sleep(0.005)
        return None
```

5. **HTTP 服务、4×4 覆盖绘制与最小前端骨架**：

```python
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

def draw_calib_overlay(
    rgb: np.ndarray, cov_grid: np.ndarray, det_corners: np.ndarray | None,
    cols: int, rows: int, target_uv: np.ndarray | None = None,
) -> bytes | None:
    """绘制 4x4 覆盖热力格 + 实时棋盘格角点 + 可选目标框，输出 JPEG 字节流"""
    im = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    H, W = im.shape[:2]
    ov = im.copy()
    for i in range(4):
        for j in range(4):
            y0, y1, x0, x1 = H * i // 4, H * (i + 1) // 4, W * j // 4, W * (j + 1) // 4
            if cov_grid[i, j]:
                cv2.rectangle(ov, (x0, y0), (x1, y1), (0, 200, 0), -1)
            cv2.rectangle(im, (x0, y0), (x1, y1), (0, 200, 0) if cov_grid[i, j] else (0, 0, 255), 2)
    im = cv2.addWeighted(ov, 0.18, im, 0.82, 0)
    if det_corners is not None:
        cv2.drawChessboardCorners(im, (cols, rows), det_corners.astype(np.float32).reshape(-1, 1, 2), True)
    if target_uv is not None:  # (5, 2): 四角点 + 中心点
        cv2.polylines(im, [np.round(target_uv[:4]).astype(np.int32)], True, (0, 140, 255), 3)
        cv2.drawMarker(im, tuple(np.round(target_uv[4]).astype(int)), (0, 140, 255), cv2.MARKER_CROSS, 32, 3)
    s = min(1.0, 960.0 / W)
    im = cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", im, [cv2.IMWRITE_JPEG_QUALITY, 72])
    return buf.tobytes() if ok else None

def make_calib_handler(session, page_html: str):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args): pass
        def _send(self, code: int, ctype: str, body: bytes):
            self.send_response(code); self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body))); self.send_header("Cache-Control", "no-store")
            self.end_headers(); self.wfile.write(body)
        def do_GET(self):
            path = self.path.split("?")[0]
            if path == "/":
                self._send(200, "text/html; charset=utf-8", page_html.encode())
            elif path == "/api/state":
                self._send(200, "application/json", json.dumps(session.state()).encode())
            elif path.startswith("/stream/") and path[8:] in session.workers:
                cam = path[8:]
                self.send_response(200)
                self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame"); self.end_headers()
                try:
                    while session.alive:
                        jpg = session.render_jpeg(cam)
                        if jpg:
                            self.wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: "
                                             + str(len(jpg)).encode() + b"\r\n\r\n" + jpg + b"\r\n")
                        time.sleep(0.1)
                except (BrokenPipeError, ConnectionResetError):
                    pass
            else:
                self._send(404, "application/json", b'{"error":"not found"}')
        def do_POST(self):
            if self.path == "/api/save":   res = session.save_static()
            elif self.path == "/api/undo": res = session.undo_last()
            else:                          res = {"ok": False, "msg": "unknown endpoint"}
            self._send(200, "application/json", json.dumps(res).encode())
    return Handler
```

- **前端交互要点**：监听 `Space` 键触发 `/api/save` 并加锁防连击（`busy=true`）；保存后立即将检测到角点写入 `cov_grid` 并同步重算；撤销重命名 `.discarded` 后从剩余文件重建 `cov_grid`，确保 UI 状态与磁盘严格一致。

6. **离线验证可视化拼图（Diagnostic Montages）**：
   - 求解完成后自动生成重投影拼图（按每张视图裁剪或缩略图拼接：先验预测用黄色圆圈、检测角点用绿色十字、优化后重投影用青色斜叉，左上角黑底白字标注 `err_px`）与 3D 深度误差前后对比统计，便于 10 秒内肉眼排查外点。

---

## 4. 通用棋盘格标定五阶段主线

> **严格顺序**：Stage 1（内参） → Stage 2（深度/对齐校验） → Stage 3（固定相机外参） → Stage 4（腕部手眼 + 联合 BA + `depth_corr`） → Stage 5（必要时增量漂移重拟合）。内参与相机安装位置无关，相机受碰撞后内参样本仍有效，但 Stage 3 & 4 必须重做。

### 4.1 Stage 1：内参验证与覆盖（Factory Check vs `K_override`）
**核心原则**：出厂内参在全量产线标定下通常远比现场 20–30 张单板自标定更稳健。**优先验证出厂参数，仅在出厂模型不达标或通信桥接丢失真实内参时写入 `K_override / dist_override`。**

1. **采集规范**：固定相机不动（或手臂固定不动），手持大板在工作距离内移动（固定远距相机 `0.4–0.9 m`，近距腕部相机 `0.25–0.45 m`，板宽占画面 40%–70%）。采集 20–30 张，要求整板入画、4×4 覆盖 ≥ 12/16 格、倾角涵盖 `0° ~ ±45°`、按保存前静止 1 秒。
2. **双指标检验**：
   - 用出厂 `K0, dist0` 对每帧跑 `solvePnP`，计算重投影 RMS 均值；
   - 在同一批样本上用 `cv2.calibrateCamera(..., K0.copy(), None, flags=cv2.CALIB_USE_INTRINSIC_GUESS)` 跑自标定，比较 `|dfx|/fx, |dfy|/fy` 与 `|dcx|, |dcy|`。
3. **常见 SDK 畸变系数坑**：
   - 部分深度相机 SDK（如某些版本的双目 SDK 对彩色流）上报畸变模型名称为 `inverse_brown_conrady`，容易让人误以为需要数值求逆转换为 OpenCV 正向 Brown-Conrady。**务必用真实棋盘格 PnP 数据交叉验证**：分别测试“原始系数直传 OpenCV”、“求逆转换”、“零畸变”和“自标定”的 PnP RMS，若原始直传最低（典型 ~0.14 px vs 错误求逆 ~0.58 px），则直接原样当 OpenCV 正向 `[k1, k2, p1, p2, k3]` 使用。
4. **零畸变针孔 `K_override`（面向固定占位 `camera_info` 或纯针孔消费端）**：
   - 当底层 ROS2/驱动未发布准确内参（或发布占位默认值），且下游感知算法严格假设无畸变针孔模型时，固定畸变系数为 0 拟合纯针孔 `K_fit` 并写入 `K_override`（`dist_override = null`）：
   ```python
   flags = (cv2.CALIB_USE_INTRINSIC_GUESS | cv2.CALIB_FIX_K1 | cv2.CALIB_FIX_K2
            | cv2.CALIB_FIX_K3 | cv2.CALIB_ZERO_TANGENT_DIST)
   rms, K_fit, _, _, _ = cv2.calibrateCamera(
       obj_pts, img_pts, (W, H), K_init.copy(), np.zeros((5, 1)), flags=flags
   )
   ```

### 4.2 Stage 2：深度尺度、RGB-D 对齐与 `depth_corr` 修正
RGB-D 感知直接用对齐深度反投影到三维世界，必须同时校验 **深度尺度（Scale）** 与 **D2C 对齐（Alignment）**，真值取自 RGB PnP 算出的角点相机坐标 `p_cam = T_cam_board @ corner_3d`（仅依靠单目 RGB 内参与刚体尺寸，与深度传感器解耦）。

1. **三项在线评估指标**：
   - **尺度误差**：在每个检测角点像素 `(u, v)` 邻域取有效深度中位数 `dz`，计算 `median(dz / p_cam[:, 2]) - 1`。
   - **平面偏移与倾角（查 D2C 错位）**：在棋盘格凸包内掩码采样所有有效深度，经 `cv2.undistortPoints` 反投影为 3D 点云 `P`；用 SVD 拟合点云平面法向 `n`，对比 PnP 板法向 `n_b` 与板平面中心 `p_b` 的法向偏移（mm）和夹角（deg）。若存在明显的边缘台阶或 > 2° 倾角，说明 RGB 与 Depth 时间未同步或 D2C 外参错位（注意排除手臂/夹爪伸入板面上方的遮挡样本！）。
   - **空洞率**：板内无效深度（`0 / NaN / Inf`）占比。被动双目（无 IR 散斑投射器）在纯白格子表面会产生较高空洞，属物理特性而非故障，此时应结合 Stage 4 近距平放数据做深度比例修正。
2. **逆视差线性/二次尺度修正 `depth_corr = [a, b]`**：
   - 物理推导：双目视差偏置 `1/z_true = (1 + a)/z_meas + b`，精确等价于 `z_meas / z_true - 1 = a + b * z_meas`（小偏置下近似于 `z_meas ≈ z_true * (1 + a + b * z_true)`），运行时按以下精确闭式反算即可消除近/远距系统偏置（**严禁写相机出厂闪存**，纯软件层可逆修正）：
     `z_true = z_meas / (1.0 + a + b * z_meas)`
   - **采样跨度决定阶数**：当训练样本深度跨度 `ptp(z_raw) >= 0.12 m`（例如合并了手持多距离样本 + 手眼多高度样本）时同时拟合 `[a, b]`；若跨度过窄（如单一固定距离），**强制令 `b = 0.0` 只拟合常数比例 `a`**，防止斜率 `b` 过拟合导致外推发散。
   - **防二次叠加铁律**：运行时读取相机会自动应用配置中的 `depth_corr`。因此**重新采集拟合数据或跑 `check_depth` 验证原始误差前，必须先备份并将配置里的 `depth_corr` 临时置为 `null`**；否则采集到的深度已被修正过，再拟合会把偏置减两次或测成残差！

```python
from scipy.optimize import least_squares

def eval_depth_alignment(depth: np.ndarray, corners: np.ndarray, objp: np.ndarray, K: np.ndarray, dist: np.ndarray):
    """评估单帧深度相对 RGB PnP 真值的尺度比、板内平面偏移(mm)、倾角(deg)与空洞率"""
    T_cb, _, c_ord = solve_pnp_with_prior(objp, corners, K, dist)
    pc = (T_cb[:3, :3] @ objp.T).T + T_cb[:3, 3]
    u, v = np.round(c_ord[:, 0]).astype(int), np.round(c_ord[:, 1]).astype(int)
    inb = (u >= 0) & (v >= 0) & (u < depth.shape[1]) & (v < depth.shape[0])
    dz = depth[v[inb], u[inb]]
    good = np.isfinite(dz) & (dz > 0.05)
    scale_err = float(np.median(dz[good] / pc[inb][good, 2]) - 1.0) if good.sum() > 5 else np.nan
    mask = np.zeros(depth.shape, np.uint8)
    cv2.fillConvexPoly(mask, cv2.convexHull(c_ord.astype(np.float32)).astype(np.int32), 1)
    vv, uu = np.nonzero(mask)
    z = depth[vv, uu]
    ok = np.isfinite(z) & (z > 0.05)
    holes = float(1.0 - np.mean(ok)) if len(z) else 1.0
    und = cv2.undistortPoints(np.c_[uu[ok], vv[ok]].astype(np.float64).reshape(-1, 1, 2), K, dist).reshape(-1, 2)
    P = np.c_[und * z[ok, None], z[ok]]
    n_b, p_b = T_cb[:3, 2], T_cb[:3, 3]
    off_mm = float(np.median((P - p_b) @ n_b) * 1000.0)
    n = np.linalg.svd(P - P.mean(0), full_matrices=False)[2][2]
    n *= np.sign(n @ n_b)
    tilt_deg = float(np.degrees(np.arccos(np.clip(n @ n_b, -1.0, 1.0))))
    return {"scale_pct": 100.0 * scale_err, "offset_mm": off_mm, "tilt_deg": tilt_deg, "holes_pct": 100.0 * holes}

def fit_depth_corr(z_raw: np.ndarray, z_true: np.ndarray, allow_linear: bool = True):
    zr = np.asarray(z_raw, dtype=np.float64).reshape(-1)
    zt = np.asarray(z_true, dtype=np.float64).reshape(-1)
    m = np.isfinite(zr) & np.isfinite(zt) & (zr > 0.12) & (zt > 0.12) & (zr < 2.2) & (zt < 2.2)
    zr, zt = zr[m], zt[m]
    if len(zr) < 10:
        return [0.0, 0.0]
    ratio_m1 = zr / zt - 1.0
    if allow_linear and float(np.ptp(zr)) >= 0.12:
        opt = least_squares(
            lambda p: (p[0] + p[1] * zr) - ratio_m1,
            x0=np.array([float(np.median(ratio_m1)), 0.0]),
            bounds=(np.array([-0.05, -0.08]), np.array([0.05, 0.08])),
            loss="soft_l1", f_scale=0.005,
        )
        a, b = float(opt.x[0]), float(opt.x[1])
    else:
        a, b = float(np.clip(np.median(ratio_m1), -0.05, 0.05)), 0.0
    return [round(a, 7), round(b, 7)]
```

### 4.3 Stage 3：固定相机外参（Eye-to-Hand）
解决“固定观察相机（如 `cam_head`）相对机器人基座/世界系位姿 `T_world_head`”的标准棋盘格路径有两类，可单独或交叉互验：

1. **多位置共视/桌面参考法（当手臂工作空间允许腕部或基座先验关联时）**：
   - 将棋盘格平放在桌面多个位置 `p = 1..M`（不同朝向与 XY），由桌面法向 `-T[:3, 2]`（向上）与两基座连线方向 `fit_world` 定义世界系 `world`（`z = table_z` 对应 `板面 - thickness_mm * n`）。
   - 由 `T_world_board(p)` 与固定相机 PnP 结果 `T_head_board(p)` 直接解出每组 `T_world_head(p) = T_world_board(p) @ inv(T_head_board(p))`，多组位置取弦平均 `mean_T` 并检查位置散度（应 ≤ 5 mm / 0.5°）。
2. **经典手持标定板 Eye-to-Hand（独立交叉验证）**：
   - 将棋盘格固定夹持在单臂末端，在固定相机视野内做包含足够旋转（俯仰/滚转/偏航 ≥ 40°）的多姿态运动。
   - **OpenCV 调用关键细节**：`cv2.calibrateHandEye` 默认按 Eye-in-Hand 定义输入 `R_base_gripper, t_base_gripper`；用于固定相机 Eye-to-Hand 时，**必须传入逆变换 `T_gripper_base = inv(T_base_gripper)`**，返回值即为 `T_base_cam`：
   ```python
   def solve_eye_to_hand(T_base_g_list, T_cam_board_list, method=cv2.CALIB_HAND_EYE_PARK):
       Rg = [inv_T(T)[:3, :3] for T in T_base_g_list]
       tg = [inv_T(T)[:3, 3] for T in T_base_g_list]
       Rb = [T[:3, :3] for T in T_cam_board_list]
       tb = [T[:3, 3] for T in T_cam_board_list]
       R, t = cv2.calibrateHandEye(Rg, tg, Rb, tb, method=method)
       T_base_cam = np.eye(4); T_base_cam[:3, :3] = R; T_base_cam[:3, 3] = t.reshape(3)
       return T_base_cam
   ```
3. **空桌面 RANSAC 独立校核**：
   - 撤走棋盘格拍摄空桌面深度，用 `T_world_head` 反投影中央区域点云做平面拟合（去除桌面 15 mm 之外外点）：验证拟合平面 `table_z_check` 与设计/设定 `table_z` 偏差、桌面平面 RMS（≤ 3 mm）以及桌面倾角（≤ 1.5°–2.5°）。

### 4.4 Stage 4：腕部相机手眼（Eye-in-Hand）与多相机联合优化
求解腕部相机相对虚拟法兰的变换 `X = wrist_T_vlink6_cam_cv`（左右臂必须分别独立标定、独立存储，绝不共用同一矩阵）。

#### 4.4.1 自动安全视角规划器（Viewpoint Planner）
人工随意拖臂采样常因旋转跨度不足导致发散，或边缘角点被夹爪/边框裁切。自动规划器应遵循四层过滤：
1. **视野与防遮挡留白检查**：用名义手眼（Drawing Nominal）预投影全部 `cols × rows` 个内角点，强制所有角点落在 `[margin .. W-margin] × [margin .. y_max_clear]` 内（`margin >= 25~55 px`；底部 `y_max_clear` 须扣掉自身夹爪手指在图像下沿的遮挡区，避免只因规划阶段未留余量导致实拍时掉出画面）。
2. **旋转多样性采样**：围绕板中心构建球冠网格，覆盖倾斜角 `tilt`（如 `0°..65°`）、多方位角 `az`、绕光轴滚转 `roll`（`±15° ~ ±40°`）与多距离 `dist`（`0.25..0.45 m`）；优先确保每个 `(tilt, az)` 分格至少入选一个视角，再校验相邻入选姿态之间具备足够的旋转差异（如 `rot >= 12°` 或平移 `>= 8 cm`）。
3. **全路径运动学与包络预检**：不仅检验目标点 IK 有解（保留 ≥ 5° 关节余量），还必须将末端夹爪本体包络（碰撞球/胶囊）离桌面净空（如 `>= 5 cm`）以及双臂/躯干防碰距离纳入过滤；对所有保留视角按**关节空间贪婪最近邻**排序，缩短采集路径并逐段仿真通过 `SafetyLayer`（若直连不过则自动插值经 `q_home` 中转）。

#### 4.4.2 三种求解策略选型与协同
| 方法 | 数学公式 / 优化目标 | 适用条件与优缺点 |
|---|---|---|
| **Method A：经典 `AX = XB`** | `cv2.calibrateHandEye(T_base_g, T_cam_board)` 并跑 Tsai / Park / Horaud / Andreff / Daniilidis 五法，按板在基座下散度选优 | 不依赖外部固定相机；**但对工具旋转多样性极其敏感**（若机械臂因低底座或关节限位导致最大相对转角 `< 40°`，A 易产生 2°+ 姿态漂移与 10+ mm 世界误差）。 |
| **Method B：已知固定板位姿直解** | 用已标定的固定头相机测得 `T_base_board`（会话内多帧取平均），每帧直接解：<br>`X_i = inv(T_base_g_i) @ T_base_board @ inv(T_cam_board_i)`<br>再做四元数弦平均 `mean_T(Xs)` | **对视角旋转跨度不敏感**，即使仅 8–10 个低跨度/局部姿态也能稳定收敛；但会继承头相机外参与底座的误差（~1–3 mm）。 |
| **Joint BA：多相机像素级光束法平差** | 同时联合优化状态向量 `[X_L, X_R, T_world_head, T_world_board]`（24 维李代数+平移），最小化所有腕相机与头相机帧内全角点重投影误差 | **双臂协同最高精度方案**：消除头相机单帧 PnP 噪声，显式耦合左右臂 FK 闭环，并将双臂独立求解得到的 `T_world_board_L` vs `T_world_board_R` 偏差作为黄金交叉检验指标。 |

```python
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation as Ro

def mean_T(Ts: list[np.ndarray]) -> np.ndarray:
    """SE(3) 弦平均：旋转四元数均值 + 平移算术均值"""
    R = Ro.from_matrix(np.stack([T[:3, :3] for T in Ts])).mean().as_matrix()
    T = np.eye(4, dtype=np.float64)
    T[:3, :3] = R
    T[:3, 3] = np.mean([t[:3, 3] for t in Ts], axis=0)
    return T

def solve_handeye_ab(T_base_g: list[np.ndarray], T_cam_b: list[np.ndarray], T_base_board: np.ndarray | None = None):
    """单臂 Eye-in-Hand：并行评估 Method A (AX=XB 五法择优) 与 Method B (已知固定板位姿直解)"""
    Rg, tg = [T[:3, :3] for T in T_base_g], [T[:3, 3] for T in T_base_g]
    Rb, tb = [T[:3, :3] for T in T_cam_b], [T[:3, 3] for T in T_cam_b]
    methods = {"tsai": cv2.CALIB_HAND_EYE_TSAI, "park": cv2.CALIB_HAND_EYE_PARK,
               "horaud": cv2.CALIB_HAND_EYE_HORAUD, "andreff": cv2.CALIB_HAND_EYE_ANDREFF,
               "daniilidis": cv2.CALIB_HAND_EYE_DANIILIDIS}
    res_A = {}
    for name, flag in methods.items():
        R, t = cv2.calibrateHandEye(Rg, tg, Rb, tb, method=flag)
        X = np.eye(4); X[:3, :3] = R; X[:3, 3] = t.reshape(3)
        boards = [g @ X @ b for g, b in zip(T_base_g, T_cam_b)]
        b_ref = mean_T(boards)
        mm = np.array([np.linalg.norm((inv_T(b_ref) @ b)[:3, 3]) * 1000.0 for b in boards])
        deg = np.array([np.degrees(np.linalg.norm(Ro.from_matrix((inv_T(b_ref) @ b)[:3, :3]).as_rotvec())) for b in boards])
        res_A[name] = (X, float(np.sqrt(np.mean(mm**2))), float(np.sqrt(np.mean(deg**2))))
    best_A = min(res_A, key=lambda k: res_A[k][1] + 5.0 * res_A[k][2])
    X_B = mean_T([inv_T(g) @ T_base_board @ inv_T(b) for g, b in zip(T_base_g, T_cam_b)]) if T_base_board is not None else None
    return res_A[best_A], X_B

def _pose6_to_T(p: np.ndarray) -> np.ndarray:
    T = np.eye(4, dtype=np.float64)
    T[:3, :3] = Ro.from_rotvec(p[:3]).as_matrix()
    T[:3, 3] = p[3:6]
    return T

def _T_to_pose6(T: np.ndarray) -> np.ndarray:
    return np.r_[Ro.from_matrix(T[:3, :3]).as_rotvec(), T[:3, 3]]

def coupled_3cam_ba(
    arm_samples: dict[str, list[dict]], # 每条: {"T_wg": 4x4, "K": 3x3, "corners": (N,2)}
    head_sample: dict,                  # {"K": 3x3, "corners": (N,2), "weight": 2.0}
    objp: np.ndarray,                   # (N, 3) 棋盘格3D内角点
    X_L0: np.ndarray, X_R0: np.ndarray, T_head0: np.ndarray, T_wb0: np.ndarray,
):
    """3相机（左腕+右腕+头相机）像素重投影耦合 Bundle Adjustment"""
    x0 = np.r_[_T_to_pose6(X_L0), _T_to_pose6(X_R0), _T_to_pose6(T_head0), _T_to_pose6(T_wb0)]
    w_h = float(head_sample.get("weight", 2.0))

    def _res(x):
        X_L, X_R, T_h, T_wb = (_pose6_to_T(x[i:i+6]) for i in (0, 6, 12, 18))
        errs = []
        for arm, X in (("left", X_L), ("right", X_R)):
            for s in arm_samples[arm]:
                T_cb = inv_T(s["T_wg"] @ X) @ T_wb
                pc = (T_cb[:3, :3] @ objp.T + T_cb[:3, 3:4]).T
                uv = (s["K"] @ pc.T).T
                errs.append((uv[:, :2] / np.maximum(uv[:, 2:3], 1e-4) - s["corners"]).reshape(-1))
        T_cb_h = inv_T(T_h) @ T_wb
        pc_h = (T_cb_h[:3, :3] @ objp.T + T_cb_h[:3, 3:4]).T
        uv_h = (head_sample["K"] @ pc_h.T).T
        errs.append(w_h * (uv_h[:, :2] / np.maximum(uv_h[:, 2:3], 1e-4) - head_sample["corners"]).reshape(-1))
        return np.concatenate(errs, axis=0)

    opt = least_squares(_res, x0, method="trf", loss="soft_l1", f_scale=1.0, max_nfev=3000)
    return tuple(_pose6_to_T(opt.x[i:i+6]) for i in (0, 6, 12, 18))
```

> **核心验收指标：世界一致性（World Consistency）与跨臂一致（Cross-Arm Agreement）**
> 切勿只看单臂散度或重投影像素 RMS（低底座下可能过拟合在特定角度）。必须检验：
> 1. 腕相机经 `FK @ X` 反算出的棋盘格角点世界坐标，与头相机定位的板角点平均欧氏距离（`world_consistency <= 5 mm`）；
> 2. 双臂独立手眼分别看到的同一块静止棋盘格在世界系下的位置差与姿态差（`cross_arm_board_pos_mm <= 5~8 mm`，`rot_deg <= 2°`）。若单臂各自正常但双臂互差 > 10 mm，说明两腕误差方向反向叠加，需按统一基准位置重采并联合 BA。

### 4.5 Stage 5：增量漂移重拟合（Incremental Drift Refit）
实机运行数周后，固定支架轻微受碰或线缆拉扯常引起 **~1° 偏航角（Yaw）漂移**（对应工作区 1–2 cm 抓取偏差），而俯仰角、相机高度与腕部安装并未改变。此时无需重跑数小时的全量标定，可采用增量重拟合策略：

1. **固定相机轻量漂移重拟合（Yaw + XY Refit）**：
   - **触发征兆**：多任务普遍出现固定方向的水平系统偏差（1–2 cm），而桌面高度 `table_z` 与平面倾角正常（未发生低头/抬头松动）。
   - **做法**：在工作区摆板，结合左右腕相机实测的板位姿与头相机检测到的板位姿，固定相机俯仰/高度或先验底座不变，仅求解平面刚体修正量 `(d_yaw, dx, dy)` 令双腕与头相机对板的观测对齐；之后用**第二个独立新板位**验证头-腕一致度收敛至 `<= 5 mm`。
2. **免大规模运动 / 局部棋盘格手眼重解（Partial-Board Method B Refit）**：
   - 若因头相机刚重调外参、或当前环境中不方便大范围摆动机械臂重跑 20+ 全视角规划，可利用已有静态校验帧（即使板子只局部入画、部分角点可见）：
   - 利用先验手眼与头相机给出的精确 `T_world_board` 将棋盘格预测投影至腕部图像，只匹配检测到的有效子集角点（无需完整露出全部内角点），按 Method B（已知板位姿）重解 `wrist_T_vlink6_cam_cv`。
   - **严格防过拟合验证**：必须同步检查**留一法（LOO）世界一致性均值**与**跨板位（Cross-Position）复现误差**（目标均 `<= 5 mm`），并在 `_calib_log` 如实记录触发原因、参考样本与偏差指标。

---

## 5. 运行时消费契约与安全门控

### 5.1 标准化标定文件 Schema（`calib_config.json`）与写入纪律
```jsonc
{
  "table_z": 0.766,
  "base_T_world": { "left": [[...]], "right": [[...]] },
  "head_T_cam2world_cv": [[...]],                 // OpenCV 约定 cam -> world
  "wrist_T_vlink6_cam_cv": { "left": [[...]], "right": [[...]] },
  "cameras": {
    "cam_head":        { "stream": [1280, 800, 30], "K_override": null, "dist_override": null, "depth_corr": null },
    "cam_left_wrist":  { "stream": [1280, 720, 30], "K_override": null, "dist_override": null, "depth_corr": [0.004, 0.008] },
    "cam_right_wrist": { "stream": [1280, 720, 30], "K_override": null, "dist_override": null, "depth_corr": [0.015, 0.043] }
  },
  "_calib_log": [
    { "step": "wrist_handeye_left", "time": "2026-01-15 10:30:00", "method": "B", "accepted": true }
  ]
}
```
- **写入纪律（Dry-run → Backup → Write）**：
  1. 任何求解器**必须先不加 `--write/--apply` 干跑**，人工核对所有数值与 `ACCEPT` 后再加写盘开关；
  2. 写盘前保存带时间戳的不可覆盖备份（如 `cell.json.bak_pre_handeye_YYYYMMDD_HHMMSS`），禁止只依赖单一 `.bak`；
  3. 合并更新嵌套字典（如 `cameras`）时务必做深合并或传入完整子字典，**严禁浅合并覆盖掉兄弟相机字段**；
  4. **运行时 `accepted` 强门控**：每次写入必须向 `_calib_log` 追加溯源记录；运行时加载器在装配环境前须按步骤组索引每个分组**最新一条**记录，只要 `accepted == false` 即刻抛异常阻断硬件初始化（禁止手改 `accepted` 字段绕过）。

### 5.2 运行时图像消费双模式（可移植封装模板）
标定阶段一律使用相机原生全分辨率以获取最高亚像素精度与最大视野；运行时根据下游策略栈需求二选一：
- **模式 A：`SimIntrinsics`（重采样至仿真标准针孔）**：当下游冻结 VLM/分割模型的像素阈值写死在仿真固定内参（如 640×480 `SIM_K`）时使用；**注意会裁切或留黑边（字母框），且降低小物体边缘尺寸精度**。
- **模式 B：`NativeUndistortCam`（原生比例无裁剪去畸变）**：保留全视场角并去除径向/切向畸变，输出 `dist = 0`（可选等比偶像素降采样并等比缩放 `K_out`），适合纯通用视觉与多视角高精度定位。

```python
class SimIntrinsicsWrapper:
    """将任意原生 RGB-D 相机重采样至固定仿真针孔 (W, H, SIM_K)；Color 双线性插值，Depth 最近邻插值"""
    def __init__(self, cam, target_fx: float, W: int = 640, H: int = 480):
        self.cam, self.W, self.H = cam, W, H
        self.K = np.array([[target_fx, 0.0, W / 2.0], [0.0, target_fx, H / 2.0], [0.0, 0.0, 1.0]])
        self._cache = None

    def read(self) -> dict:
        fr = self.cam.read()
        K0 = np.asarray(fr["intrinsic_matrix"], dtype=np.float64)
        dist = getattr(self.cam, "dist", None)
        dist_key = () if dist is None else tuple(np.round(np.asarray(dist).ravel(), 8))
        if self._cache is None or not np.allclose(self._cache[0], K0) or self._cache[1] != dist_key:
            u, v = np.meshgrid(np.arange(self.W, dtype=np.float32), np.arange(self.H, dtype=np.float32))
            x, y = (u - self.K[0, 2]) / self.K[0, 0], (v - self.K[1, 2]) / self.K[1, 1]
            if dist is not None and np.any(np.abs(dist) > 1e-12):
                rays = np.stack([x.ravel(), y.ravel(), np.ones(x.size)], 1).astype(np.float64)
                pix, _ = cv2.projectPoints(rays, np.zeros(3), np.zeros(3), K0, np.asarray(dist, dtype=np.float64))
                mx, my = (pix[:, 0, i].reshape(self.H, self.W).astype(np.float32) for i in (0, 1))
            else:
                mx = (K0[0, 0] * x + K0[0, 2]).astype(np.float32)
                my = (K0[1, 1] * y + K0[1, 2]).astype(np.float32)
            self._cache = (K0.copy(), dist_key, mx, my)
        _, _, mx, my = self._cache
        color = cv2.remap(fr["color"], mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        depth = cv2.remap(np.asarray(fr["depth"], np.float32), mx, my, cv2.INTER_NEAREST,
                          borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        return {"color": color, "depth": depth, "intrinsic_matrix": self.K.copy()}

class NativeUndistortWrapper:
    """保持原生视场与纵横比，零填充裁剪最小化，可选等比偶像素缩放 + 去畸变至纯针孔"""
    def __init__(self, cam, out_wh: tuple[int, int] | None = None):
        self.cam, self.out_wh = cam, out_wh
        self._maps = {}

    def read(self) -> dict:
        fr = self.cam.read()
        color, depth = fr["color"], np.asarray(fr["depth"], dtype=np.float32)
        H, W = color.shape[:2]
        out_w, out_h = self.out_wh if self.out_wh else (W, H)
        K0 = np.asarray(fr["intrinsic_matrix"], dtype=np.float64)
        K_out = K0.copy()
        K_out[0, 0] *= out_w / W; K_out[0, 2] *= out_w / W
        K_out[1, 1] *= out_h / H; K_out[1, 2] *= out_h / H
        dist = np.asarray(getattr(self.cam, "dist", np.zeros(5)), dtype=np.float64).ravel()
        if np.any(np.abs(dist) > 1e-12):
            key = (H, W, out_h, out_w, tuple(np.round(K0.ravel(), 6)), tuple(np.round(dist, 8)))
            if key not in self._maps:
                self._maps[key] = cv2.initUndistortRectifyMap(K0, dist, np.eye(3), K_out, (out_w, out_h), cv2.CV_32FC1)
            m1, m2 = self._maps[key]
            color = cv2.remap(color, m1, m2, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
            depth = cv2.remap(depth, m1, m2, cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        elif (out_w, out_h) != (W, H):
            color = cv2.resize(color, (out_w, out_h), interpolation=cv2.INTER_AREA)
            depth = cv2.resize(depth, (out_w, out_h), interpolation=cv2.INTER_NEAREST)
        return {"color": color, "depth": depth, "intrinsic_matrix": K_out}
```

> **重要提醒**：`SimIntrinsics` 与 `NativeUndistortCam` **绝不能把深度空洞设为 `0` 之后又把无效空洞视作“距离 0 m”**，下游点云消费端必须严格过滤 `np.isfinite(depth) & (depth > 0.05)`。

---

## 6. 验收门控总表、合成端到端自检与排障矩阵

### 6.1 量化验收门控汇总表
| 阶段 | 核心检查项 | 严格/典型门槛（建议） | 低可达/示教放宽门槛（备选） | 失败首要排查方向 |
|---|---|---|---|---|
| **Stage 1 内参** | 出厂 K PnP RMS 均值 | `<= 0.3 px` | 放宽只读提示，转 `K_override` | 畸变方向/符号、板翘曲、4×4 覆盖 `< 12/16` |
| | 自标定 vs 出厂偏差 | `\|df\|/f <= 1%`, `\|dc\| <= 5 px` | — | 样本倾角不够或板未覆边角 |
| **Stage 2 深度** | 深度尺度误差 | 头 `<= 1.0%` / 腕 `<= 1.5%` | 用 `depth_corr` 修正后复核 `<= 1.5%` | `depth_scale` 单位错、`depth_corr` 二次叠加 |
| | RGB-D 平面偏移 / 倾角 | 偏移 `<= 5/2 mm`，倾角 `<= 2°` | — | 遮挡污染、D2C 对齐失效、帧不同步 |
| | 板内空洞率 | `<= 5%` | 被动双目白格允许豁免，改看 `depth_corr` 残差 | 无红外投射在白格失配、过近超最小量程 |
| **Stage 3 固定外参** | 固定相机板 PnP RMS | `<= 0.8 px` | `<= 1.5 px`（低分辨率/大视场） | 内参错、角点反序、运动模糊 |
| | 多位置/反算桌面验证 | 散度 `<= 5 mm / 0.5°`, `\|tz - table_z\| <= 5~8 mm` | `table_rms <= 3 mm`, `tilt <= 2.5°` | `thickness_mm` 漏填、底座位姿或板移动 |
| **Stage 4 腕手眼** | 视角数量与转角跨度 | `>= 15` 视角，跨度 `>= 40°` (Method A 必需) | Method B 可降至 `>= 8` 视角 | 板离基座过近/过偏、夹爪遮挡底边 |
| | Method A（`AX=XB`） | 散度 RMS `<= 2 mm / 0.3°`，≥3法一致 `<= 2 mm / 0.5°` | 跨度不足时**改用 Method B / BA** | 旋转多样性不够、FK 关节零位偏 |
| | Method B / Joint BA | B 散度 `<= 3 mm / 0.5°`，近图纸标称 `<= 15 mm / 5°` | B 旋转散度 `<= 0.6°` | 图纸安装轴/象限符号假设写反 |
| | **世界/跨臂一致性** | 腕 vs 头板角点平均距离 `<= 5 mm`；左右臂互差 `<= 5~8 mm` | 单臂验收 `<= 5 mm`，双臂协同须校验互差 | 头相机松动、左右未同基准联合 BA |
| **Stage 5 增量重拟合** | 独立新板位复核 / LOO | 跨板位与 LOO 世界误差 `<= 5 mm` | `<= 6 mm` | 漂移非纯 Yaw（底座/俯仰松动需全重标） |

### 6.2 无硬件端到端合成自检蓝图（Synthetic Selftest）
在新项目编写完标定代码、触碰任何真实硬件前，必须构建一个 **100% 离线合成验证脚本（`selftest_calib`）** 跑通真实求解器全链路：

1. **注入已知真值与物理级扰动**：在名义参数上施加真实尺度扰动——底座偏移 `2–3 mm / 0.3° tilt / 1° yaw`、手眼偏移 `3–4 mm / 1.8°`、固定相机偏移 `10 mm / 1°`、关节读数噪声（`0.0005 rad`）与已知深度偏置（如 `a=+0.015, b=+0.04`）。
2. **高保真合成图像 + 解析深度渲染器**：确保走真实角点检测器（`detect_board_canonical`）而非直接喂坐标：
   ```python
   def render_synthetic_board(tex_gray: np.ndarray, A_tex2board: np.ndarray, K: np.ndarray,
                              size_wh: tuple[int, int], T_cam_board: np.ndarray,
                              depth_bias: tuple[float, float] = (0.0, 0.0), sigma_px: float = 3.0):
       H_hom = K @ np.column_stack([T_cam_board[:3, 0], T_cam_board[:3, 1], T_cam_board[:3, 3]]) @ A_tex2board
       img = cv2.warpPerspective(tex_gray, H_hom, size_wh, flags=cv2.INTER_LINEAR, borderValue=150)
       img = np.clip(cv2.GaussianBlur(img, (3, 3), 0.6) + np.random.normal(0, sigma_px, img.shape), 0, 255).astype(np.uint8)
       u, v = np.meshgrid(np.arange(size_wh[0]), np.arange(size_wh[1]))
       rays = np.linalg.inv(K) @ np.stack([u.ravel(), v.ravel(), np.ones(u.size)])
       n, p = T_cam_board[:3, 2], T_cam_board[:3, 3]
       t = (n @ p) / np.where(np.abs(n @ rays) > 1e-6, n @ rays, 1e-6)
       z = (rays * t)[2].reshape(size_wh[1], size_wh[0]).astype(np.float32)
       a, b = depth_bias
       z = np.where((z > 0.05) & np.isfinite(z), z * (1.0 + a) / np.maximum(1.0 - b * z, 0.2), 0.0).astype(np.float32)
       return np.repeat(img[..., None], 3, axis=2), z
   ```
3. **四项核心验证用例设计**：
   - **Case 1（内参 & 180° 消歧）**：随机生成 20 帧倾斜板（覆盖 ≥ 12/16 格），校验 `detect_board_canonical` 零翻转错序且 `calibrateCamera` 偏差 `< 1% / 5 px`；
   - **Case 2（深度偏差反演）**：注入已知 `[a, b]` 后调用 `eval_depth_alignment` + `fit_depth_corr`，断言反演残差 `< 0.5%`；
   - **Case 3（多方法手眼 & 联合 BA）**：混合大跨度与受限小跨度视角，验证 Method A/B/BA 恢复真值误差 `<= 3.0 mm / 0.3°`、固定相机 `<= 5~8 mm / 0.5°`；
   - **Case 4（门控阻断与漂移重拟合）**：注入劣质样本触发 `accepted=false` 并验证运行时加载器阻断启动；施加 `1.2°` 头相机 Yaw 漂移，验证 Stage 5 增量重拟合后跨板位一致度恢复 `<= 5 mm`。

### 6.3 高频故障排障决策树
| 现象 | 根因定位 | 标准处置 |
|---|---|---|
| 内参自检报 `FACTORY_SUSPECT`，PnP 0.5+ px | 误将 `inverse_brown_conrady` 系数做了求逆转换；或板翘曲/覆盖 `< 12/16` | 用数据对比“原样直传 vs 求逆”；若直传 ~0.14 px 则去掉多余转换；若驱动无真实内参则拟合零畸变 `K_override` |
| 手眼结果与结构图纸差 > 15 mm 或轴向完全反了 | 结构标称安装方向（相机左右偏移正负号、朝前/朝上方向）假设写反 | 先核对虚拟法兰 `vlink6` 轴向与相机安装方向，修正标称先验后再重新运行求解 |
| `AX=XB` 五法互差大，转到世界系偏差 > 10 mm | 受限空间内采样视角相对转角跨度 `< 40°` | 切勿硬写 `AX=XB`；改用 **Method B（已知固定板位姿）** 或 **多相机耦合 BA** |
| 腕部标定大量视图报 `board not fully visible` | 规划用标称手眼且留白 `< 25 px`，加上臂误差/夹爪遮挡导致边角出画 | 将规划留白扩大至 `55–60 px`，并设定画像素下限 `y_max` 避开夹爪手指区域 |
| 深度校验报 `DEPTH_SUSPECT` 且空洞 > 20% | 被动双目腕相机在棋盘格纯白格纹理缺失 | 属正常特性；贴近至 0.30–0.45 m 采集，并优先以 `fit_depth_corr` 修正尺度，平面倾角重点查 D2C |
| 拟合 `depth_corr` 后验证误差反而翻倍或变成负偏差 | 采集验证/二次拟合样本时配置文件里还残留着旧 `depth_corr` | 采拟合样本前务必备份并将 `depth_corr` 设为 `null`，采完统一拟合再一次写回 |
| 采集 UI 误报“棋盘格被移动”，但板子粘死未动 | 机械臂/人手遮挡导致个别角点误检，旧版用 `max` 位移判断 | 改用 `pnp_rms <= 0.6 px` 过滤 + 角点偏移 **中位数** + **连续两次**超 `1.5 px` 才报警 |
| 双臂各自看头相机都 `< 4 mm`，但双臂协同抓取相差 `> 12 mm` | 左右腕手眼残差方向相反，单臂世界一致性掩盖了互差 | 在双臂共同中心位置放板，跑 **3 相机联合 BA**，并将 `cross_arm_board_pos_mm <= 5 mm` 作为硬门控 |
| 上游运行突然报错 `accepted=false` | 上次 `--write` 校验未通过即写盘 | 严禁手动把 `accepted` 改为 `true`；回滚备份或修正现场问题重标 |
