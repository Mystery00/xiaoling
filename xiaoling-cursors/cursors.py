"""指针轮廓与点击坐标共用同一份布局；各状态只为非点击区域设置关键帧。"""
from math import sin, cos, tau
from variants import MINT as MINT_THEME, SUNSET
from art import INK, MILK, HONEY, MINT, path, dot, line, ellipse, group, g, star, portrait, draw, svg, pulse


# 角色、系统热点、头像中心与宽度、表情。各轴单位均为 128 分之一边长。
LAYOUT = {
    'Arrow':       ((7,7),   (78,78,92), 'proud'),
    'Help':        ((7,7),   (77,79,89), 'ask'),
    'AppStarting': ((7,7),   (77,81,84), 'dizzy'),
    'Wait':        ((64,64), (74,78,91), 'wait'),
    'Crosshair':   ((44,44), (88,89,72), 'focus'),
    'IBeam':       ((29,60), (86,78,76), 'read'),
    'NWPen':       ((7,82),  (85,83,80), 'pen'),
    'No':          ((36,36), (83,82,81), 'no'),
    'SizeNS':      ((28,64), (85,76,76), 'vertical'),
    'SizeWE':      ((64,28), (68,85,76), 'horizontal'),
    'SizeNWSE':    ((72,50), (39,88,69), 'diagonal'),
    'SizeNESW':    ((56,50), (89,88,69), 'reverse'),
    'SizeAll':     ((44,44), (87,87,74), 'drag'),
    'UpArrow':     ((31,7),  (82,81,83), 'raise'),
    'Hand':        ((32,8),  (81,80,86), 'link'),
    'Pin':         ((32,8),  (81,80,86), 'peek'),
    'Person':      ((32,8),  (81,80,86), 'person'),
    'OpenHand':    ((44,49), (85,85,76), 'happy'),
    'ClosedHand':  ((42,45), (85,85,76), 'grab'),
    'Copy':        ((7,7),   (77,79,88), 'copy'),
    'Alias':       ((7,7),   (77,79,88), 'star'),
    'ZoomIn':      ((32,32), (88,89,70), 'zoom'),
    'ZoomOut':     ((32,32), (88,89,70), 'surprise'),
    'ContextMenu': ((7,7),   (77,79,88), 'joy'),
    'VerticalIBeam':((60,29),(73,86,76), 'read')
}
SUNSET_LAYOUT = {**LAYOUT, 'Wait': ((64,64), (64,64,86), 'wait')}
HOT = {k:v[0] for k,v in LAYOUT.items()}


def badge(d,paint='teal',w=4.6):
    return line(d,MILK,w+5.8)+path(d,g(paint),INK,w)


def with_border(d,paint,w):
    return line(d,MILK,w+11)+line(d,INK,w+5.5)+line(d,paint,w)


def pointer(t):
    # 箭尖与两侧外沿保持不动。箭尾内嵌的星点做缓慢明暗变化。
    d = 'M7.5 7.5 L65 35 Q68 37 64 38 L38 43 L24 65 Q22 68 21 64 Z'
    b = badge(d,w=5.15)
    b += path('M10.5 11 L60 35 L30 34 L24 58Z','#a3ffe4')
    b += path('M14 15 L53 34 L30 31Z','#f5fff6')
    b += path('M13 19 L29 34 L24 55Z','#58dbc6')
    b += path('M24 58 L31 35 L57 36 L36 40Z','#31ada7')
    b += star(31.5,33,6.4+1.7*sin(t*tau),g('gold'),1.8,7)
    return b


def heart(t):
    d='M0 12 C-28 -3 -11 -21 0 -9 C10 -22 27 -3 0 12Z'
    return group(badge(d,'candy',3.7)+line('M-10 -5 Q-9 -9 -6 -8',MILK,2.45),
                 f'translate(92 {25+2.4*cos(t*tau)}) rotate(12) scale({.86+.16*pulse(t,.58,.2)})')


