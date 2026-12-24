"""Portable V5 reference runner. All generated paths are inside a new job directory."""
import argparse, csv, gzip, hashlib, json, os, re, shutil, statistics, struct, subprocess, sys
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
FLOORS = {'lobby': ('1F',44,2777215), 'lab': ('14F',48,3251752)}
LAYERS = ('dim.bin','hall.bin','mirror.bin','lights.json')

def require(ok, message):
    if not ok: raise ValueError(message)

def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(4<<20),b''): h.update(block)
    return h.hexdigest()

def check(root):
    root=root.resolve()
    lines=(root/'SHA256SUMS.txt').read_text().splitlines()
    names=set()
    for line in lines:
        digest,name=line.split('  ',1)
        p=(root/name).resolve()
        require(p.is_relative_to(root) and name not in names and sha(p)==digest, 'hash/path: '+name)
        names.add(name)
    require(names,'empty manifest')
    print('SHA256 OK',len(names),root,flush=True)
    return names

def restore(z,out):
    expected=Path(str(z)+'.sha256').read_text().split()[0]
    require(sha(z)==expected,'archive checksum')
    with ZipFile(z) as f:
        entries=f.infolist()
        tops={Path(i.filename).parts[0] for i in entries}
        require(len(tops)==1 and len(entries)==len({i.filename for i in entries}),'archive layout')
        for i in entries:
            require(not Path(i.filename).is_absolute() and '..' not in Path(i.filename).parts and
                    '\\' not in i.filename and (i.external_attr>>28)!=10,'unsafe entry')
        out.mkdir(parents=True,exist_ok=False)
        f.extractall(out)
    result=out/tops.pop()
    check(result)
    print('Restored',result)

def stats(table):
    groups={'all':table, 'light':[r for r in table if r['layer'] in ('dim','hall')],
            'other':[r for r in table if r['layer'] not in ('dim','hall')]}
    for group,rows in groups.items():
        if not rows:continue
        print(group,len(rows),'V4 / static / layered',
              ' '.join(f'{statistics.mean(float(r[k]) for r in rows):.6f}' for k in
              ('V4_psnr','base_psnr','layered_psnr','V4_ssim','base_ssim','layered_ssim')))

def result_check(d):
    files=check(d)
    table=[]
    for _,(f,n,num) in FLOORS.items():
        for suffix in ('.html','.mp4','.ply','.spz'):
            require(f+suffix in files, f+suffix)
        with (d/(f+'.ply')).open('rb') as fp:
            head=fp.read(4096).split(b'end_header\n')[0]
        require(f'element vertex {num}\n'.encode() in head and head.count(b'property float ')==62,'SH3 header')
        with gzip.open(d/(f+'.spz'),'rb') as fp:
            require(struct.unpack('<IIIBB',fp.read(14))==(0x5053474e,3,num,3,12),'SPZ header')
        with (d/'验证'/f/'cuda/static.csv').open() as fp: rows=list(csv.DictReader(fp))
        require(len(rows)==len({r['view'] for r in rows})==n,f+' QA')
        table.extend(rows)
    require(all('状态/'+l in files for l in LAYERS) and 'index.html' in files,'missing runtime')
    stats(table)

def kit_check(d):
    import numpy as np
    check(d)
    for name,(floor,count,_) in FLOORS.items():
        p=d/'v4'
        a=np.load(p/(name+'-cal-vits.npz'),allow_pickle=False)
        depth=np.load(p/(name+'-depth-vits.npy'),mmap_mode='r',allow_pickle=False)
        geo=np.load(d/'v5'/(name+'-geo.npz'),allow_pickle=False)
        tr=json.loads((d/'v2'/(name+'.json')).read_text())
        held={tr['frame'][i] for i in tr['hold']}
        t=a['t']
        require(len(t)==(694 if name=='lab' else 584) and np.all(np.diff(t)>0),'frame order')
        require(not held.intersection(t.tolist()) and np.array_equal(t,geo['t']),'split or prior mismatch')
        require(depth.shape==(len(t),512,1024) and geo['depth'].shape==(len(t),128,256),'radial depth')
        require(a['delta'].shape==(len(t),6) and a['flow'].shape==(len(t),2,48,96),'camera delta')
        cameras=json.loads((d/'input'/name/'cameras.json').read_text())['cameras']
        tests=[c for c in cameras if c['holdout']]
        require(len(tests)==count and {c['src'] for c in tests}==set(tr['hold']),'held cameras')
        for c in tests:
            require((d/'v5'/(name+'-hold')/(Path(c['file']).stem+'.png')).is_file(),'missing reference')
        print(floor,'calibrated',len(t),'held',len(held),'views',count)

def call(args,cwd,env=None):
    print('>',*args,flush=True)
    subprocess.run(args,cwd=cwd,env=env,check=True)

