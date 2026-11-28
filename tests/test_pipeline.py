"""تجربة خط الشغل كله على درايف «متخيّل» (من غير التفريغ الحقيقي: بنحط تفريغ جاهز).

تشغيل:  python -m tests.test_pipeline /tmp/mj
"""
import json
import os
import random
import shutil
import subprocess
import sys

root = sys.argv[1] if len(sys.argv) > 1 else '/tmp/mj'
shutil.rmtree(root, ignore_errors=True)
os.environ['MAJALIS_ROOT'] = root

from majalis import books, pipeline, review  # noqa: E402
from tests import test_match  # noqa: E402

pipeline.ROOT = root
pipeline.setup()
dur = 120
subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i', 'color=c=green:s=640x360:d=%d' % dur,
                '-f', 'lavfi', '-i', 'sine=f=300:d=%d' % dur, '-shortest', '-c:v', 'libx264', '-preset', 'ultrafast',
                '-c:a', 'aac', pipeline.p(pipeline.INBOX, 'RYS-012 مونتاج.mp4')], check=True)
pipeline.receive()
lid = 'RYS-012'
ldir = pipeline.p(pipeline.LESSONS, lid)
card = pipeline.read_json(os.path.join(ldir, 'lesson.json'))
assert card['book'] == 'RYS' and card['source'] == 'source.mp4', card

# تفريغ جاهز: حديث 25 + شرح + حديث 26
book = books.riyad()
rng = random.Random(3)
words, t = [], 3.0
for kind, ws in (('read', test_match.hadith_words(book, 25)[:20]), ('talk', rng.choices(test_match.FILLER, k=60)),
                 ('read', test_match.hadith_words(book, 26)[:25]), ('talk', rng.choices(test_match.FILLER, k=40))):
    for w in ws:
        words.append({'w': w, 's': t, 'e': t + 0.3, 'p': 0.9})
        t += 0.4 if kind == 'read' else 0.3
os.makedirs(os.path.join(ldir, 'work'), exist_ok=True)
pipeline.write_json(os.path.join(ldir, 'work', 'asr_A.json'), {'engine': 'test', 'duration': dur, 'seconds': 0, 'words': words})
pipeline._mark(ldir, 'asr_A', engine='test')

pipeline.run()
data = pipeline.read_json(os.path.join(ldir, 'segments.json'))
print('segments:', [(s['start'], s['end'], s['from']) for s in data['segments']])
assert len(data['segments']) == 2, data['segments']
assert os.path.exists(os.path.join(ldir, 'review.html'))
assert len(os.listdir(os.path.join(ldir, 'review_clips'))) >= 4
card = pipeline.read_json(os.path.join(ldir, 'lesson.json'))
assert card['status'] == 'محتاج مراجعة', card

# تشغيل تاني: مايعيدش حاجة، ومايلمسش الفيديو
before = os.path.getmtime(os.path.join(ldir, 'segments.json'))
pipeline.run()
assert os.path.getmtime(os.path.join(ldir, 'segments.json')) == before

# الحفظ من صفحة المراجعة
segs = data['segments']
out = {'lesson': lid, 'settings': data['settings'], 'engine': data['engine'], 'savedAt': 'x',
       'segments': [{'id': s['id'], 'keep': s['id'] == 1, 'start': s['start'] + (0.5 if s['id'] == 1 else 0), 'end': s['end'],
                     'autoStart': s['start'], 'autoEnd': s['end'], 'confidence': s['confidence']} for s in segs],
       'added': [], 'note': ''}
rep = review.save_decisions(ldir, out)
print(json.dumps(rep, ensure_ascii=False))
assert rep['removed'] == 1 and rep['precision'] == 0.5
assert pipeline.read_json(os.path.join(ldir, 'lesson.json'))['status'] == 'اتراجع'
print('✓ خط الشغل تمام')