def spinner(t,x,y,r,large):
    b = ''
    # 一条有固定间隔的流星轨道，头部和末端颜色不同。
    if large:
        b += ellipse(0,0,r,r,'none',MILK,7.3) + ellipse(0,0,r,r,'none',INK,4.1)
        b += ellipse(0,0,r,r,'none','#75e5d6',1.6)
    for i in range(10):
        c = g('gold') if i==0 else g('jade') if i<6 else '#78a3c6'
        radius = (6.2 if large else 5.1)*(1-.063*i)
        a = tau*(2*t-i/12)
        u, v = r*cos(a),r*sin(a)
        if large and not i:
            b += star(u,v,9,g('gold'),2.45,360*t)
        else:
            b += dot(u,v,radius+2.65,MILK)+ellipse(u,v,radius,radius,c,INK,2.45)
    return group(b,f'translate({x} {y})')


def tool_badge(role,t):
    w = tau*t
    if role == 'Arrow':
        return (star(89,19+2*cos(w),7+1.6*sin(w),g('gold'),2.5,12*sin(w))+
                star(109,29+2*sin(w),4.5+1.6*cos(w),MINT,1.8))
    if role == 'AppStarting': return spinner(t,94,26,16,False)
    if role == 'Help':
        q = with_border('M-12 -9 C-11 -23 13 -22 12 -8 Q12 -3 5 0 Q-1 2 -1 7',HONEY,7)
        q += dot(-1,18,8.5,MILK)+ellipse(-1,18,5.9,5.9,HONEY,INK,2.8)
        q += line('M-11 -10 Q-10 -14 -6 -16', MILK,1.9)
        return group(q,f'translate(94 {27+1.5*cos(w)}) rotate({12*sin(w)}) scale(.80)')
    if role=='Pin':
        pin = badge('M0 20 C-4 14 -15 4 -15 -4 A15 15 0 0 1 15 -4 Q15 5 0 20Z','gold',3.6)
        pin+=ellipse(0,-4,5.75,5.75,MILK,INK,2.85)
        return group(pin,f'translate(94 {24+2*cos(w)}) rotate({-10*sin(w)}) scale(.88)')
    if role=='Person':
        d='M-18 16 C-17 0 17 0 18 16Z M-10 -8 A10 10 0 1 0 10 -8 A10 10 0 1 0 -10 -8Z'
        return group(badge(d,'gold',4), f'translate(94 {26+2*cos(w)}) scale(.92)')
    if role=='Hand': return heart(t) + star(113,16+2*sin(w),5.2+1.1*cos(w),HONEY,1.95)
    if role=='Copy':
        b=dot(0,0,21,MILK)+ellipse(0,0,18,18,g('gold'),INK,3.6)+line('M-9 0 H9 M0 -9 V9',INK,5.6)
        return group(b,f'translate(94 {25+2*cos(w)}) scale(.94)')
    if role=='Alias':
        b=badge('M-18 13 Q-18 -5 1 -7 V-16 L20 -2 L1 13 V5 Q-11 4 -18 13Z','gold',3.9)
        return group(b,f'translate({94+2*sin(w)} {24+2*cos(w)})')
    if role=='ContextMenu':
        b = badge('M-18 -16 H18 Q21 -16 21 -13 V13 Q21 16 18 16 H-18 Q-21 16 -21 12 V-13 Q-21 -16 -18 -16Z','gold',3.85)
        return group(b+line('M-11 -7 H11 M-11 0 H11 M-11 7 H4',INK,3.8),f'translate(94 {24+2*cos(w)})')
    return ''


