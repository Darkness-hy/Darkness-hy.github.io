"""Optional pixel convention correction in the isolated training copy only."""
import os
from pathlib import Path
r=Path(os.environ["TORCH_EXTENSIONS_DIR"])/'v4/gsplat360/rendering.py'
s=r.read_text()
if 'XZ_CENTER' not in s:
    key='    if compensations is not None:'
    assert key in s
    s=s.replace(key,'''    # utils.cuh subtracts half a pixel. Our camera rays and rasterizer use (x+.5,y+.5).
    if camera_model == "equirectangular" and __import__("os").getenv("XZ_CENTER")=="1":
        means2d = means2d + .5

'''+key,1)
    r.write_text(s)
