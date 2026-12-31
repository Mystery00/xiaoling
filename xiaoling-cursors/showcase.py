"""使用角色图稿排版总览，并用成品动画帧制作聊天用的小样。"""
from math import sin
from random import Random
from PIL import Image, ImageDraw, ImageFont
from cursors import LAYOUT, render
from art import draw, group, svg, portrait
from gallery import NAMES
from variants import MINT


def label(im,x,y,text,px,ink='#152542',bold=False,anchor='lm'):
    font_candidates = [
        'msyhbd.ttc' if bold else 'msyh.ttc',
        '/System/Library/Fonts/PingFang.ttc',
        '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
    ]
    for name in font_candidates:
        try:
            f=ImageFont.truetype(name,px)
            break
        except OSError:
            continue
    else:
        raise OSError("A Chinese font is required for the preview")
    ImageDraw.Draw(im).text((x,y),text,font=f,fill=ink,anchor=anchor)


def night(width,height):
    im=Image.new('RGBA',(width,height),'#1a203f')
    pen=ImageDraw.Draw(im)
    for y in range(height):
        u=y/height
        pen.line((0,y,width,y),fill=(23+int(24*u),31+int(12*u),54+int(22*u),255))
    rng=Random(38)
    for i in range(width//8):
        x,y,r=rng.randrange(width),rng.randrange(height),rng.uniform(.3,1.2)
        pen.ellipse((x-r,y-r,x+r,y+r),fill=rng.choice(['#49546d','#635979','#3b546c']))
    for i in (0,1):
        pts=[(x,height*(.47+.37*sin(5*x/width-.75+i*.38)+.035*i)) for x in range(800 if width>1000 else 0,width)]
        pen.line(pts,fill=['#48456b','#344860'][i],width=1)
    for k in range(6):
        x=width*(.019+.192*k)
        if width>1000 and x<800:
            continue
        y=height*(.38+.31*sin(5*x/width-.98))
        r=4+2*(k%2)
        pen.polygon([(x-r,y),(x-r*.21,y-r*.26),(x,y-r*1.3),(x+r*.21,y-r*.26),
                     (x+r,y),(x+r*.21,y+r*.26),(x,y+r*1.3),(x-r*.21,y+r*.26)],
                    fill=['#f6c378','#8edacc'][k%2])
    return im


def samples(folder,sequence,variant):
    preview = ['Arrow','Hand','Wait','No','Copy']
    offsets = [0,11,25,24,50]
    strips = [sequence(role) for role in preview]
    bg=night(850,186)
    def frame(n):
        canvas=bg.copy()
        for i,strip in enumerate(strips):
            canvas.alpha_composite(strip[(n+offsets[i])%120],(29+166*i,29))
        return canvas.convert('RGB')
    # GIF 的时间粒度为 10 毫秒，使用 4 个时间单位，覆盖完整的两秒周期。
    # 放大版从原始动画工程渲染，便于看清细碎刘海和眼神变化。
    closeup = night(896,226)
    samples=[]
    for i in range(50):
        shot=closeup.copy()
        for j,key in enumerate(preview[:4]):
            phase=((round(i*120/50)+offsets[j])%120)/120
            shot.alpha_composite(render(key,phase,186,2,variant),(19+224*j,20))
        samples.append(shot.convert('RGB'))
    palette=Image.new('RGB',(896,226*5))
    for i in range(5):
        palette.paste(samples[i*10],(0,226*i))
    colors=palette.quantize(colors=256,method=Image.Quantize.MEDIANCUT,dither=Image.Dither.NONE)
    gifs=[s.quantize(palette=colors,dither=Image.Dither.NONE) for s in samples]
    gifs[0].save(folder/'表情小样.gif',save_all=True,append_images=gifs[1:],duration=40,
                 optimize=False,loop=0,disposal=1)
    full=[frame(i) for i in range(120)]
    full[0].save(folder/'月光信号.webp',save_all=True,append_images=full[1:],
                 lossless=True,method=2,duration=[17,16,17]*40,loop=0)


def poster(folder,variant):
    w=1440
    im=Image.new('RGBA',(w,1730),'#f7f9f8')
    bg=night(w,316)
    im.paste(bg)
    label(im,80,82,'原 点 · 零    /    收 工 以 后    /    ' + ' '.join(variant.title),25,'#8be5cc',True)
    label(im,74,159,'小零 · 月光信号',76,'#fffaf0',True)
    label(im,80,250,'Windows  17 款     /     macOS  21 款       ·       60 帧/秒',28,'#dddff4')
    im.alpha_composite(draw(svg(group(portrait(.58,'link',variant),'translate(5 6)'),110,variant=variant),304,2),(1030,6))
    pen=ImageDraw.Draw(im)
    for x,y,r in [(967,139,19),(995,107,11),(1331,177,16),(1346,207,7)]:
        pen.polygon([(x-r,y),(x-r*.25,y-r*.23),(x,y-1.25*r),(x+r*.25,y-r*.23),
                     (x+r,y),(x+r*.25,y+r*.23),(x,y+1.25*r),(x-r*.25,y+r*.23)],fill='#ffd26c')
    offsets=[.57,.29,.08,.19,.28,.13,.44,.54,.33,.68,.28,.72,.52,.58,.56,.36,.21,.55,.53,.58,.16,.25,.52,.47,.24]
    for i,role in enumerate(LAYOUT):
        row,col=divmod(i,5)
        cx=180+col*270
        y=358+row*269
        if row and not col: pen.line((74,y-22,w-74,y-22),'#d7e2e3',2)
        im.alpha_composite(render(role,offsets[i],176,3,variant),(cx-88,y))
        label(im,cx,y+213,NAMES[role],28,'#2b3a54',True,'mm')
    im.convert('RGB').save(folder/'全套图鉴.png')


def build(folder,sequence,variant=MINT):
    poster(folder,variant)
    samples(folder,sequence,variant)
    print("Previews ready.",flush=True)
