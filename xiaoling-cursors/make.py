"""用透明表情素材和矢量指针生成两个平台的安装包、离线画册和作品预览。"""
from concurrent.futures import ProcessPoolExecutor
from argparse import ArgumentParser
from functools import partial
from variants import MINT, SUNSET, VARIANTS, ROOT
from zipfile import ZipFile, ZIP_DEFLATED
import os
import hashlib

from PIL import Image, ImageChops
from cursors import render, HOT, LAYOUT

CACHE = ROOT/'.tmp'/'render'
COUNT = 120
TARGETS = ['check','Windows','macOS','preview','gallery','source']


def cache_key(role, variant=MINT):
    fingerprint = hashlib.sha256(variant.name.encode())
    sources = [ROOT/name for name in ('variants.py','make.py','art.py','cursors.py')]
    for p in sources + sorted(variant.assets.rglob('*.png')):
        fingerprint.update(p.relative_to(ROOT).as_posix().encode())
        fingerprint.update(hashlib.sha256(p.read_bytes()).digest())
    return CACHE / f'{variant.name}-{role}-{fingerprint.hexdigest()[:16]}.raw'


def sequence(role, variant=MINT):
    filename = cache_key(role, variant)
    filename.parent.mkdir(exist_ok=True, parents=True)
    n = 128 * 128 * 4
    if not filename.is_file() or filename.stat().st_size != COUNT*n:
        data = b''.join(render(role,i/COUNT,variant=variant).tobytes() for i in range(COUNT))
        filename.write_bytes(data)
    data = filename.read_bytes()
    return [Image.frombytes('RGBA',(128,128),data[i:i+n]) for i in range(0,len(data),n)]


def inspect(role, variant=MINT):
    items = sequence(role, variant)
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
    assert not ImageChops.difference(items[0], render(role,1,variant=variant)).getbbox(alpha_only=False), role
    return f'{role:16} distinct={count:3} edge={edge:3} hotspot={low:3}'


def zip_items(variant, name, pairs):
    archive = variant.output/(variant.package+'-'+name+'.zip')
    with ZipFile(archive,'w',ZIP_DEFLATED,compresslevel=6) as z:
        for p,entry in pairs:
            z.write(p,variant.package+'-'+name+'/'+str(entry).replace(os.sep,'/'))
    with ZipFile(archive) as z:
        assert z.testzip() is None
    print(f'Archive verified: {archive.name} ({archive.stat().st_size/1048576:.2f} MiB)',flush=True)


def package(name, variant):
    # 安装包只收录本次构建用到的文件，排除缓存和调试目录。
    keys = {'Windows':'win', 'macOS':'mac'}
    module = __import__(keys[name])
    where = variant.output/name
    where.mkdir(exist_ok=True)
    module.build({r:sequence(r,variant) for r in module.ROLES},HOT,where,variant)
    if name == 'macOS':
        files = [where / e.filename for e in module.editions(variant)] + [where/'macOS.md']
    else:
        files = [where/'Cursors'/(r+'.ani') for r in module.ROLES]
        files += [where/p.name for p in (ROOT/'windows').iterdir() if p.suffix in ('.cmd','.ps1')]
        files += [where/'Windows.md', where/'SHA256SUMS']
    zip_items(variant,name,[(p,p.relative_to(where)) for p in files])


def source_zip(variant):
    files = ('art.py cursors.py gallery.py make.py win.py mac.py showcase.py variants.py '
             'test_cursors.py review.py README.md Windows.md macOS.md requirements.txt')
    sources = [ROOT/p for p in files.split()]
    sources += sorted((ROOT/'windows').glob('*.cmd')) + [ROOT/'windows'/'Moonbeam.ps1']
    for v in (MINT,SUNSET):
        sources += sorted(v.assets.glob('*.png')) + [v.assets/'美术记录.md']
    zip_items(variant,'Source',[(p,p.relative_to(ROOT)) for p in sources])


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--variant', choices=VARIANTS, default='v4')
    parser.add_argument('targets', nargs='*', metavar='TARGET', help=', '.join(TARGETS))
    args = parser.parse_args()
    selected = args.targets or TARGETS
    if set(selected) - set(TARGETS):
        parser.error('Unknown target: ' + ', '.join(sorted(set(selected) - set(TARGETS))))
    variant = VARIANTS[args.variant]
    out = variant.output
    out.mkdir(exist_ok=True,parents=True)
    frames = partial(sequence, variant=variant)
    if 'check' in selected:
        with ProcessPoolExecutor(max_workers=min(6,os.cpu_count() or 1)) as executor:
            for result in executor.map(partial(inspect, variant=variant), LAYOUT):
                print(result,flush=True)
    for name in ['Windows','macOS']:
        if name in selected:
            package(name,variant)
    if 'preview' in selected:
        import showcase
        showcase.build(out,frames,variant)
    if 'gallery' in selected:
        import gallery
        gallery.build({r:frames(r) for r in HOT},HOT,out/'试用小零.html',variant)
        print('Gallery built.',flush=True)
    if 'source' in selected:
        source_zip(variant)


if __name__=='__main__':
    main()