def stage(kit,out):
    out.mkdir(parents=True,exist_ok=False)
    for n in ['v2','input','lab.json','lobby.json']:
        (out/n).symlink_to(kit/n,target_is_directory=(kit/n).is_dir())
    for stage in ['v4','v5']:
        shutil.copytree(ROOT/stage,out/stage,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
        for f in (kit/stage).iterdir():
            require(f.suffix in ('.npy','.npz','.ply') or f.name.endswith('-hold'),'unexpected input '+f.name)
            (out/stage/f.name).symlink_to(f,target_is_directory=f.is_dir())

def compute(args):
    kit,out=args.kit,args.out
    kit_check(kit)
    if args.mode=='replay':result_check(args.result)
    else:
        for line in (kit/'source.sha256').read_text().splitlines():
            h,k=line.split('  ',1)
            require(sha(args.videos/Path(k).name)==h,'source mismatch '+k)
        require(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg binaries')
    import torch, gsplat
    require(torch.cuda.is_available(),'CUDA GPU required')
    print('torch',torch.__version__,'gsplat',gsplat.__version__,'GPU',torch.cuda.get_device_name())
    stage(kit,out)
    v=out/'v5'
    env=dict(os.environ,OMP_NUM_THREADS='4',OPENBLAS_NUM_THREADS='3')
    env['PYTHONPATH']=str(out/'v4')+os.pathsep+env.get('PYTHONPATH','')
    def run(module,*a):call([sys.executable,'-u',module+'.py',*a],v,env)
    if args.mode=='refine':
        for n,no in [('lab',1),('lobby',2)]:
            source=args.videos/f'insta360-v{no}.MP4'
            call(['ffmpeg','-loglevel','error','-nostdin','-n','-i',source,'-map','0:v:0','-c:v','copy','-an',n+'.mp4'],v)
        run('lens','lab','lobby')
        for n in ['lab','lobby']:
            for step in ['decode','tidi','focus','zones']: run(step,n)
        run('light','zones')
        run('mirror','zones')
    else:
        for n,(floor,_,_) in FLOORS.items():
            (v/(n+'-zones.ply')).symlink_to(args.result/(floor+'.ply'))
        for l in LAYERS:(v/l).symlink_to(args.result/'状态'/l)
    rows=[]
    for n,(floor,count,_) in FLOORS.items():
        run('review',n,'zones')
        def read(folder,tag):
            return {r[0]:r[1:3] for r in json.loads((folder/f'{n}-{tag}-hold.json').read_text())}
        old,base,actual=read(kit/'proof','real'),read(v,'static'),read(v,'crisp')
        target=read(kit/'proof','crisp')
        require(len(actual)==count and actual.keys()==old.keys()==base.keys()==target.keys(),'view ID mismatch')
        for k,(p,s) in actual.items():
            layer='mirror' if n=='lobby' else {'214':'dim','349':'hall'}.get(k.split('_')[0],'base')
            rows.append(dict(floor=floor,view=k,layer=layer,V4_psnr=old[k][0],V4_ssim=old[k][1],
                             base_psnr=base[k][0],base_ssim=base[k][1],layered_psnr=p,layered_ssim=s,
                             diff_psnr=p-target[k][0],diff_ssim=s-target[k][1]))
        if args.film:run('film',n+'-zones','../'+n+'.json',n+'-crisp.mp4')
    with (out/'compare.csv').open('x') as f:
        wr=csv.DictWriter(f,fieldnames=list(rows[0]));wr.writeheader();wr.writerows(rows)
    stats(rows)
    print('max abs delta vs frozen V5',*[max(abs(r[k]) for r in rows) for k in ('diff_psnr','diff_ssim')])

def pack(args):
    kit,out=args.kit,args.out
    kit_check(kit)
    if args.result: result_check(args.result)
    out.mkdir(parents=True,exist_ok=False)
    v=out/'viewer'
    shutil.copytree(ROOT/'viewer',v,ignore=shutil.ignore_patterns('node_modules','__pycache__'))
    js=v/'v5-pure.js'
    cuts=(kit/'viewer/cuts.json').read_text()
    require(set(json.loads(cuts))=={'dim','hall'},'preset config')
    js.write_text(js.read_text().replace('__CUTS_JSON__',cuts))
    if args.modules:(v/'node_modules').symlink_to(args.modules,target_is_directory=True)
    else:call(['npm','ci','--no-audit','--no-fund'],v)
    cache=out/'v5/cache'
    cache.mkdir(parents=True)
    site=out/'site'
    site.mkdir()
    for key in LAYERS:shutil.copyfile((args.result/'状态' if args.result else args.trained/'v5')/key,cache/key)
    for n,(floor,_,_) in FLOORS.items():
        shutil.copyfile(kit/'viewer'/(n+'.json'),v/(n+'.json'))
        spz=site/(floor+'.spz')
        if args.result:shutil.copyfile(args.result/spz.name,spz)
        else:
            ply=args.trained/'v5'/(n+'-zones.ply')
            call(['node','encode.mjs',ply,n+'.spz'],v)
            call([sys.executable,'spz.py',ply,n+'.spz',spz],v)
        page=site/(floor+'.html')
        call(['node','v5-pack.mjs',n,spz,page],v)
        if args.result: print(floor,'HTML identical:',sha(page)==sha(args.result/page.name))
    (site/'index.html').write_text('<!doctype html><meta charset="UTF-8"><title>3DGS V5</title><h1>3DGS V5</h1><a href="1F.html">1F</a> · <a href="14F.html">14F</a>')

def path(value):return Path(value).expanduser().resolve()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='mode',required=True)
    for mode in ['restore','verify','check-kit','replay','refine','pack']:
        q=sub.add_parser(mode)
        if mode=='restore':q.add_argument('--zip',type=path,required=True)
        if mode not in ('restore','verify'):q.add_argument('--kit',type=path,required=True)
        if mode in ('verify','replay'):q.add_argument('--result',type=path,required=True)
        if mode not in ('verify','check-kit'):q.add_argument('--out',type=path,required=True)
        if mode in ('refine','replay'):q.add_argument('--film',action='store_true')
        if mode=='refine':q.add_argument('--videos',type=path,required=True)
        if mode=='pack':
            pick=q.add_mutually_exclusive_group(required=True)
            pick.add_argument('--result',type=path)
            pick.add_argument('--trained',type=path)
            q.add_argument('--modules',type=path)
    a=p.parse_args()
    if a.mode=='restore':restore(a.zip,a.out)
    elif a.mode=='verify':result_check(a.result)
    elif a.mode=='check-kit':kit_check(a.kit)
    elif a.mode=='pack':pack(a)
    else:compute(a)

if __name__=='__main__':main()