def gloves(role,t):
    w=tau*t
    if role in ('Hand','Person','Pin'):
        d=('M23 44 L23 14 A8 8 0 1 1 39 14 V32 Q48 27 52 37 Q62 34 65 44 '
           'Q76 42 76 53 V65 Q75 72 68 82 L37 84 Q26 81 21 71 L8 53 C2 43 13 35 23 44Z')
        b = badge(d)
        b += path('M35 16 V50 H28 V16 Q29 9 35 16 M12 45 Q16 42 21 48 L30 61 L26 64Z','#b5ffea')
        b += line('M23 46 L23 51 M39 31 V43 M52 37 V45 M65 44 V48',INK,3.88)
        b += line('M28 28 V15 Q28 11 32 11 M12 48 Q13 45 16 46',MILK,2.97)
        b += line('M28 73 Q31 79 39 80 L52 80','#258e91',2.9)
        b += star(36,61,7+sin(w),g('gold'),1.9,10)
        return group(b,'translate(1 2)')
    if role=='OpenHand':
        d=('M20 44 L12 23 C9 13 20 10 24 18 L32 34 L29 13 C28 3 41 2 42 12 L46 32 L48 14 '
           'C49 4 62 7 61 16 L59 36 L66 24 C70 15 81 20 78 29 L71 52 Q70 64 61 74 L34 78 '
           'Q25 76 18 67 L7 51 C2 43 10 35 20 44Z')
        return group(badge(d)+line('M20 44 L26 51 M16 21 L20 29 M34 13 L36 22 M53 14 L52 23',MILK,2.65)+star(44,54,9+sin(w),g('gold'),2.1),'translate(2 3)')
    d=('M15 37 V29 Q15 17 29 19 Q33 8 45 14 Q56 10 61 21 Q73 18 74 32 V49 Q74 63 63 70 '
       'L34 77 Q18 73 11 56 C6 45 7 38 15 37Z')
    b=badge(d)+line('M15 37 H29 C41 37 39 52 30 52 H24 M29 19 V37 M45 14 V38 Q45 48 37 46 M61 21 V41 Q58 52 45 42 M61 41 Q67 47 74 41',INK,3.8)
    return b+line('M20 31 Q18 24 24 24 M34 30 V23 Q34 18 39 18 M50 31 V19',MILK,2.7)


def cross(t):
    d = 'M44 10 V31 M44 57 V78 M10 44 H31 M57 44 H78'
    return with_border(d,MINT,3.6)+dot(44,44,7.2,MILK)+ellipse(44,44,4,4,HONEY,INK,3.2)


def beam(role):
    d='M29 15 V105 M13 11 Q28 10 29 17 Q31 10 45 11 M13 109 Q28 110 29 103 Q31 110 45 109'
    body = with_border(d,MINT,4.8)
    body += line('M28 19 V100',MILK,1.3)
    return group(body,'matrix(0 1 1 0 0 0)' if role=='VerticalIBeam' else '')


def resize(role,t):
    w=t*tau
    x,y=HOT[role]
    if role=='SizeAll':
        d = 'M0 -38 L14 -21 H6 V-6 H21 V-14 L38 0 L21 14 V6 H6 V21 H14 L0 38 L-14 21 H-6 V6 H-21 V14 L-38 0 L-21 -14 V-6 H-6 V-21 H-14Z'
        body=badge(d,w=4.1)+ellipse(0,0,5,5,g('gold'),INK,2.4)
        return group(body,f'translate({x} {y})')
    a = {'SizeNS':90, 'SizeWE':0, 'SizeNWSE':45, 'SizeNESW':-45}[role]
    d = 'M-54 0 L-32 -18 V-7 H32 V-18 L54 0 L32 18 V7 H-32 V18Z'
    body=badge(d,w=4.6)
    body+=path('M-47 -1 L-35 -11 V-4 H35 V-11 L47 -1Z','#d3fff6')
    body+=path('M-47 2 L-35 11 V4 H35 V11 L47 2Z','#2caaa1')
    body+=ellipse(0,0,4.3,4.3,g('gold'),INK,2.3)
    for side in (-1,1):
        body+=group(line('M0 -3 L4 0 L0 3','#218987',2.35),f'scale({side} 1) translate({17+6*sin(w)} 0)')
    return group(body, f'translate({x} {y}) rotate({a})')


