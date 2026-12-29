"""用透明表情素材和矢量指针生成两个平台的安装包、离线画册和作品预览。"""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import os
import hashlib
import sys

from PIL import Image, ImageChops
from cursors import render, HOT, LAYOUT

ROOT = Path(__file__).resolve().parent
OUT = ROOT/'dist'/'v3'
CACHE = ROOT/'.tmp'/'render'
PACKAGE = 'Xiaoling-Moonbeam-v3'
COUNT = 120


def cache_key(role):
    fingerprint = hashlib.sha256()
    for p in [ROOT/'make.py',ROOT/'art.py',ROOT/'cursors.py',*sorted((ROOT/'assets').glob('*.png'))]:
        fingerprint.update(p.read_bytes())
    return CACHE/(role+'-'+fingerprint.hexdigest()[:10]+'.raw')


def sequence(role):
    filename = cache_key(role)
    n = 128 * 128 * 4
    if not filename.is_file() or filename.stat().st_size != COUNT*n:
        data = b''.join(render(role,i/COUNT).tobytes() for i in range(COUNT))
        filename.write_bytes(data)
    data = filename.read_bytes()
    return [Image.frombytes('RGBA',(128,128),data[i:i+n]) for i in range(0,len(data),n)]


def inspect(role):
    items = sequence(role)
    count = len({img.tobytes() for img in items})
    assert count == COUNT, (role,count)
    edge = 0
    low = 255
    hx,hy = HOT[role]
    for frame in items:
        a = frame.getchannel('A')
        low = min(low,a.getpixel((hx,hy)))
        edge = max(edge, *(a.crop(rect).getextrema()[1] for rect in
                           [(0,0,128,1),(0,127,128,128),(0,0,1,128),(127,0,128,128)]))
    assert edge < 16 and low >= 230, (role,edge,low)
    assert not ImageChops.difference(items[0], render(role,1)).getbbox(alpha_only=False), role
    return f'{role:16} distinct={count:3} edge={edge:3} hotspot={low:3}'


def zip_items(name, pairs):
    archive = OUT/(PACKAGE+'-'+name+'.zip')
    with ZipFile(archive,'w',ZIP_DEFLATED,compresslevel=6) as z:
        for p,entry in pairs:
            z.write(p,PACKAGE+'-'+name+'/'+str(entry).replace(os.sep,'/'))
    with ZipFile(archive) as z:
        assert z.testzip() is None
    print(f'Archive verified: {archive.name} ({archive.stat().st_size/1048576:.2f} MiB)',flush=True)


def package(name):
    # 安装包只收录本次构建用到的文件，排除缓存和调试目录。
    keys = {'Windows':'win', 'macOS':'mac'}
    module = __import__(keys[name])
    where = OUT/name
    where.mkdir(exist_ok=True)
    module.build({r:sequence(r) for r in module.ROLES},HOT,where)
    zip_items(name,[(p,p.relative_to(where)) for p in sorted(where.rglob('*')) if p.is_file()])


def artwork():
    import showcase
    showcase.build(OUT,sequence)


def interactive():
    import gallery
    frames = {r:sequence(r) for r in HOT}
    gallery.build(frames,HOT,OUT/'试用小零.html')
    print('Gallery built.',flush=True)


def source_zip():
    all_files = ('art.py cursors.py gallery.py make.py win.py mac.py showcase.py '
                 'README.md Windows.md macOS.md requirements.txt').split()
    sources = [ROOT/p for p in all_files]+sorted((ROOT/'windows').glob('*.cmd'))+[ROOT/'windows'/'Moonbeam.ps1']
    sources += sorted((ROOT/'assets').glob('*.png')) + [ROOT/'assets'/'美术记录.md']
    zip_items('Source',[(p,p.relative_to(ROOT)) for p in sources])


if __name__=='__main__':
    selected = sys.argv[1:] or ['check','Windows','macOS','preview','gallery','source']
    OUT.mkdir(exist_ok=True,parents=True)
    CACHE.mkdir(exist_ok=True,parents=True)
    if 'check' in selected:
        with ProcessPoolExecutor(max_workers=min(6,os.cpu_count() or 1)) as executor:
            for result in executor.map(inspect,LAYOUT):
                print(result,flush=True)
    for name in ['Windows','macOS']:
        if name in selected:
            package(name)
    if 'preview' in selected: artwork()
    if 'gallery' in selected: interactive()
    if 'source' in selected: source_zip()

