"""تركيب الفيديو النهائي: فيديو الشيخ + مشاهد الكتاب + الكروت، فريم فريم.

- مشهد الكتاب: الشيخ بيصغر ويدخل جوه المحراب، والصفحة بتظهر معاه في نفس الوقت (٠٫٦ ثانية).
- تغيير الصفحة جوه نفس المشهد: تلاشي ناعم.
- الكروت: تلاشي دخول وخروج.
بقية الفريمات بتعدّي زي ما هي.
"""
import os
import subprocess

import cv2
import numpy as np

from . import design, plan as P

FADE_PAGE = 0.35
FADE_CARD = 0.30


def ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


class Layer:
    """صورة PNG شفافة متجهزة للدمج السريع."""

    def __init__(self, path, W, H):
        im = cv2.imread(path, cv2.IMREAD_UNCHANGED)
        if im.shape[1] != W:
            im = cv2.resize(im, (W, H), interpolation=cv2.INTER_AREA)
        self.rgb = im[:, :, :3].astype(np.float32)
        self.a = (im[:, :, 3:4].astype(np.float32) / 255.0)
        ys, xs = np.where(im[:, :, 3] > 0)
        self.box = (ys.min(), ys.max() + 1, xs.min(), xs.max() + 1) if len(ys) else (0, 0, 0, 0)

    def over(self, frame, k=1.0):
        y0, y1, x0, x1 = self.box
        if y1 <= y0 or k <= 0:
            return frame
        a = self.a[y0:y1, x0:x1] * k
        roi = frame[y0:y1, x0:x1].astype(np.float32)
        frame[y0:y1, x0:x1] = (roi * (1 - a) + self.rgb[y0:y1, x0:x1] * a).astype(np.uint8)
        return frame


def make_assets(book, the_plan, out_dir, shooter, meta):
    """يرسم كل صور الخطة مرة واحدة (لو موجودة مايرسمهاش تاني)."""
    os.makedirs(out_dir, exist_ok=True)
    made = 0

    def draw(name, doc):
        nonlocal made
        path = os.path.join(out_dir, name)
        if not os.path.exists(path):
            shooter.shot(doc, path)
            made += 1
        return name

    for si, sc in enumerate(the_plan['book_scenes']):
        for vi, v in enumerate(sc['views']):
            p = book.paras[v['para']]
            v['png'] = draw('book_%03d_%02d.png' % (si, vi), design.book_scene(p, v['hs'], v['he']))
    for ci, c in enumerate(the_plan['cards']):
        if c['kind'] == 'name':
            c['png'] = draw('name.png', design.lower_third(meta.get('sheikh', 'الشيخ محمود النجار'), 'فضيلة',
                                                           meta.get('series', 'شرح رياض الصالحين'), meta.get('topic', '')))
        else:
            c['png'] = draw('cite_%03d.png' % ci, design.citation_card(c['text'], source_label(meta.get('book', 'رياض الصالحين'), c['source']), c['type']))
    return made


def source_label(book_title, src):
    """«حديث 1457» ← «رياض الصالحين · حديث ١٤٥٧»، و«لقمان 13» ← «سورة لقمان · آية ١٣»."""
    parts = src.split()
    if parts and parts[0] == 'حديث':
        return '%s · حديث %s' % (book_title, design.ar(parts[-1]))
    if len(parts) >= 2 and parts[-1].isdigit():
        return 'سورة %s · آية %s' % (' '.join(parts[:-1]), design.ar(parts[-1]))
    return src


