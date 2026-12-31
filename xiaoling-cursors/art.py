"""《月光信号》逐层绘制小零和功能符号。指针画布为 128 格，肖像归一到 100 格。"""
from math import sin, cos, pi, tau
from io import BytesIO
from variants import MINT as MINT_THEME, SUNSET
from base64 import b64encode
from functools import lru_cache
import resvg_py
from PIL import Image

INK = '#16182f'
MILK = '#fffdf4'
MINT = '#71f5cf'
HONEY = '#ffcb5b'


def path(d, fill='none', stroke='none', w=0, extra=''):
    return f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{w}" {extra}/>'


def line(d, c=INK, w=1.3):
    return path(d, 'none', c, w)


def ellipse(x, y, rx, ry, c, stroke='none', w=0):
    return f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" fill="{c}" stroke="{stroke}" stroke-width="{w}"/>'


def dot(x, y, r, c= MILK):
    return ellipse(x, y, r, r, c)


def group(body, transform='', extra=''):
    return f'<g transform="{transform}" {extra}>{body}</g>'


def grad(key, colors, coords='x2="0%" y2="100%"', kind="linearGradient"):
    parts = ''.join(f'<stop offset="{k}" stop-color="{v}"/>' for k, v in colors)
    return f'<{kind} id="{key}" {coords}>{parts}</{kind}>'


def g(name):
    return f'url(#{name})'


DEFS = ''.join([
    grad('jade', [(0,'#dffff1'),(.33,'#8dffdf'),(.74,'#5bdfc9'),(1,'#34a59d')]),
    grad('gold', [(0,'#fffee0'),(.32,'#ffe583'),(.7,'#ffbf4c'),(1,'#ff8957')]),
    grad('candy',[(0,'#fff0e5'),(.27,'#ff9c9d'),(1,'#f04d78')]),
    grad('teal',[(0,'#c6fff0'),(.52,'#74f0cb'), (1,'#23b6a9')], 'x2="32%" y2="100%"')
])

def star(x, y, r, color=HONEY, width=0, angle=0):
    d = 'M0 -1 Q.22 -.19 .88 0 Q.22 .19 0 1 Q-.22 .19 -.88 0 Q-.22 -.19 0 -1Z'
    body = (line(d,MILK,(width*2+3.6)/r)+line(d,INK,2*width/r) if width else '')+path(d,color)
    return group(body, f'translate({x} {y}) rotate({angle}) scale({r})')


def pulse(t, center, width, hold=.16):
    # 圆周距离避免跨周期时产生接缝。睁眼和闭眼都有停留。
    u = abs((t - center + .5) % 1 - .5) / width
    return .5 + .5*cos(pi*max(0,min(1,(u-hold)/(1-hold))))


# 托腮单独成图，不能与浅笑组交叉叠眼。
EXPRESSIONS = ('gaze','closed','wink','pout')
IMAGES = {SUNSET: EXPRESSIONS, MINT_THEME: EXPRESSIONS + ('wait',)}
XMLNS = 'xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"'
# 图层范围使用原始素材坐标。耳机、轮廓、发丝和眼睛以外的皮肤一直由底图提供。
SUNSET_ZONES = {
    'eyes':'M313 635 L720 451 L774 531 L700 629 L465 749 L363 753Z',
    'right':'M522 550 L720 451 L771 522 L717 604 L598 656 L555 638Z',
    'smile':'M524 764 L677 705 L723 758 L573 854 L521 823Z',
    'brow':'M327 601 L633 430 L695 482 L363 677Z',
}


# 沿刘海和眼睑的斜率分开左右眼。眉、眼的分界绕过两处交叉的外接矩形。
LEFT = 'M355 710 L390 710 L420 692 L460 680 L511 700 L554 716 L541 772 L455 802 L355 800Z'
RIGHT = ('M550 631 L580 608 L600 603 L650 585 L666 582 L672 581 L679 581 L680 580 L686 580 L696 579 L721 579 L776 586 '
         'L777 654 L739 669 L662 683 L589 723 L550 704Z')
MINT_ZONES = {
    'eyes': LEFT + RIGHT,
    # 单眼眨眼时两颊同步变红，右颊与上方睫毛放在同一裁剪区，避免叠加接缝。
    'right': ('M550 631 L580 608 L600 603 L650 585 L666 582 L672 581 L679 581 L680 580 L686 580 L696 579 L721 579 L776 586 '
              'L773 746 L663 760 L638 704 L578 720 L550 704Z '
              'M452 787 L518 772 L527 824 L465 844Z'),
    'brow': ('M366 663 L433 623 L460 652 L460 680 L420 692 L390 710 L355 710Z '
             'M503 582 L591 520 L700 530 L721 579 L696 579 L686 580 L680 580 L679 581 L672 581 L666 582 L650 585 L600 603 L580 608 L550 631 L506 639Z'),
    'smile': 'M531 795 L652 764 L696 777 L688 865 L563 877 L529 843Z',
}
ZONES = {SUNSET: SUNSET_ZONES, MINT_THEME: MINT_ZONES}
ANCHORS = {SUNSET: ((733,325), (896,689)), MINT_THEME: ((783.5,439.5), (887.5,774.0))}
WAIT_ANCHORS = ((781.0,445.5), (883.0,774.0))


def uri(data):
    return 'data:image/png;base64,' + b64encode(data).decode('ascii')


