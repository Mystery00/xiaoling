"""从原画合成到 Mousecape 文件的行为测试。"""
from io import BytesIO
from pathlib import Path
import plistlib
from tempfile import TemporaryDirectory
import unittest

from PIL import Image, ImageChops, ImageCms

import art
import cursors
import mac
import make
import win
from variants import MINT, SUNSET


class ColorTests(unittest.TestCase):
    def test_neutral_ramp(self):
        ramp = Image.new('RGBA', (256, 1))
        ramp.putdata([(v,v,v,255) for v in range(256)])
        self.assertEqual(mac.srgb_to_p3(ramp).tobytes(), ramp.tobytes())

    def test_primaries_skin_and_transfer_threshold(self):
        # 独立标定的 8 位目标值，同时约束矩阵方向、低亮度分段和取整。
        cases = {
            (255,0,0): (234,51,35),
            (0,255,0): (117,251,76),
            (0,0,255): (0,0,245),
            (255,206,182): (247,208,185),
            (240,195,175): (233,197,178),
            (8,12,24): (9,12,23),
        }
        for rgb, expected in cases.items():
            with self.subTest(rgb=rgb):
                src = Image.new('RGBA',(1,1),(*rgb,255))
                actual = mac.srgb_to_p3(src).getpixel((0,0))[:3]
                self.assertEqual(actual, expected)
                if rgb[0] > rgb[1]:
                    self.assertLess(actual[0]-actual[1], rgb[0]-rgb[1])

    def test_straight_alpha(self):
        src = Image.new('RGBA',(16,16))
        src.putdata([(255,0,0,a) for a in range(256)])
        result = mac.srgb_to_p3(src)
        self.assertEqual(result.getchannel('A').tobytes(), bytes(range(256)))
        self.assertEqual(result.getpixel((0,0)), (0,0,0,0))
        self.assertEqual(result.convert('RGB').tobytes()[3:], bytes((234,51,35))*255)
        self.assertEqual(src.getpixel((0,0)), (255,0,0,0))
        with self.assertRaisesRegex(ValueError, 'RGBA'):
            mac.srgb_to_p3(src.convert('RGB'))