class Compositor:
    def __init__(self, the_plan, assets_dir, W=1920, H=1080):
        self.plan, self.dir, self.W, self.H = the_plan, assets_dir, W, H
        self.cache = {}
        s = W / design.W
        wx, wy, ww, wh = design.WIN
        # الفيديو جوه الشباك: بيملا طول الشباك، ونصّه في نص الشباك
        self.th = wh * s
        self.tw = self.th * 16 / 9
        self.tcx = (wx + ww / 2) * s
        self.tcy = (wy + wh / 2) * s
        self.base = np.zeros((H, W, 3), np.uint8)
        self.base[:] = (0x1A, 0x2E, 0x0F)  # أخضر غامق (BGR)

    def layer(self, name):
        if name not in self.cache:
            if len(self.cache) > 12:
                self.cache.pop(next(iter(self.cache)))
            self.cache[name] = Layer(os.path.join(self.dir, name), self.W, self.H)
        return self.cache[name]

    def scene_at(self, t):
        for sc in self.plan['book_scenes']:
            if sc['start'] <= t < sc['end']:
                return sc
        return None

    def frame(self, t, src):
        sc = self.scene_at(t)
        if sc is None:
            out = src.copy()
        else:
            p = ease((t - sc['start']) / P.TRANS) * ease((sc['end'] - t) / P.TRANS)
            out = self.base.copy()
            w = self.W + (self.tw - self.W) * p
            h = self.H + (self.th - self.H) * p
            cx = self.W / 2 + (self.tcx - self.W / 2) * p
            cy = self.H / 2 + (self.tcy - self.H / 2) * p
            iw, ih = max(2, int(round(w))), max(2, int(round(h)))
            small = cv2.resize(src, (iw, ih), interpolation=cv2.INTER_AREA if p > 0.02 else cv2.INTER_LINEAR)
            x0, y0 = int(round(cx - iw / 2)), int(round(cy - ih / 2))
            sx0, sy0 = max(0, -x0), max(0, -y0)
            dx0, dy0 = max(0, x0), max(0, y0)
            dx1, dy1 = min(self.W, x0 + iw), min(self.H, y0 + ih)
            out[dy0:dy1, dx0:dx1] = small[sy0:sy0 + (dy1 - dy0), sx0:sx0 + (dx1 - dx0)]
            # الصفحة: لو الشيخ انتقل لجزء جديد، تلاشي بين الصورتين
            vs = sc['views']
            k = max(i for i, v in enumerate(vs) if v['at'] <= t) if any(v['at'] <= t for v in vs) else 0
            cur = vs[k]
            f = ease((t - cur['at']) / FADE_PAGE) if k > 0 else 1.0
            if k > 0 and f < 1:
                self.layer(vs[k - 1]['png']).over(out, p * (1 - f))
                self.layer(cur['png']).over(out, p * f)
            else:
                self.layer(cur['png']).over(out, p)
        for c in self.plan['cards']:
            if c['start'] <= t < c['end'] and 'png' in c:
                k = ease((t - c['start']) / FADE_CARD) * ease((c['end'] - t) / FADE_CARD)
                self.layer(c['png']).over(out, k)
        return out


def render_video(src_path, the_plan, assets_dir, out_path, t0=0.0, t1=None, W=1920, H=1080, fps=None, crf=20,
                 progress=None):
    """بيقرا فيديو الشيخ، ويركّب عليه، ويطلع ملف جديد (فيديو المونتير نفسه مايتلمسش)."""
    if fps is None:
        r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=r_frame_rate',
                            '-of', 'csv=p=0', src_path], capture_output=True, text=True).stdout.strip()
        a, b = (r or '25/1').split('/')
        fps = float(a) / float(b or 1)
    dur = (t1 - t0) if t1 else None
    rd = ['ffmpeg', '-v', 'error', '-ss', str(t0), '-i', src_path] + (['-t', str(dur)] if dur else []) + [
        '-vf', 'scale=%d:%d' % (W, H), '-r', str(fps), '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-']
    tmp = out_path + '.part.mp4'
    wr = ['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', '%dx%d' % (W, H), '-r', str(fps),
          '-i', '-', '-ss', str(t0), '-i', src_path] + (['-t', str(dur)] if dur else []) + [
          '-map', '0:v', '-map', '1:a?', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', str(crf),
          '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '160k', '-shortest', '-movflags', '+faststart', tmp]
    comp = Compositor(the_plan, assets_dir, W, H)
    pr = subprocess.Popen(rd, stdout=subprocess.PIPE)
    pw = subprocess.Popen(wr, stdin=subprocess.PIPE)
    n, size = 0, W * H * 3
    while True:
        buf = pr.stdout.read(size)
        if len(buf) < size:
            break
        fr = np.frombuffer(buf, np.uint8).reshape(H, W, 3)
        pw.stdin.write(comp.frame(t0 + n / fps, fr).tobytes())
        n += 1
        if progress and n % int(fps * 30) == 0:
            progress(n / fps)
    pw.stdin.close()
    pw.wait()
    pr.wait()
    if pw.returncode != 0:
        raise RuntimeError('ffmpeg وقف وهو بيكتب الفيديو')
    os.replace(tmp, out_path)
    return out_path
