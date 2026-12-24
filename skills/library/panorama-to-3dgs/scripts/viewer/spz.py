"""Use the full byte range allowed for SH coefficients in a v3 SPZ container."""
from plyfile import PlyData
import numpy as np, gzip,sys,struct
from pathlib import Path
src,spz,dst=sys.argv[1:]
v=PlyData.read(src)['vertex'].data.view('f').reshape(-1,62)
n=len(v)
buf=bytearray(gzip.decompress(Path(spz).read_bytes()))
assert struct.unpack('<IIIBBBB',buf[:16])[:5]==(0x5053474e,3,n,3,12)
assert len(buf)==16+65*n
coeff=np.frombuffer(buf,dtype='u1',offset=16+20*n).reshape(-1,15,3)
err=[]
for j in range(0,n,100000):
 s=slice(j,j+100000)
 sh=v[s,9:54].reshape(-1,3,15).transpose(0,2,1)
 exact=sh*128.+128.
 b=np.rint(exact).clip(0,255).astype(np.uint8)
 a=coeff[s]
 assert np.abs(a.astype('i2')-b).max()<=9
 err.append([np.mean((exact-a)**2),np.mean((exact-b)**2)])
 coeff[s]=b
print('SH quantization RMSE',np.sqrt(np.mean(err,0))/128,flush=True)
with gzip.GzipFile(dst,'wb',compresslevel=4,mtime=0) as file:file.write(buf)
print('output',Path(dst).stat().st_size)