class RenderTests(unittest.TestCase):
    def test_wait_cycle(self):
        frames = [cursors.render('Wait',i/120) for i in range(120)]
        self.assertEqual(len({im.tobytes() for im in frames}),120)
        self.assertEqual(cursors.render('Wait',1).tobytes(),frames[0].tobytes())
        self.assertEqual(cursors.HOT['Wait'], (64,64))
        for i,im in enumerate(frames):
            with self.subTest(frame=i):
                a = im.getchannel('A')
                self.assertGreaterEqual(a.getpixel((64,64)),230)
                for box in [(0,0,128,1),(0,127,128,128),(0,0,1,128),(127,0,128,128)]:
                    self.assertLess(a.crop(box).getextrema()[1],16)
        # 左上加载符与右下托腮动作各自变化，首尾相邻步长不超过周期内最快的一步。
        for box in [(0,0,50,65),(54,54,116,116)]:
            parts = [im.crop(box) for im in frames]
            self.assertGreater(len({p.tobytes() for p in parts}),60)
            def delta(x,y):
                return sum(i*n for i,n in enumerate(ImageChops.difference(x,y).convert('L').histogram()))
            self.assertLessEqual(delta(parts[-1],parts[0]),max(map(delta,parts,parts[1:])))

    def test_expression_masks_reconstruct_art(self):
        # 原图大小逐通道比对，允许 SVG 抗锯齿的一级舍入误差。
        def raster(body):
            return art.draw(art.svg(body,size=1254,res=1254),1254,1)
        for name,zones in [('closed',['eyes']),('wink',['right','smile']),('pout',['brow','smile'])]:
            with self.subTest(expression=name):
                result = raster(art.layer('gaze')+''.join(art.layer(name,1,z) for z in zones))
                target = raster(art.layer(name))
                diff = ImageChops.difference(result,target)
                self.assertLessEqual(max(hi for lo,hi in diff.getextrema()),1)

    def test_pose_at_expression_peaks(self):
        # 选取无发饰闪光的时刻，保持实际变换，用完整原画作为独立对照。
        for mood,t,name in [('proud',0,'gaze'),('happy',.555,'closed'),('link',.55,'wink'),
                            ('no',.54,'pout'),('wait',.55,'wait')]:
            with self.subTest(mood=mood):
                from xml.etree import ElementTree as ET
                body = art.portrait(t,mood)
                transform = ET.fromstring(art.svg(body,preview=True))[1].get('transform')
                # 开心时闭眼并张嘴，摇头峰值时嘟嘴并闭眼。用独立原画拼出对照。
                expected = art.layer(name)
                if mood == 'happy':
                    expected += art.layer('wink',1,'smile')
                if mood == 'no':
                    expected += art.layer('closed',1,'eyes')
                expected = art.group(expected, transform)
                actual = art.draw(art.svg(body,100,res=1254),256,2)
                reference = art.draw(art.svg(expected,100,res=1254),256,2)
                diff = ImageChops.difference(actual,reference).convert('L')
                self.assertLessEqual(diff.getextrema()[1],4)
        # 旧版闭眼时间点也只能使用托腮原画。
        for i in range(120):
            body = art.portrait(i/120,'wait')
            self.assertIn('#xl-wait',body)
            self.assertNotIn('#xl-closed',body)

    def test_windows_click_positions(self):
        cases = {'IBeam':[(14,30),(11,23),(7,15),(21,45)],
                 'NWPen':[(4,40),(3,30),(2,20),(5,60)],
                 'SizeNWSE':[(36,26),(27,19),(18,13),(54,38)],
                 'SizeNESW':[(28,26),(21,19),(14,13),(42,38)]}
        for role,points in cases.items():
            im = cursors.render(role,0)
            raw = win._cur(im,cursors.HOT[role])
            from struct import unpack_from
            for i,(side,xy) in enumerate(zip((64,48,32,96),points)):
                self.assertEqual(unpack_from('<HH',raw,10+16*i),xy)
                self.assertGreaterEqual(im.resize((side,side),Image.Resampling.LANCZOS).getpixel(xy)[3],230)

    def test_windows_alpha_hygiene_and_mask_threshold(self):
        # 透明像素归零 RGB、AND 蒙版采用半透明阈值，既防掩码回退深边，又不损真 Alpha 渲染。
        from struct import unpack_from
        for role in ('Arrow', 'Wait', 'Hand', 'IBeam'):
            im = cursors.render(role, 0)
            raw = win._cur(im, cursors.HOT[role])
            for i, side in enumerate(win.SIZES):
                w, h, _, _, _, _, n, off = unpack_from('<4B2H2I', raw, 6 + 16*i)
                self.assertEqual((w, h), (side, side))
                stride = 4 * ((side + 31) // 32)
                px = raw[off + 40 : off + 40 + side*side*4]
                msk = raw[off + 40 + side*side*4 : off + 40 + side*side*4 + side*stride]
                dib_im = Image.frombytes('RGBA', (side, side), px, 'raw', 'BGRA', 0, -1)
                self.assertTrue(all(a or not (r or g or b) for r, g, b, a in dib_im.get_flattened_data()))
                # 保留完整平滑半透明梯度（1..127 非空），同时 AND 蒙版在 < 128 处标透明。
                alphas = [a for _, _, _, a in dib_im.get_flattened_data()]
                self.assertTrue(any(1 <= a < win.MASK_ALPHA for a in alphas), (role, side))
                expected = dib_im.getchannel('A').point(lambda a: 255 if a < win.MASK_ALPHA else 0, '1')
                self.assertEqual(msk, expected.tobytes('raw', '1', stride, -1))

    def test_windows_ani_30_step_build_and_verify(self):
        from struct import unpack_from
        with TemporaryDirectory() as td:
            out = Path(td)
            frames = {r: [cursors.render(r, i / 120) for i in range(0, 120, 4)] for r in win.ROLES}
            # 传入 30 帧或 120 帧均应产出精确 30 帧、jifRate=4（15 fps、2 秒循环）、32bpp anih。
            frames_120 = {r: [f for f in seq for _ in range(4)] for r, seq in frames.items()}
            win.build(frames_120, cursors.HOT, out)
            arrow_raw = (out / 'Cursors' / 'Arrow.ani').read_bytes()
            anih = unpack_from('<9I', arrow_raw, 20)
            self.assertEqual(anih, (36, 30, 30, 0, 0, 32, 1, 4, 1))
            # 破坏一像素透明 RGB 后 _inspect 必须拒绝。
            bad = bytearray(arrow_raw)
            icon_off = arrow_raw.index(b'icon') + 8
            px_off = icon_off + unpack_from('<I', arrow_raw, icon_off + 18)[0] + 40
            # 找到一个 alpha == 0 的像素写入非零蓝通道
            for k in range(0, 64*64*4, 4):
                if bad[px_off + k + 3] == 0:
                    bad[px_off + k] = 99
                    break
            with self.assertRaisesRegex(ValueError, 'dirty transparent RGB'):
                win._inspect(bytes(bad), Path('bad.ani'), cursors.HOT['Arrow'], 30)

    def test_legacy_render_and_cache(self):
        self.assertNotEqual(make.cache_key('Wait'),make.cache_key('Wait',SUNSET))
        modern = cursors.render('Wait',0)
        old = cursors.render('Wait',0,variant=SUNSET)
        self.assertEqual(old.tobytes(),cursors.render('Wait',1,variant=SUNSET).tobytes())
        self.assertEqual(modern.tobytes(),cursors.render('Wait',0).tobytes())
        self.assertGreater(old.getpixel((64,14))[3],200)
        self.assertEqual(modern.getpixel((64,14))[3],0)
        self.assertNotEqual(old.tobytes(),cursors.render('Wait',.4,variant=SUNSET).tobytes())


class CapeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.folder = Path(folder.name)
        mac.build({role:make.sequence(role) for role in mac.ROLES},cursors.HOT,cls.folder)

    def read(self, suffix):
        path = self.folder / ('Xiaoling-Moonbeam-v4'+suffix+'.cape')
        return plistlib.loads(path.read_bytes())

    def test_profiles_and_identities(self):
        expected = {'-60fps':'.smooth', '':'', '-Compat':'.compat',
                    '-60fps-P3Fix':'.smooth.p3fix', '-Compat-P3Fix':'.compat.p3fix'}
        self.assertEqual(len(list(self.folder.glob('*.cape'))),5)
        ids = set()
        for suffix,tail in expected.items():
            cape = self.read(suffix)
            self.assertEqual(cape['Identifier'],'local.xiaoling.moonbeam.v4'+tail)
            self.assertTrue(cape['CapeName'].startswith('小零 · 月光信号 · 薄荷回眸（'))
            self.assertEqual('P3 防偏红' in cape['CapeName'], 'P3Fix' in suffix)
            ids.add(cape['Identifier'])
            self.assertEqual(len(cape['Cursors']),44)
            for entry in cape['Cursors'].values():
                self.assertEqual(len(entry['Representations']),2)
                for blob in entry['Representations']:
                    with Image.open(BytesIO(blob)) as png:
                        self.assertEqual(png.format,'PNG')
                        icc = ImageCms.getOpenProfile(BytesIO(png.info['icc_profile']))
                        self.assertIn('srgb',ImageCms.getProfileDescription(icc).lower())
        self.assertEqual(len(ids),5)

    def test_precompensated_sheets(self):
        for suffix,count in [('-60fps',120),('-Compat',24)]:
            std = self.read(suffix)['Cursors']
            fix = self.read(suffix+'-P3Fix')['Cursors']
            self.assertEqual(std.keys(),fix.keys())
            for keys in mac.ROLES.values():
                key = mac._identifier(keys[0])
                a,b = std[key],fix[key]
                for alias in keys[1:]:
                    self.assertEqual(std[mac._identifier(alias)],a)
                    self.assertEqual(fix[mac._identifier(alias)],b)
                self.assertEqual(a['FrameCount'],count)
                for attr in ('FrameCount','FrameDuration','BaseFrameDuration','HotSpotX','HotSpotY','PointsWide','PointsHigh'):
                    self.assertEqual(a[attr],b[attr])
                for p,q in zip(a['Representations'],b['Representations'],strict=True):
                    with Image.open(BytesIO(p)) as before, Image.open(BytesIO(q)) as after:
                        self.assertEqual(before.getchannel('A').tobytes(),after.getchannel('A').tobytes())
                        self.assertEqual(mac.srgb_to_p3(before).tobytes(),after.tobytes())
                        # 直接在第一帧的实色暖色区域检查红绿差，避免仅验证自洽。
                        rect = (0,0,before.width,before.width)
                        pairs = zip(before.crop(rect).get_flattened_data(),after.crop(rect).get_flattened_data())
                        warm = [(x[0]-x[1],y[0]-y[1]) for x,y in pairs if x[3]>230 and x[0]-x[1]>25]
                        self.assertTrue(warm,key)
                        self.assertTrue(all(v<u for u,v in warm),key)

    def test_missing_icc_rejected(self):
        edition = next(mac.editions())
        cape = self.read('-60fps')
        entry = cape['Cursors']['com.apple.coregraphics.Arrow']
        buf = BytesIO()
        with Image.open(BytesIO(entry['Representations'][0])) as im:
            im.save(buf,format='PNG',icc_profile=None)
        entry['Representations'][0] = buf.getvalue()
        for alias in ('ArrowS','ArrowCtx'):
            cape['Cursors']['com.apple.coregraphics.'+alias] = entry
        path = self.folder/'missing-profile.plist'
        path.write_bytes(plistlib.dumps(cape,fmt=plistlib.FMT_BINARY))
        with self.assertRaisesRegex(ValueError,'Missing sRGB ICC'):
            mac._verify_file(path,cursors.HOT,edition)


if __name__ == '__main__':
    unittest.main()
