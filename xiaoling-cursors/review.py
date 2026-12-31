"""读取实际导出的 macOS 图集及 128 像素母版，制作两张 v4 审稿图。"""
from io import BytesIO
import plistlib

from PIL import Image, ImageChops, ImageDraw, ImageStat

import mac
from cursors import HOT
from make import sequence
from showcase import label
from variants import MINT, ROOT

TMP = ROOT / '.tmp'
DAY, NIGHT = '#f0f5f4', '#1b2340'
INK, TEAL = '#352c44', '#186d65'


def sheet(cape, role, index=1):
    key = mac._identifier(mac.ROLES[role][0])
    blob = cape['Cursors'][key]['Representations'][index]
    return Image.open(BytesIO(blob))


def frame(strip, i):
    n = strip.width
    return strip.crop((0,n*i,n,n*(i+1)))


def wait_review(cape):
    frames = sequence('Wait')
    small = sheet(cape,'Wait',0)
    im = Image.new('RGB',(1700,1610),'#fffdf9')
    d = ImageDraw.Draw(im)
    label(im,48,60,'薄荷回眸   /   忙碌',42,INK,True)
    label(im,1646,63,'每 10 帧取样   ·   60 帧/秒   ·   2 秒循环   ·   准星为热点 (64, 64)',23,TEAL,True,'rm')
    for i in range(12):
        y = 130 + (i//6)*714
        x = 44+(i%6)*270
        n = 10*i
        label(im,x+130,y,f't = {i}/12     ·     {n:03d}',21,INK,True,'mm')
        large = frames[n].resize((256,256),Image.Resampling.LANCZOS)
        for j,bg in enumerate((DAY,NIGHT)):
            top = y+34+j*320
            d.rectangle((x,top,x+259,top+316),bg)
            im.paste(large,(x+2,top),large)
            cx,cy = x+2+2*HOT['Wait'][0]+1,top+2*HOT['Wait'][1]+1
            for w,c in [(3,'#fffdf9'),(1,'#db2658')]:
                d.line((cx-10,cy,cx+10,cy),c,w)
                d.line((cx,cy-10,cx,cy+10),c,w)
            for side,offset in ((48,48),(64,170)):
                tile = frame(small,n) if side==48 else frames[n].resize((64,64),Image.Resampling.LANCZOS)
                im.paste(tile,(x+offset,top+282-side//2),tile)
                label(im,x+offset-8,top+282,str(side),16,INK if not j else 'white',False,'rm')
    label(im,48,1576,'上图为母版放大，下方依次为 48 px 与 64 px 实寸。请在 100% 缩放下查看。',20,TEAL)
    im.save(TMP/'v4_review_wait.png',icc_profile=mac.SRGB)


def compare(standard, fixed):
    im = Image.new('RGB',(1520,1350),'#fffdf9')
    d = ImageDraw.Draw(im)
    label(im,52,62,'薄荷回眸   /   色彩预补偿',40,INK,True)
    label(im,1468,62,'60 fps  ·  96 px 图集  ·  同帧对照',23,TEAL,True,'rm')
    for x,title in [(50,'指针'),(270,'标准 sRGB'),(620,'P3Fix 预补偿'),(970,'RGB 平均绝对差   /   0–255')]:
        label(im,x,148,title,24,INK,True)
    for i,(role,n) in enumerate([('Arrow',0),('Hand',66),('Wait',37),('No',35)]):
        y = 186+i*260
        a,b = sheet(standard,role), sheet(fixed,role)
        diff = ImageChops.difference(a,b)
        if diff.getchannel('A').getbbox():
            raise ValueError('Alpha mismatch: '+role)
        # 按透明度加权，排除透明区，并降低边缘近透明像素的权重。
        rgb = ImageChops.multiply(diff.convert('RGB'),a.getchannel('A').convert('RGB'))
        weight = ImageStat.Stat(a.getchannel('A')).sum[0]
        means = [255*k/weight for k in ImageStat.Stat(rgb).sum]
        d.line((46,y,1470,y),'#d9e3e2',2)
        label(im,50,y+97,role,30,INK,True)
        label(im,50,y+145,f'帧 {n:03d}',21,TEAL)
        for x,strip in [(238,a),(588,b)]:
            image = frame(strip,n)
            large = image.resize((228,228),Image.Resampling.LANCZOS)
            d.rectangle((x,y+14,x+332,y+245),DAY)
            im.paste(large,(x,y+15),large)
            d.rectangle((x+228,y+14,x+332,y+245),NIGHT)
            im.paste(image,(x+233,y+82),image)
        for j,(value,c) in enumerate(zip(means,('#ba5263','#26806c','#536ca9'))):
            row = y+66+j*49
            label(im,970,row,'RGB'[j],23,c,True)
            d.rounded_rectangle((1015,row-7,1335,row+7),7,'#e9eceb')
            d.rounded_rectangle((1015,row-7,1015+min(320,value*16),row+7),7,c)
            label(im,1360,row,f'{value:.2f}',23,INK,True)
        print(role,'mean absolute RGB delta:',[round(v,3) for v in means],'alpha delta: 0')
    label(im,50,1257,'统计覆盖 120 帧，按透明度加权。条形满刻度为 20 级。所有像素的 Alpha 差异均为 0。',21,TEAL,True)
    label(im,50,1301,'两列均按 sRGB 显示，浅底放大、深底实寸。右列是文件中的预补偿数值，实际光标效果需在目标屏幕确认。',20,INK)
    im.save(TMP/'v4_p3_compare.png',icc_profile=mac.SRGB)


if __name__ == '__main__':
    TMP.mkdir(exist_ok=True)
    def read(tail):
        file = MINT.output/'macOS'/(MINT.package+'-60fps'+tail+'.cape')
        return plistlib.loads(file.read_bytes())
    standard = read('')
    wait_review(standard)
    compare(standard,read('-P3Fix'))
