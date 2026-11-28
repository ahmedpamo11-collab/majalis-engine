"""تجربة المطابقة على درس «متخيّل»: قراءة حقيقية من الكتاب + شرح عامي + إعادات + استشهادات.

تشغيل:  python -m tests.test_match
"""
import random
import sys

from majalis import arabic, books, match, segments

FILLER = ('يعني يا جماعة الخير احنا لازم ناخد بالنا من الكلام ده كويس قوي لان ده موضوع مهم '
          'وربنا سبحانه وتعالى بيقولنا خلي بالك من نفسك والنبي عليه الصلاة والسلام كان دايما '
          'بيعلم الصحابة ازاي يعيشوا ويتعاملوا مع الناس بالحسنى ومفيش حد فينا كامل ابدا '
          'فاللي عايز يوصل لازم يتعب شوية ويصبر ويستحمل واهو ده اللي بنتكلم فيه النهارده').split()
TYPOS = {'ا': 'ه', 'ه': 'ا', 'ي': 'ى', 'ت': 'ط'}


def noisy(ws, rng, err=0.07):
    out = []
    for w in ws:
        r = rng.random()
        if r < err / 2:
            continue                                      # كلمة اتبلعت
        if r < err and len(w) > 3:
            k = rng.randrange(len(w))
            w = w[:k] + TYPOS.get(w[k], w[k]) + w[k + 1:]  # غلطة تفريغ
        out.append(w)
    return out


def hadith_words(book, h, limit=None):
    ps = [p for p in book.paras if p.get('hadith') == h]
    ws = []
    for p in ps:
        ws += arabic.words(p['text'])
    return ws[:limit] if limit else ws


def run(seed=1):
    rng = random.Random(seed)
    book = books.riyad()
    script = []        # (نوع، كلمات، الحقيقة)
    truth = []
    for h in range(25, 31):
        ws = hadith_words(book, h)
        cut = max(8, len(ws) // 2)
        script.append(('read', noisy(ws[:cut], rng), h))
        script.append(('talk', rng.sample(FILLER, 40) + 'قال رسول الله صلى الله عليه وسلم'.split() + rng.sample(FILLER, 30), None))
        script.append(('repeat', ws[2:9], h))                     # الشيخ بيعيد حتة اتقرت
        script.append(('talk', rng.sample(FILLER, 25), None))
        if len(ws) > cut + 5:
            script.append(('read', noisy(ws[cut:], rng), h))
        script.append(('talk', rng.sample(FILLER, 50), None))
        if h == 27:
            script.append(('cite', hadith_words(book, 1)[8:18], 1))  # استشهاد بحديث بعيد
            script.append(('talk', rng.sample(FILLER, 30), None))
        if h == 28:
            script.append(('quote3', ws[3:6], h))                 # 3 كلمات بس: ماتتحسبش
            script.append(('talk', rng.sample(FILLER, 30), None))
    t = 5.0
    words = []
    for kind, ws, h in script:
        t0 = t
        for w in ws:
            words.append({'w': w, 's': t, 'e': t + 0.35, 'p': 0.9})
            t += 0.42 if kind == 'read' else 0.3
        truth.append((kind, t0, t, h))
        t += 1.5
    res = match.analyse(words, book)
    segs = segments.build(res['reads'], t + 5)

    ok = True
    reads_truth = [x for x in truth if x[0] == 'read']
    for kind, t0, t1, h in reads_truth:
        hit = [s for s in segs if s['start'] <= t0 + 1 and s['end'] >= t1 - 1]
        if not hit:
            print('✗ قراءة فاتت: حديث %s من %.0f لـ %.0f' % (h, t0, t1))
            ok = False
    for kind, t0, t1, h in truth:
        if kind in ('repeat', 'cite', 'quote3', 'talk'):
            inside = [s for s in segs if s['start'] < t0 + 0.5 and s['end'] > t1 - 0.5 and (t1 - t0) > 3]
            if inside and kind != 'talk':
                print('✗ %s فتح الكتاب: %.0f–%.0f' % (kind, t0, t1))
                ok = False
    long_talk = [x for x in truth if x[0] == 'talk' and x[2] - x[1] > 12]
    for kind, t0, t1, h in long_talk:
        mid = (t0 + t1) / 2
        if any(s['start'] <= mid <= s['end'] for s in segs):
            print('✗ الكتاب ظاهر في نص الشرح عند %.0f' % mid)
            ok = False
    cites = [o for o in res['others'] if o.get('hadith0') == 1]
    print('مقاطع الشاشة:', len(segs), '| قراءات:', len(res['reads']), '| إعادات:', len(res['repeats']),
          '| استشهادات:', len(res['others']), '(حديث 1:', len(cites), ')', '| قريبة:', len(res['near']))
    for s in segs:
        print('  %6.1f → %6.1f  %-5s %s → %s' % (s['start'], s['end'], s['confidence'], s['from'], s['to']), s['reasons'])
    if not cites:
        print('✗ الاستشهاد بحديث 1 ما اتسجّلش')
        ok = False
    print('✓ تمام' if ok else '✗ فيه مشاكل')
    return ok


if __name__ == '__main__':
    sys.exit(0 if all(run(s) for s in (1, 2, 3)) else 1)
