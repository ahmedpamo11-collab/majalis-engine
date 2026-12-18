"""ملف الترجمة (SRT) من Subtitle Edit ← كلمات بأوقات تقريبية.

الـ SRT بيدّي وقت لكل جملة. بنوزّع وقت الجملة على كلماتها حسب طول كل كلمة.
ده كفاية للتبديل (الهوامش نص ثانية وثانية ونص)، ولو احتجنا أدق نعمل محاذاة على الصوت بعدين.
"""
import re

_TIME = re.compile(r'(\d+):(\d+):(\d+)[,.](\d+)')


def _t(s):
    h, m, sec, ms = _TIME.search(s).groups()
    return int(h) * 3600 + int(m) * 60 + int(sec) + int(ms.ljust(3, '0')[:3]) / 1000.0


def read(path):
    txt = open(path, encoding='utf-8-sig', errors='replace').read().replace('\r\n', '\n')
    cues = []
    for block in re.split(r'\n\s*\n', txt.strip()):
        lines = [l for l in block.strip().split('\n') if l.strip()]
        k = next((i for i, l in enumerate(lines) if '-->' in l), None)
        if k is None:
            continue
        a, b = (_t(x) for x in lines[k].split('-->'))
        text = re.sub(r'<[^>]+>|\{[^}]+\}', '', ' '.join(lines[k + 1:])).strip()
        if text and b > a:
            cues.append({'s': a, 'e': b, 'text': text})
    return cues


def words(cues):
    out = []
    for c in cues:
        ws = c['text'].split()
        total = sum(len(w) for w in ws) or 1
        acc = 0
        for w in ws:
            s = c['s'] + (c['e'] - c['s']) * acc / total
            acc += len(w)
            e = c['s'] + (c['e'] - c['s']) * acc / total
            out.append({'w': w, 's': round(s, 2), 'e': round(e, 2), 'p': 0.8})
    return out