@lru_cache(maxsize=16)
def sheet(name,res,variant=MINT_THEME):
    # 根据输出分辨率缓存合适等级的纹理，避免每帧重复解码全尺寸图片。
    original = (variant.assets/(name+'.png')).read_bytes()
    if res < 1254:
        doc = f'<svg {XMLNS} width="1254" height="1254"><image width="1254" height="1254" xlink:href="{uri(original)}"/></svg>'
        original = resvg_py.svg_to_bytes(svg_string=doc,width=res,height=res,skip_system_fonts=True)
    return f'<image id="xl-{name}" width="1254" height="1254" xlink:href="{uri(original)}"/>'


@lru_cache(maxsize=32)
def textures(names=None,res=512,variant=MINT_THEME):
    if names is None:
        names = IMAGES[variant]
    masks = ''.join(f'<clipPath id="xl-{key}">{path(zone,"white")}</clipPath>' for key,zone in ZONES[variant].items())
    return masks+''.join(sheet(key,res,variant) for key in names)


def layer(name,weight=1,zone=None):
    if weight < .00001:
        return ''
    use = f'<use xlink:href="#xl-{name}" opacity="{weight:.5f}"/>'
    if zone:
        return group(use,extra=f'clip-path="url(#xl-{zone})"')
    return use


def portrait(t,mood,variant=MINT_THEME):
    # 头部只作整体刚性运动，眨眼与唇形各用画好的表情关键帧。
    w = tau*t
    smile = mood in ('link','happy','joy','star','person','copy','raise','peek','drag')
    shy = mood in ('link','star','copy','person','peek','raise')
    unhappy = mood in ('no','grab')
    still = mood in ('focus','read','pen','vertical','horizontal','diagonal','reverse')
    thought = mood in ('wait','dizzy','ask','surprise','zoom')
    tilt = pulse(t,.55,.29,.08)
    beat = pulse(t,.59,.20,.25)
    angle = 1.35*sin(w-.7)
    if smile:
        angle -= 3.5*tilt
    if unhappy:
        angle += 3.5*sin(3*w)*tilt
    if thought:
        angle += 3.7*tilt
    if still:
        angle *= .6
    vx = (2.2 if unhappy else .34)*sin(w*3 if unhappy else w)
    vy = (.72 if still else 1.16)*cos(w)
    if smile:
        vy -= .64*beat
    # 先出现浅笑，再眨眼。单眼和双眼的持续时间不同，避免连眨。
    blink = pulse(t,.665,.057,.19)
    wink = pulse(t,.55,.133,.54)
    if mood in ('happy','joy','drag'):
        blink = pulse(t,.57,.195,.49)
    if unhappy:
        blink = pulse(t,.54,.096,.23)
    if mood=='wait':
        blink = pulse(t,.71,.128,.60)
    waiting = variant == MINT_THEME and mood == 'wait'
    if waiting:
        angle = 1.8*sin(w-.8) + 1.35*tilt
        vx, vy = .45*sin(w), 1.45*cos(w)
    body = layer('wait' if waiting else 'gaze')
    if unhappy:
        body+=layer('pout',.87+.13*tilt,'brow')+layer('pout',.95+.05*tilt,'smile')
    if smile:
        body+=layer('wink',.25+.75*pulse(t,.57,.29,.34),'smile')
    if shy:
        body+=layer('wink',wink,'right')
    elif not waiting:
        body+=layer('closed',blink,'eyes')
    # 薄荷发夹与月牙耳坠的亮点沿着饰品移动。眼睛、鼻梁和嘴唇不叠加手绘线条。
    (cx,cy),(mx,my) = WAIT_ANCHORS if waiting else ANCHORS[variant]
    shimmer = pulse(t,.31,.21,.01)
    if shimmer > .001:
        u = sin(w-1.95) if variant == SUNSET else 0
        body += group(star(cx+20*u,cy+28*u,11+23*shimmer,'#fffde2',angle=32*sin(w)),
                      extra=f'opacity="{.89*shimmer}"')
    glow = pulse(t,.78,.205,.01)
    if glow > .001:
        body += group(star(mx,my,11+24*glow,'#fffce3',angle=25*cos(w)),
                      extra=f'opacity="{glow*.91}"')
    return group(body,f'translate({50+vx} {50+vy}) rotate({angle}) scale(.0774) translate(-627 -627)')


def svg(body,size=128,preview=False,res=320,variant=MINT_THEME):
    # 仅对矢量轮廓换墨色，在插入 PNG 数据之前完成。
    if variant == MINT_THEME:
        body = body.replace(INK, '#412c3c')
    shared = ''
    if not preview:
        used = tuple(key for key in IMAGES[variant] if f'href="#xl-{key}"' in body)
        if used:
            shared = textures(used,res,variant)
    return f'<svg {XMLNS} viewBox="0 0 {size} {size}" stroke-linejoin="round" stroke-linecap="round"><defs>{DEFS}{shared}</defs>{body}</svg>'



def draw(source, pixels=128, ss=3):
    data = resvg_py.svg_to_bytes(svg_string=source,skip_system_fonts=True,width=pixels*ss,height=pixels*ss)
    im = Image.open(BytesIO(data)).convert('RGBA')
    return im.resize((pixels,pixels),Image.Resampling.LANCZOS) if ss>1 else im
