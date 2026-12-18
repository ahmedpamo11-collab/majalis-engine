"""تجربة من غير فيديو: بنركّب على «مكان فيديو الشيخ» وبنكتب كلامه من ملف الترجمة فوق عشان نتابع التوقيت.

python tools/demo_preview.py <ملف.srt> <من ثانية> <لحد ثانية> <مجلد الناتج>
"""
import json
import os
import subprocess
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from majalis import books, match, segments, srt  # noqa: E402
from majalis.render import compose, design, plan as P, premiere, shots  # noqa: E402

PLACE = '''<div class="abs" style="left:0;top:0;width:1920px;height:1080px;background:
 radial-gradient(60% 70% at 50% 45%, #5a4a3c 0%, #2e2620 60%, #171310 100%)"></div>
<div class="abs" style="left:0;top:0;width:1920px;height:1080px;display:flex;align-items:center;justify-content:center;
 flex-direction:column;gap:18px">
 <div style="width:260px;height:330px;border-radius:130px 130px 40px 40px;background:rgba(255,255,255,.07);
  border:2px dashed rgba(255,255,255,.25)"></div>
 <div style="font:700 54px NK,sans-serif;color:rgba(255,255,255,.75)">هنا فيديو الشيخ</div>
 <div style="font:500 30px PX,sans-serif;color:rgba(255,255,255,.5)">(في التجربة دي مفيش فيديو — الكلام مكتوب فوق)</div>
</div>'''

SUB = '''<div class="abs" style="left:0;top:0;width:1920px;height:150px;background:linear-gradient(180deg,rgba(0,0,0,.78),rgba(0,0,0,.55))"></div>
<div class="abs" style="left:60px;right:60px;top:14px;font:500 24px PX,sans-serif;color:#E4C98E">كلام الشيخ من ملف الترجمة — للتجربة بس، مش هيظهر في الفيديو</div>
<div class="abs" style="left:60px;right:60px;top:52px;font:600 44px PX,sans-serif;color:#fff;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">%s</div>'''


def main(srt_path, t0, t1, out_dir, W=1280, H=720, fps=25):
    import html
    os.makedirs(out_dir, exist_ok=True)
    assets = os.path.join(out_dir, 'graphics')
    book = books.riyad()
    cues = srt.read(srt_path)
    W_ = srt.words(cues)
    dur = W_[-1]['e']
    res = match.analyse(W_, book)
    segs = segments.build(res['reads'], dur)
    busy = [(r['t0'], r['t1']) for r in res['reads'] + res['repeats'] + res['others']]
    res['quran'] = match.quran_citations(W_, books.quran(), busy)
    pl = P.build(book, res, segs, dur, os.path.basename(srt_path))
    first = book.paras[pl['book_scenes'][0]['views'][0]['para']] if pl['book_scenes'] else {}
    meta = {'book': 'رياض الصالحين', 'series': 'شرح رياض الصالحين', 'topic': first.get('kitabTitle', '')}
    sh = shots.Shooter()
    compose.make_assets(book, pl, assets, sh, meta)
    # الملفات اللي بتطلع لأي درس
    json.dump(pl, open(os.path.join(out_dir, 'plan.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    open(os.path.join(out_dir, 'chapters.txt'), 'w', encoding='utf-8').write(P.chapters_text(pl) + '\n')
    premiere.write_xml(pl, assets, os.path.join(out_dir, 'premiere.xml'), 'source.mp4', dur)
    # التجربة
    ph = os.path.join(out_dir, '_place.png')
    sh.shot(design.page_doc(PLACE), ph)
    place = cv2.resize(cv2.imread(ph), (W, H), interpolation=cv2.INTER_AREA)
    win = [c for c in cues if c['e'] > t0 and c['s'] < t1]
    subs = []
    for k, c in enumerate(win):
        f = os.path.join(out_dir, '_sub_%03d.png' % k)
        sh.shot(design.page_doc(SUB % html.escape(c['text'])), f)
        subs.append((c['s'], c['e'], compose.Layer(f, W, H)))
    sh.close()
    comp = compose.Compositor(pl, assets, W, H)
    out = os.path.join(out_dir, 'preview.mp4')
    wr = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', '%dx%d' % (W, H),
                           '-r', str(fps), '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '21',
                           '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out], stdin=subprocess.PIPE)
    n = int((t1 - t0) * fps)
    for i in range(n):
        t = t0 + i / fps
        fr = comp.frame(t, place)
        for s, e, L in subs:
            if s <= t < e:
                L.over(fr)
        mm = '%d:%02d' % divmod(int(t), 60)
        cv2.putText(fr, mm, (W - 120, H - 24), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (220, 220, 220), 2, cv2.LINE_AA)
        wr.stdin.write(fr.tobytes())
    wr.stdin.close()
    wr.wait()
    return out, pl


if __name__ == '__main__':
    o, pl = main(sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), sys.argv[4])
    print(o, len(pl['book_scenes']), len(pl['cards']))
