"""تجربة أصعب من الواقع (حتت مقطوعة عشوائي، ساعات العبارة المحفوظة لوحدها): الشيخ بيقرا حتت صغيرة (6–10 كلمات) وبيشرح بينها، والتفريغ فيه أخطاء أكتر (15%).

تشغيل:  python -m tests.test_hard
"""
import random
import sys

from majalis import books, match, segments
from tests.test_match import FILLER, hadith_words, noisy


def run(seed):
    rng = random.Random(seed)
    book = books.riyad()
    words, t, truth = [], 3.0, []
    for h in range(40, 46):
        ws = hadith_words(book, h)
        i = 0
        while i < len(ws):
            n = rng.randint(6, 10)
            chunk = ws[i:i + n]
            i += n
            if len(chunk) < 5:
                break
            t0 = t
            for w in noisy(chunk, rng, 0.15):
                words.append({'w': w, 's': t, 'e': t + 0.35, 'p': 0.8})
                t += 0.45
            truth.append((t0, t, h, len(chunk)))
            t += 1.0
            for w in rng.choices(FILLER, k=rng.randint(30, 120)):
                words.append({'w': w, 's': t, 'e': t + 0.25, 'p': 0.7})
                t += 0.3
            t += 1.0
    res = match.analyse(words, book)
    segs = segments.build(res['reads'], t + 5)
    hit = sum(1 for (t0, t1, h, n) in truth if any(s['start'] <= t0 + 1.5 and s['end'] >= t1 - 1.5 for s in segs))
    near = sum(1 for (t0, t1, h, n) in truth
               if not any(s['start'] <= t0 + 1.5 and s['end'] >= t1 - 1.5 for s in segs)
               and any(x['t0'] <= t1 and x['t1'] >= t0 for x in res['near']))
    covered = sum(min(s['end'], t1) - max(s['start'], t0) for s in segs for (t0, t1, h, n) in truth if min(s['end'], t1) > max(s['start'], t0))
    shown = sum(s['end'] - s['start'] for s in segs)
    print('seed %d: قراءات %d، اتلقط منها %d (%.0f%%) + %d في «قريبة» للمراجعة، ووقت الكتاب على شرح: %.0f%% من وقت ظهوره، وأحمر %d من %d'
          % (seed, len(truth), hit, 100.0 * hit / len(truth), near, 100.0 * (shown - covered) / max(shown, 1),
             sum(1 for s in segs if s['confidence'] == 'red'), len(segs)))
    return hit / len(truth)


if __name__ == '__main__':
    r = [run(s) for s in range(1, 6)]
    print('المتوسط: %.0f%%' % (100 * sum(r) / len(r)))
    sys.exit(0 if min(r) >= 0.78 else 1)
