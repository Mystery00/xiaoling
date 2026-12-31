"""输出无网络依赖、可逐帧检查和试用的本地指针画册。"""
from base64 import b64encode
import gzip
from io import BytesIO
import json
from pathlib import Path
import re
from xml.etree import ElementTree as ET

from PIL import Image, features
import art
from variants import MINT
from cursors import source


NAMES = {
    "Arrow": "正常选择", "Help": "帮助选择", "AppStarting": "后台运行", "Wait": "忙碌",
    "Crosshair": "精确选择", "IBeam": "文本选择", "NWPen": "手写笔", "No": "不可用",
    "SizeNS": "垂直调整", "SizeWE": "水平调整", "SizeNWSE": "左上右下",
    "SizeNESW": "右上左下", "SizeAll": "移动", "UpArrow": "候选选择",
    "Hand": "链接选择", "Pin": "位置选择", "Person": "人员选择",
    "OpenHand": "张开手掌", "ClosedHand": "抓取", "Copy": "复制", "Alias": "别名",
    "ZoomIn": "放大", "ZoomOut": "缩小", "ContextMenu": "快捷菜单", "VerticalIBeam": "竖排文本",
}


def _sheet(images, cols):
    """将所有首帧合为无损缩略图，切换指针时立即可见。"""
    size = images[0].width
    rows = (len(images) + cols - 1) // cols
    canvas = Image.new("RGBA", (cols * size, rows * size))
    for i, image in enumerate(images):
        canvas.paste(image, (i % cols * size, i // cols * size))
    buf = BytesIO()
    fmt = "webp" if features.check("webp") else "png"
    canvas.save(buf, format=fmt, lossless=True, method=3)
    return f"data:image/{fmt};base64," + b64encode(buf.getvalue()).decode("ascii")


SVG_NS = "http://www.w3.org/2000/svg"
XLINK_NS = "http://www.w3.org/1999/xlink"
ET.register_namespace("", SVG_NS)
ET.register_namespace("xlink", XLINK_NS)
LOCAL_URL = re.compile(r"""url\(\s*(['"]?)#([^'"\s)]+)\1\s*\)""", re.IGNORECASE)


def _scope(root, prefix, shared, label):
    """先解析当前图层的引用，缺少局部定义时才查找公共贴图、渐变和裁剪。"""
    ids = {}
    for node in root.iter():
        key = node.get("id")
        if key is not None:
            if not key or key in ids:
                raise ValueError(f"Empty or duplicate SVG id {key!r} in {label}")
            ids[key] = prefix + key
            node.set("id", ids[key])

    def local(key):
        if key in ids:
            return ids[key]
        if key in shared:
            return shared[key]
        raise ValueError(f"Unknown SVG reference #{key} in {label}")

    def urls(value):
        return LOCAL_URL.sub(lambda m: f"url(#{local(m[2])})", value)

    for node in root.iter():
        for attr, value in node.items():
            if attr.rsplit("}", 1)[-1] == "href" and value.startswith("#"):
                node.set(attr, "#" + local(value[1:]))
            elif not value.startswith("data:") and "url(" in value.lower():
                node.set(attr, urls(value))
        if node.tag == f"{{{SVG_NS}}}style" and node.text:
            node.text = urls(node.text)
    return ids


def _compress(root):
    xml = ET.tostring(root, encoding="utf-8")
    return b64encode(gzip.compress(xml, compresslevel=6, mtime=0)).decode("ascii")


def _textures(variant=MINT):
    """大图全页只存一份，帧内只保留指向贴图的引用。"""
    defs = ET.fromstring(f'<defs xmlns="{SVG_NS}" xmlns:xlink="{XLINK_NS}">{art.textures(variant=variant)}</defs>')
    shared = _scope(defs, "shared-", {}, "shared textures")
    return _compress(defs), shared


def _frame(name, i, count, shared, variant):
    """外层临时节点提供命名空间，使独立帧也能直接使用 xlink:href。"""
    xml = source(name, i/count, preview=True, variant=variant)
    root = ET.fromstring(f'<g xmlns="{SVG_NS}" xmlns:xlink="{XLINK_NS}">{xml}</g>')[0]
    _scope(root, f"f{i}-", shared, f"{name} frame {i}")
    # 每格独立裁切，防止滤镜、发丝或外描边越过相邻帧的边界。
    root.attrib.update(x=str(i%10*128), y=str(i//10*128), width="128", height="128", overflow="hidden")
    return root


def _animation(name, count, shared, variant):
    """每款指针单独压缩，浏览器解码时再与公共图层合成一张完整图集。"""
    atlas = ET.Element(f"{{{SVG_NS}}}g")
    for i in range(count):
        atlas.append(_frame(name, i, count, shared, variant))
    return _compress(atlas)


def build(frames, hotspots, output, variant=MINT):
    from mac import ROLES as mac_roles
    from win import ROLES as win_roles

    names = list(frames)
    count, size = 120, 128
    textures, shared = _textures(variant)
    index, sheets, thumbs = [], [], []
    for name in names:
        images = frames[name]
        if len(images) != count or any(im.size != (size, size) for im in images):
            raise ValueError(f"Inconsistent cursor sequence: {name}")
        systems = [s for s, roles in (("Windows", win_roles), ("macOS", mac_roles)) if name in roles]
        index.append((NAMES[name], *hotspots[name], " · ".join(systems)))
        sheets.append(_animation(name, count, shared, variant))
        thumbs.append(images[0])
    data = dict(index=index, sheets=sheets, textures=textures, thumbs=_sheet(thumbs, 5), size=size, count=count)
    path = Path(output)
    path.parent.mkdir(exist_ok=True, parents=True)
    page = PAGE.replace("{{theme}}", variant.theme).replace("{{title}}", variant.title)
    path.write_text(page.replace("/*DATA*/", json.dumps(data, ensure_ascii=False)), encoding="utf-8")


PAGE = r"""<!doctype html>
<html lang="zh-CN">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{{theme}}动态指针</title>
<style>
*{box-sizing:border-box}
:root{color-scheme:light;--ink:#19243f;--muted:#637084;--edge:#e0e6e8;--mint:#70dfc3;--sea:#176955}
body{margin:0;min-height:100vh;display:grid;place-items:center;background:#f5f6f4;color:var(--ink);
font:14px/1.5 system-ui,"PingFang SC","Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums}
button,input{font:inherit;color:inherit;cursor:pointer;touch-action:manipulation}
button{border:none;background:transparent;display:inline-flex;align-items:center;justify-content:center;padding:0;border-radius:10px}
button:hover{background:#f1f4f4}
:focus-visible{outline:3px solid #268d77;outline-offset:2px}
svg{flex-shrink:0;width:18px;height:18px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linejoin:round;stroke-linecap:round}
main{width:min(1180px,94vw);padding:28px 0}
header,footer,.row,.controls,.tools,.sizes,.modes,.legend,.transport,.catalog,.step{display:flex;align-items:center}
header,footer,.row,.tools,.catalog{justify-content:space-between;gap:12px}
header{margin:0 2px 21px}
h1,h2,h3,p{margin:0}
h1{font-size:clamp(21px,2.1vw,27px);font-weight:740;letter-spacing:.04em}
.logo{width:44px;height:44px}
.stamp{color:#546378;font-size:13px;font-weight:500;gap:10px}
.stamp::before{content:"";width:7px;height:7px;border-radius:100%;background:#27b590;box-shadow:0 0 0 4px #daf2eb}
.workbench{display:grid;grid-template-columns:1.38fr 1fr;background:white;border:1px solid var(--edge);border-radius:24px;
box-shadow:0 14px 42px #24395009,0 2px 5px #24395005;overflow:hidden}
.studio{display:flex;flex-direction:column;min-width:0;border-right:1px solid var(--edge)}
.tools,.catalog{height:70px;padding:0 24px;flex-shrink:0}
.tools{border-bottom:1px solid var(--edge)}
h2{font-size:20px;letter-spacing:.02em}
h3{font-size:16px;font-weight:660}
.num{font-size:13px;color:var(--muted);font-weight:540}
#systems{font-size:12px;letter-spacing:.015em}
.modes,.sizes{padding:3px;gap:2px;background:#eff2f3;border-radius:11px;color:#5d6b7d}
.modes button{width:36px;height:30px;border-radius:8px}
.modes button[aria-pressed=true],.sizes button[aria-pressed=true]{color:var(--ink);background:white;box-shadow:0 1px 4px #253c5e24}
.sky{position:relative;isolation:isolate;overflow:hidden;flex:1;min-height:320px;cursor:none;user-select:none;
background:radial-gradient(ellipse at 48% 46%,#fafffb 1%,transparent 62%),linear-gradient(150deg,#bfece4,#e2f3ed 51%,#fff0d4);touch-action:none}
.sky[data-bg=night]{color:#eff7ff;background:radial-gradient(ellipse at 50% 45%,#33455e,transparent 76%),linear-gradient(130deg,#141a31,#1e2c47 66%,#3e3658)}
.sky[data-bg=grid]{background:repeating-conic-gradient(#e1e6e9 0 25%,white 0 50%) 0 0/32px 32px}
.sky[data-bg=grid] .stars{display:none}
.stars{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);width:100%;height:100%;pointer-events:none;stroke:none;color:#57ac9f}
[data-bg=night] .stars{color:#c4e7ff}
.hint{position:absolute;left:50%;bottom:20px;transform:translateX(-50%);display:flex;align-items:center;gap:7px;font-size:12px;
white-space:nowrap;color:#4c6668;pointer-events:none;letter-spacing:.03em}
[data-bg=night] .hint{color:#c5dae9}
[data-bg=grid] .hint{background:#ffffffc9;padding:4px 12px;border-radius:20px}
.sky.testing .hint{visibility:hidden}
#cursor{display:block;position:absolute;top:0;left:0;pointer-events:none;will-change:transform;width:min(32%,205px);height:auto}
.mark{position:absolute;z-index:1;width:8px;height:8px;margin:-4px;border-radius:50%;background:#fbac28;box-shadow:0 0 0 2px var(--ink),0 0 0 4px #ffffffcc;
animation:mark 1.2s both;pointer-events:none}
.mark::before{content:"";position:absolute;inset:0;border:1.5px solid #ffaf1e;border-radius:50%;animation:wave .56s ease-out both}
@keyframes mark{0%,72%{opacity:1}100%{opacity:0}}
@keyframes wave{from{transform:scale(1);opacity:1}to{transform:scale(6);opacity:0}}
.controls{height:78px;padding:0 21px;gap:14px;border-top:1px solid var(--edge)}
.transport{gap:3px}
.transport button,.step button{width:30px;height:32px}
.transport button#toggle{width:40px;height:40px;background:var(--ink);border-radius:50%;color:var(--mint)}
.transport button#toggle:hover{background:#32435f}
#toggle svg{width:20px;height:20px}
#frame{display:block;min-width:0;flex:1;margin:0;height:26px;accent-color:var(--sea)}
#counter{font:13px ui-monospace,Consolas,monospace;white-space:nowrap;color:#516176}
.sizes button{height:30px;width:34px;font-size:13px;font-weight:530;border-radius:8px}
.legend{gap:10px}
.library{min-width:0}
.catalog{padding:0 20px 0 25px}
.step{gap:5px}
.step button{border:1px solid var(--edge);width:32px}
.tiles{display:grid;grid-template-columns:repeat(5,1fr);padding:0 16px 18px;gap:4px}
.tile{display:flex;gap:5px;flex-direction:column;height:clamp(81px,min(8.3vw,13.5vh),102px);border-radius:14px;border:1px solid transparent;
color:#566377;font-size:12px;letter-spacing:.01em;white-space:nowrap;min-width:0}
.tile[aria-pressed=true]{background:#e1f8f0;border-color:#77cfb7;color:#17614e;font-weight:650}
.tile canvas{width:min(92%,clamp(50px,min(5.3vw,8.7vh),64px));height:auto;display:block}
footer{color:var(--muted);margin:17px 4px 0;font-size:12px}
kbd{font:inherit;min-width:23px;text-align:center;display:inline-block;background:white;box-shadow:0 1px 1px #d8dfe6;padding:1px 6px;border:1px solid var(--edge);border-radius:5px;margin:0 1px}
.keys{display:flex;gap:18px}
@media(max-width:1040px){
.workbench{grid-template-columns:1.21fr 1fr}.controls{gap:8px;padding:0 13px}.tiles{padding:0 10px 13px;gap:2px}.sizes button{width:30px}
.tile{font-size:11px}.transport{gap:0}.controls .transport button{width:26px}.tools,.catalog{height:62px;padding:0 16px}
}
@media(max-width:825px){
main{max-width:670px}.workbench{display:block}.studio{border:0;border-bottom:1px solid var(--edge)}.sky{min-height:clamp(270px,39vh,390px)}
.tile{height:88px;font-size:12px}.tile canvas{width:min(92%,56px)}.keys{display:none}.controls{height:68px;padding:0 17px;gap:12px}
.stamp,footer{font-size:11px}.logo{width:38px;height:38px}
}
@media(max-width:510px){
main{padding:14px 0}header{margin:0 3px 14px}.logo{width:33px;height:33px}.stamp{gap:6px;font-size:10px}.stamp:before{width:5px;height:5px}
h1{font-size:18px}h2{font-size:17px}.row,.legend{gap:6px}.num{font-size:12px}.tools,.catalog{padding:0 13px}
.controls{display:grid;grid-template-columns:auto 1fr auto;grid-template-rows:24px 40px;height:auto;padding:6px 14px 11px;gap:6px}
#frame{grid-column:1/4;grid-row:1;width:100%}.transport{gap:1px}#counter{text-align:center;font-size:12px}
.tiles{padding:0 5px 9px}.tile{font-size:clamp(9px,2.6vw,12px);height:78px}.tile canvas{width:min(92%,49px)}.hint{bottom:12px}
#cursor{width:42%}.sizes button{width:28px}.workbench{border-radius:18px}.modes button{width:31px}.transport button#toggle{width:35px;height:35px}
.tools .legend{align-items:flex-start;flex-direction:column;gap:0}#systems{font-size:10px}
}
</style>
<body>
<svg aria-hidden="true" style="position:absolute;width:0;height:0">
<defs>
<path id="spark" d="M0 -11Q1 -1 10 0Q1 1 0 11Q-1 1 -10 0Q-1 -1 0 -11"/>
<path id="left" d="M15 6L9 12L15 18"/>
<path id="back" d="M5 5v14M18 6l-9 6 9 6z" fill="currentColor"/>
<path id="pause" d="M8 5v14M16 5v14" stroke-width="4.2"/>
<path id="play" d="M6 4v16l13-8z" fill="currentColor"/>
</defs>
</svg>
<main>
 <header>
  <div class="row">
    <svg class="logo" viewBox="0 0 48 48" aria-hidden="true">
      <rect x="1" y="1" width="46" height="46" rx="15" stroke="none" fill="#19243f"/>
      <rect x="14" y="10" width="15" height="29" rx="7.5" transform="rotate(-32 21.5 24.5)" stroke="#80e4c5" stroke-width="5.6"/>
      <use href="#spark" transform="translate(34 13.5) scale(.58)" stroke="#ffda87" fill="#ffda87"/>
    </svg>
    <h1>小零 · 月光信号</h1>
  </div>
  <span class="row stamp">{{title}} · 60 帧/秒</span>
 </header>
 <div class="workbench">
  <section class="studio" aria-label="动画预览">
   <div class="tools">
    <div class="legend"><h2 id="name" aria-live="polite"></h2><span class="num" id="systems"></span></div>
    <div class="modes" role="group" aria-label="预览背景">
     <button data-mode="day" title="浅色背景" aria-label="浅色背景" aria-pressed="true"><svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="4.3"/><path d="M12 2V4M12 20V22M2 12H4M20 12H22M5 5L6.5 6.5M17.5 17.5L19 19M19 5L17.5 6.5M6.5 17.5L5 19"/></svg></button>
     <button data-mode="night" title="深色背景" aria-label="深色背景" aria-pressed="false"><svg viewBox="0 0 24 24"><path d="M20.8 14.1A9 9 0 019.9 3.2a9 9 0 1010.9 10.9Z"/></svg></button>
     <button data-mode="grid" title="透明网格" aria-label="透明网格" aria-pressed="false"><svg viewBox="0 0 24 24"><rect x="4" y="4" width="16" height="16" rx="2"/><path d="M4 4H12V12H4ZM12 12H20V20H12Z" stroke="none" fill="currentColor"/></svg></button>
    </div>
   </div>
   <div class="sky" data-bg="day">
    <svg class="stars" aria-hidden="true" viewBox="0 0 600 435" preserveAspectRatio="xMidYMid slice">
     <g transform="rotate(-21 300 217)" fill="none" stroke="currentColor" stroke-width="1">
      <ellipse cx="300" cy="217" rx="370" ry="140" opacity=".22"/>
      <ellipse cx="300" cy="217" rx="400" ry="159" opacity=".18" stroke-dasharray="2 7"/>
      <circle cx="595" cy="133" r="5" fill="#ffc968" stroke="none"/>
      <circle cx="77" cy="329" r="6" fill="#85d9c6" stroke="none"/>
     </g>
     <g fill="#ffbf56"><use href="#spark" transform="translate(146 124) scale(.95)"/><use href="#spark" transform="translate(475 295) scale(.8)"/></g>
     <g fill="currentColor" opacity=".7"><use href="#spark" transform="translate(157 108) scale(.41)"/><use href="#spark" transform="translate(469 87) scale(.45)"/><use href="#spark" transform="translate(132 322) scale(.69)"/><circle cx="500" cy="189" r="3"/><circle cx="97" cy="238" r="2.3"/><circle cx="381" cy="362" r="2.2"/><circle cx="321" cy="63" r="2"/></g>
    </svg>
    <div class="hint"><svg viewBox="0 0 24 24"><rect x="5.5" y="2" width="13" height="20" rx="6.5"/><path d="M12 6v4"/></svg>移入试用 · 点击查看落点</div>
    <canvas id="cursor"></canvas>
   </div>
   <div class="controls">
    <div class="transport">
     <button id="prev" title="上一帧" aria-label="上一帧"><svg viewBox="0 0 24 24"><use href="#back"/></svg></button>
     <button id="toggle" title="暂停" aria-label="暂停"><svg viewBox="0 0 24 24"><use href="#pause"/></svg></button>
     <button id="next" title="下一帧" aria-label="下一帧"><svg viewBox="0 0 24 24"><use href="#back" transform="rotate(180 12 12)"/></svg></button>
    </div>
    <input id="frame" type="range" min="1" value="1" aria-label="当前帧">
    <output id="counter" for="frame" aria-live="off"></output>
    <div class="sizes" role="group" aria-label="试用尺寸"></div>
   </div>
  </section>
  <section class="library" aria-label="指针库">
   <div class="catalog">
    <div class="legend"><h3>全部指针</h3><span class="num" id="number"></span></div>
    <div class="step">
     <button id="before" aria-label="上一个指针" title="上一个指针"><svg viewBox="0 0 24 24"><use href="#left"/></svg></button>
     <button id="after" aria-label="下一个指针" title="下一个指针"><svg viewBox="0 0 24 24"><use href="#left" transform="rotate(180 12 12)"/></svg></button>
    </div>
   </div>
   <div class="tiles"></div>
  </section>
 </div>
 <footer>
   <span id="footerText">试用尺寸只影响画布内的指针。</span>
   <span class="keys"><span><kbd>←</kbd><kbd>→</kbd> 切换指针</span><span><kbd>空格</kbd> 播放或暂停</span></span>
 </footer>
</main>
<script>
const {index,sheets,textures,thumbs,size,count} = /*DATA*/;
const $ = s => document.querySelector(s), pad = n => String(n).padStart(2,"0");
const sky = $(".sky"), canvas = $("#cursor"), frame = $("#frame"), toggle = $("#toggle");
const edge = 2*size, fps = count/2;
canvas.width = canvas.height = edge;
const ctx = canvas.getContext("2d");
const atlas = document.createElement("canvas");
atlas.width = 10*edge;
atlas.height = 12*edge;
const sheet = atlas.getContext("2d");
const svgRoot = '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" ' +
  'width="'+atlas.width+'" height="'+atlas.height+'" viewBox="0 0 '+(10*size)+' '+(12*size)+'">';
frame.max = count;
let active = 0, cur = 0, width = 64, playing = true, origin = performance.now(), pt = null, raf = null;
let generation = 0, loaded = -1;
const cards = index.map(([name,,,systems], i) => {
  const card = document.createElement("button"), icon = document.createElement("canvas");
  icon.width = icon.height = size;
  card.className = "tile";
  card.title = name + " · " + systems;
  card.append(icon, name);
  card.onclick = () => select(i);
  $(".tiles").append(card);
  return card;
});
const icons = new Image();
icons.onload = () => {
  cards.forEach((card, i) => {
    card.firstChild.getContext("2d").drawImage(icons, i%5*size, Math.floor(i/5)*size, size, size, 0, 0, size, size);
  });
  if(loaded!==active) placeholder();
};
icons.src = thumbs;
function placeholder(){
  ctx.clearRect(0, 0, edge, edge);
  ctx.drawImage(cards[active].firstChild, 0, 0, edge, edge);
}
// 贴图只解压一次。直接拼接二进制片段，避免切换时反复复制大段图像字符串。
function inflate(data){
  const zip = Uint8Array.fromBase64 ? Uint8Array.fromBase64(data) : Uint8Array.from(atob(data), c=>c.charCodeAt(0));
  const stream = new Blob([zip]).stream().pipeThrough(new DecompressionStream("gzip"));
  return new Response(stream).blob();
}
let definitions;
// 只保留一份解码后的图集。快速切换时，过时的解码结果不能覆盖新选项。
async function loadSheet(request, id){
  let url;
  try{
    if(!definitions) definitions = inflate(textures);
    const [defs, data] = await Promise.all([definitions, inflate(sheets[id])]);
    if(request!==generation) return;
    url = URL.createObjectURL(new Blob([svgRoot, defs, data, "</svg>"], {type:"image/svg+xml"}));
    const img = new Image();
    img.src = url;
    await img.decode();
    if(request!==generation) return;
    sheet.clearRect(0,0,atlas.width,atlas.height);
    sheet.drawImage(img,0,0);
    loaded = id;
    draw();
  }catch(err){
    if(request!==generation) return;
    console.error("Failed to load cursor animation", err);
    $(".stamp").textContent = "无法播放，请用新版浏览器打开";
    play(false);
  }finally{
    if(url) URL.revokeObjectURL(url);
  }
}
function draw(){
  if (loaded===active) {
    ctx.clearRect(0, 0, edge, edge);
    ctx.drawImage(atlas, cur%10*edge, Math.floor(cur/10)*edge, edge, edge, 0, 0, edge, edge);
  }
  frame.value = cur + 1;
  $("#counter").textContent = String(cur+1).padStart(3,"0") + " / " + count;
}
function select(n){
  active = (n+index.length) % index.length;
  cards.forEach((card,i) => card.setAttribute("aria-pressed", i===active));
  $("#name").textContent = index[active][0];
  $("#systems").textContent = index[active][3];
  $("#number").textContent = pad(active+1) + " / " + index.length;
  generation++;
  if (loaded!==active) {
    placeholder();
    loadSheet(generation,active);
  } else draw();
  position();
}
function play(on){
  playing = on;
  toggle.title = on ? "暂停" : "播放";
  toggle.setAttribute("aria-label", toggle.title);
  toggle.querySelector("use").setAttribute("href", on ? "#pause" : "#play");
  origin = performance.now() - cur*1000/fps;
  if(raf!==null) cancelAnimationFrame(raf);
  raf = on ? requestAnimationFrame(tick) : null;
}
function seek(n){
  play(false);
  cur = (n+count)%count;
  draw();
}
function tick(now){
  const k = Math.floor(Math.max(0, now-origin)*fps/1000)%count;
  if(k!==cur){cur=k;draw()}
  raf = requestAnimationFrame(tick);
}
$("#before").onclick = () => select(active-1);
$("#after").onclick = () => select(active+1);
toggle.onclick = () => play(!playing);
$("#prev").onclick = () => seek(cur-1);
$("#next").onclick = () => seek(cur+1);
frame.oninput = () => seek(+frame.value-1);
document.addEventListener("keydown", e => {
  if(e.altKey || e.metaKey || e.ctrlKey) return;
  if(e.code==="Space"){e.preventDefault();if(!e.repeat)play(!playing)}
  if(e.target!==frame && (e.key==="ArrowLeft" || e.key==="ArrowRight")){
    e.preventDefault();
    select(active+(e.key==="ArrowLeft"?-1:1));
    if(e.target.matches(".tile")) cards[active].focus();
  }
});
function position(){
  sky.classList.toggle("testing", !!pt);
  if(!pt){
    canvas.style.width = "";
    canvas.style.transform = "translate3d(" + sky.clientWidth/2 + "px," + sky.clientHeight/2 + "px,0) translate(-50%,-50%)";
    return;
  }
  const [,x,y] = index[active];
  canvas.style.width = width+"px";
  canvas.style.transform = "translate3d(" + (pt.x-x*width/size) + "px," + (pt.y-y*width/size) + "px,0)";
}
function move(e){
  const box = sky.getBoundingClientRect();
  pt = {x:e.clientX-box.left, y:e.clientY-box.top};
  position();
}
function reset(){pt=null;position()}
sky.onpointermove = sky.onpointerenter = move;
sky.onpointerleave = sky.onpointercancel = reset;
sky.onpointerup = e => {if(e.pointerType==="touch") reset()};
sky.onpointerdown = e => {
  if(e.button!==0) return;
  move(e);
  const mark = document.createElement("div");
  mark.className = "mark";
  mark.style.left = pt.x+"px";
  mark.style.top = pt.y+"px";
  mark.onanimationend = ev => {if(ev.animationName==="mark") mark.remove()};
  sky.insertBefore(mark, canvas);
};
window.addEventListener("blur", reset);
new ResizeObserver(reset).observe(sky);
function choose(b){
  for(const item of b.parentElement.children) item.setAttribute("aria-pressed",item===b);
}
for(const b of $(".modes").children) b.onclick = () => {sky.dataset.bg=b.dataset.mode;choose(b)};
for(const n of [32,48,64,96]){
  const b = document.createElement("button");
  b.textContent = n;
  b.title = "试用尺寸 " + n + " 像素";
  b.setAttribute("aria-label", b.title);
  b.onclick = () => {
    width=n;
    $("#footerText").textContent = "试用尺寸 " + n + " 像素 · 每轮 120 帧，2 秒循环";
    choose(b);
    position();
  };
  $(".sizes").append(b);
}
$(".sizes").children[2].click();
select(0);
play(true);
</script>
</body>
</html>
"""