def thinking(t):
    """月牙浮在视线前方，三点按顺序跳动，每秒传递一次。"""
    w = tau*t
    crescent = 'M3 -17 C-17 -21 -25 5 -11 15 C0 23 16 15 17 4 C4 12 -10 -4 3 -17Z'
    moon = badge(crescent, 'gold', 3.7) + line('M-9 -10 Q-15 -5 -13 3', MILK, 2.3)
    body = group(moon, f'translate(28 {27+1.8*cos(w)}) rotate({-9+14*sin(w)}) scale(.94)')
    body += star(40,19+1.6*sin(w),8.5+1.7*cos(2*w),g('jade'),2.2,16*sin(w))
    for i in range(3):
        bounce = pulse(2*t, .18+i*.22, .25, 0)
        x, y = 10+12*i, 61-5.8*bounce
        r = 3.55+.8*bounce
        body += dot(x,y,r+2.4) + ellipse(x,y,r,r,g('jade') if i != 1 else MILK,INK,2.45)
    return body


def symbol(role,t,variant=MINT_THEME):
    if role in ('Arrow','Help','AppStarting','Copy','Alias','ContextMenu'):
        return group(pointer(t),'translate(7 7) scale(.87) translate(-7 -7)')
    if role in ('Hand','Pin','Person','OpenHand','ClosedHand'): return gloves(role,t)
    if role=='Crosshair': return cross(t)
    if role in ('IBeam','VerticalIBeam'): return beam(role)
    if role.startswith('Size'): return resize(role,t)
    if role=='UpArrow':
        return (badge('M31 7 L54 37 H41 V91 H21 V37 H8Z')+line('M27 41 V84',MILK,3.6)
                +star(31,29,7.2+sin(t*tau),g('gold'),2.2))
    if role=='No':
        ring='M36 13 A23 23 0 1 0 36 59 A23 23 0 1 0 36 13 M20 20 L52 52'
        return with_border(ring,'#ff7885',9.5)+line('M15 33 A21 21 0 0 1 33 15','#ffe9c9',2.8)
    if role=='NWPen':
        d='M7 82 L13 58 L61 10 Q66 5 72 10 L80 18 Q84 23 78 28 L30 76Z'
        b=badge(d)+path('M8 80 L14 59 L29 75Z','#ffda96',INK,3.2)
        b+=path('M9 79 L11 68 L19 77Z',INK,INK,2.1)
        b+=path('M55 16 L61 10 Q66 5 72 10 L80 18 Q84 23 78 28 L72 34Z',g('candy'),INK,3.2)
        return b+line('M50 21 L67 39',INK,3.5)+line('M21 59 L49 31',MILK,3.65)
    if role in ('ZoomIn','ZoomOut'):
        d='M48 56 L61 70'
        b = with_border(d,MINT,11.8)
        b+=ellipse(32,32,30.6,30.6,MILK)+ellipse(32,32,26,26,g('jade'),INK,4.2)
        b+=ellipse(32,32,18.8,18.8,MILK,INK,2.7)
        return b+line('M22 32 H42'+(' M32 22 V42' if role=='ZoomIn' else ''),INK,5.4)
    if role=='Wait':
        return thinking(t) if variant == MINT_THEME else spinner(t,64,64,49.5,True)
    raise KeyError(role)


def source(role,t,preview=False,variant=MINT_THEME):
    layout = SUNSET_LAYOUT if variant == SUNSET else LAYOUT
    _,(x,y,width),mood = layout[role]
    head = group(portrait(t,mood,variant),f'translate({x} {y}) scale({width/100}) translate(-50 -50)')
    pointer_art = symbol(role,t,variant)
    front = role in ('Crosshair','SizeAll')
    pieces = head+pointer_art if front else pointer_art+head
    return svg(pieces+tool_badge(role,t),preview=preview,variant=variant)


def render(role,t,px=128,ss=3,variant=MINT_THEME):
    return draw(source(role,t,variant=variant),px,ss)
