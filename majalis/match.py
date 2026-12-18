"""قلب السستم: إمتى الشيخ بيقرا من الكتاب، وبيقرا أنهي حتة.

الفكرة:
1. كلام الشيخ (التفريغ) وكلام الكتاب بيتوحّدوا (arabic.py).
2. أي 3 كلمات ورا بعض في كلام الشيخ موجودين في الكتاب = «بذرة».
3. البذور اللي جنب بعض بتتجمّع، وكل تجمّع بيتقارن بالكتاب كلمة بكلمة (بيسامح في كلمة غلط هنا وهناك).
4. القراءة الحقيقية ماشية في الكتاب لقدّام. فبنختار «خط القراءة»: أحسن سلسلة مقاطع
   الوقت فيها بيزيد ومكانها في الكتاب بيزيد. ده اللي بيظهر فيه الكتاب.
5. أي حاجة اتقالت تاني من حتة اتقرت قبل كده = «إعادة» ← الشاشة تفضل على الشيخ (قرار أحمد).
   وأي حاجة من مكان بعيد في الكتاب = «استشهاد» ← بيتسجّل بس.
"""
from . import arabic

# ── الإعدادات (بتتظبط على الدروس الحقيقية؛ أي تغيير لازم يتجرّب على الدروس المرجعية) ──
MIN_WORDS = 5          # قاعدة أحمد: 5 كلمات أو أكتر من النص
MIN_WEIGHT = 12.0      # مجموع «ندرة» الكلمات (عشان «قال رسول الله ﷺ» لوحدها ماتفتحش الكتاب)
MIN_RARE = 2           # أقل عدد كلمات مميزة في المقطع
RARE_IDF = 2.5         # الكلمة «مميزة» لو ندرتها فوق كده
MIN_DENSITY = 0.6      # نسبة كلام الشيخ اللي طابق الكتاب جوه المقطع
TRI_MAX_HITS = 60      # التلات كلمات اللي متكررين في الكتاب أكتر من كده مش بيتعملهم بذرة
JOIN_GAP = 14          # البذور اللي بينها أقل من كده كلمة بتتجمّع
BIG_JUMP = 400         # قفزة في الكتاب أكبر من كده كلمة = غريبة (أحمر)
MAX_BACK = 3000        # خط القراءة مش بيرجع لورا أكتر من كده (غير كده = حتة جديدة من بعيد)

GREEN_WORDS = 8
CARD_WORDS = 7
CARD_WEIGHT = 20.0
GREEN_WEIGHT = 18.0

# أي تغيير في الأرقام اللي فوق بيغيّر الرقم ده، فالدروس بتتطابق تاني لوحدها
SETTINGS_VERSION = 'm5-' + '-'.join(str(x) for x in (
    MIN_WORDS, MIN_WEIGHT, MIN_RARE, RARE_IDF, MIN_DENSITY, TRI_MAX_HITS, JOIN_GAP, BIG_JUMP, MAX_BACK,
    GREEN_WORDS, GREEN_WEIGHT))


def asr_tokens(words):
    """كلمات التفريغ ← كلمات موحّدة، وكل واحدة معاها وقتها."""
    out = []
    for k, w in enumerate(words):
        for t in arabic.words(w['w']):
            out.append({'n': t, 's': w['s'], 'e': w['e'], 'p': w.get('p', 1.0), 'k': k})
    return out


def _seeds(A, book):
    seeds = []
    st = [arabic.stem(a['n']) for a in A]
    for i in range(len(A) - 2):
        hits = book.tri.get((A[i]['n'], A[i + 1]['n'], A[i + 2]['n']))
        if not hits:
            hits = book.stem_tri.get((st[i], st[i + 1], st[i + 2]))
        if not hits or len(hits) > TRI_MAX_HITS:
            continue
        for j in hits:
            seeds.append((i, j))
    return seeds


def _clusters(seeds):
    seeds.sort()
    groups = []          # كل جروب: [i0, i1, d, [seeds]]
    active = []
    for i, j in seeds:
        d = j - i
        best = None
        for g in active:
            if i - g[1] <= JOIN_GAP and abs(d - g[2]) <= 8:
                best = g
                break
        if best:
            best[1] = i
            best[2] = d
            best[3].append((i, j))
        else:
            g = [i, i, d, [(i, j)]]
            groups.append(g)
            active.append(g)
        active = [g for g in active if i - g[1] <= JOIN_GAP]
    return groups


def _align(A, B, a0, a1, b0, b1, book):
    """مقارنة كلمة بكلمة (Smith-Waterman) بين حتة من كلام الشيخ وحتة من الكتاب."""
    n, m = a1 - a0, b1 - b0
    H = [[0.0] * (m + 1) for _ in range(n + 1)]
    T = [[0] * (m + 1) for _ in range(n + 1)]   # 1 قطري، 2 فوق، 3 شمال
    best, bi, bj = 0.0, 0, 0
    for x in range(1, n + 1):
        ax = A[a0 + x - 1]['n']
        Hx, Hp, Tx = H[x], H[x - 1], T[x]
        for y in range(1, m + 1):
            s = arabic.similar(ax, B[b0 + y - 1])
            diag = Hp[y - 1] + (2.0 * s if s else -1.5)
            up = Hp[y] - 1.5
            left = Hx[y - 1] - 1.5
            v = diag
            t = 1
            if up > v:
                v, t = up, 2
            if left > v:
                v, t = left, 3
            if v <= 0:
                v, t = 0.0, 0
            Hx[y] = v
            Tx[y] = t
            if v > best:
                best, bi, bj = v, x, y
    pairs = []
    x, y = bi, bj
    while x > 0 and y > 0 and H[x][y] > 0:
        t = T[x][y]
        if t == 1:
            s = arabic.similar(A[a0 + x - 1]['n'], B[b0 + y - 1])
            if s:
                pairs.append((a0 + x - 1, b0 + y - 1, s))
            x, y = x - 1, y - 1
        elif t == 2:
            x -= 1
        elif t == 3:
            y -= 1
        else:
            break
    pairs.reverse()
    return pairs


def _candidate(A, book, pairs):
    if len(pairs) < 3:
        return None
    ai0, ai1 = pairs[0][0], pairs[-1][0]
    bj0, bj1 = pairs[0][1], pairs[-1][1]
    w = sum(book.weight(book.tok[j]) * s for _, j, s in pairs)
    rare = sum(1 for _, j, s in pairs if book.weight(book.tok[j]) >= RARE_IDF)
    span = ai1 - ai0 + 1
    prob = sum(A[i]['p'] for i, _, _ in pairs) / len(pairs)
    return {
        'a0': ai0, 'a1': ai1, 'b0': bj0, 'b1': bj1, 'n': len(pairs),
        'weight': round(w, 2), 'rare': rare, 'density': round(len(pairs) / span, 3),
        'prob': round(prob, 3), 'pairs': pairs,
        't0': A[ai0]['s'], 't1': A[ai1]['e'],
    }


def _accept(c):
    if c.get('ctx'):
        # عبارة محفوظة («وعن أنس رضي الله عنه قال») بس جاية في مكانها بالظبط بعد آخر حتة اتقرت
        return c['n'] >= MIN_WORDS and c['density'] >= 0.7
    return (c['n'] >= MIN_WORDS and c['weight'] >= MIN_WEIGHT and c['rare'] >= MIN_RARE
            and c['density'] >= MIN_DENSITY)


def candidates(A, book):
    out = []
    for g in _clusters(_seeds(A, book)):
        i0, i1 = g[0], g[1] + 2
        js = [j for _, j in g[3]]
        a0 = max(0, i0 - 8)
        a1 = min(len(A), i1 + 12)
        b0 = max(0, min(js) - 10)
        b1 = min(len(book.tok), max(js) + 3 + 14)
        pairs = _align(A, book.tok, a0, a1, b0, b1, book)
        c = _candidate(A, book, pairs)
        if c:
            out.append(c)
    # نفس الحتة ممكن تطلع من جروبين: نسيب الأقوى
    out.sort(key=lambda c: -c['weight'])
    kept = []
    for c in out:
        dup = False
        for k in kept:
            ov_a = min(c['a1'], k['a1']) - max(c['a0'], k['a0'])
            ov_b = min(c['b1'], k['b1']) - max(c['b0'], k['b0'])
            if ov_a >= 0.5 * (c['a1'] - c['a0'] + 1) and ov_b >= 0:
                dup = True
                break
        if not dup:
            kept.append(c)
    kept.sort(key=lambda c: c['a0'])
    return kept


def reading_track(cands):
    """أحسن سلسلة: الوقت بيزيد، والمكان في الكتاب بيزيد."""
    good = [c for c in cands if _accept(c)]
    n = len(good)
    if not n:
        return [], good
    best = [c['weight'] for c in good]
    prev = [-1] * n
    for k in range(n):
        ck = good[k]
        for p in range(k):
            cp = good[p]
            if cp['a1'] > ck['a0'] + 3:
                continue
            if ck['b1'] <= cp['b1']:
                continue                    # مش جديد: إعادة
            jump = ck['b0'] - cp['b1']
            if jump < -MAX_BACK:
                continue
            pen = 0.0
            if jump > BIG_JUMP:
                pen = min(ck['weight'] * 0.5, 5.0 + jump / 2000.0)
            v = best[p] + ck['weight'] - pen
            if v > best[k]:
                best[k], prev[k] = v, p
    k = max(range(n), key=lambda i: best[i])
    track = []
    while k >= 0:
        track.append(good[k])
        k = prev[k]
    track.reverse()
    return track, good


LOCAL_AHEAD = 350      # الدور المحلي: بيدوّر في الـ 350 كلمة اللي بعد آخر حتة اتقرت
LOCAL_WIN, LOCAL_STEP = 60, 30
CTX_AHEAD = 30         # «في مكانها بالظبط» = في أول 30 كلمة بعد آخر حتة اتقرت


def _local_pass(A, book, track, cands):
    """دور تاني أدق: بين كل قراءة واللي بعدها، الشيخ غالباً بيكمّل من نفس المكان.
    فبندوّر في كلامه على النص اللي بعد آخر حتة اتقرت على طول (من غير ما نستنى 3 كلمات سليمة ورا بعض)."""
    new = []
    marks = [(c['a1'], c['b1']) for c in track]
    nxt = [c['a0'] for c in track[1:]] + [len(A)]
    for (a_end, b_end), a_next in zip(marks, nxt):
        a = a_end + 1
        while a < a_next - 4:
            a1 = min(a_next, a + LOCAL_WIN)
            b0 = max(0, b_end - 5)
            b1 = min(len(book.tok), b_end + LOCAL_AHEAD)
            pairs = _align(A, book.tok, a, a1, b0, b1, book)
            c = _candidate(A, book, pairs)
            if not (c and _accept(c) and c['b1'] > b_end):
                # يمكن الشيخ بدأ الحتة اللي بعدها على طول بعبارة محفوظة: ندوّر في أول 30 كلمة بس
                pairs = _align(A, book.tok, a, a1, b0, min(len(book.tok), b_end + CTX_AHEAD), book)
                c = _candidate(A, book, pairs)
                if c:
                    c['ctx'] = True
            if c and _accept(c) and c['b1'] > b_end:
                if not any(c['a0'] <= k['a1'] and k['a0'] <= c['a1'] and abs(c['b0'] - k['b0']) < 40 for k in cands + new):
                    c['local'] = True
                    new.append(c)
                a = c['a1'] + 1
                b_end = max(b_end, c['b1'])
            else:
                a += LOCAL_STEP
    return new


def analyse(words, book):
    """كلام الشيخ (كلمات بأوقاتها) ← مقاطع القراءة + الإعادات + الاستشهادات."""
    A = asr_tokens(words)
    cands = candidates(A, book)
    track, good = reading_track(cands)
    extra = _local_pass(A, book, track, cands)
    if extra:
        cands = sorted(cands + extra, key=lambda c: c['a0'])
        track, good = reading_track(cands)
    # حتة لوحدها بعيدة جداً في الكتاب عن اللي قبلها واللي بعدها (زي خطبة الحاجة في أول الدرس
    # أو «السلام عليكم ورحمة الله وبركاته» في آخره) مش قراءة: تتشال من خط القراءة
    track, far = _drop_outliers(track)
    if far:
        ids = set(id(c) for c in far)
        good = [c for c in good if id(c) not in ids]
    # العبارة المحفوظة لوحدها ماتفتحش الكتاب، إلا لو الشيخ كمّل قراءة بعدها على طول
    weak = []
    for k, c in enumerate(track):
        if c.get('ctx') and c['weight'] < MIN_WEIGHT:
            nx = track[k + 1] if k + 1 < len(track) else None
            if not (nx and nx['t0'] - c['t1'] <= 6 and nx['b0'] - c['b1'] <= 15):
                weak.append(c)
    if weak:
        ids = set(id(c) for c in weak)
        track = [c for c in track if id(c) not in ids]
        good = [c for c in good if id(c) not in ids]
    in_track = set(id(c) for c in track)

    reads, repeats, others = [], [], []
    read_to = -1                 # آخر كلمة في الكتاب اتقرت لحد دلوقتي
    last = None
    for c in sorted(good, key=lambda c: c['a0']):
        if id(c) in in_track:
            new_pairs = [p for p in c['pairs'] if p[1] > read_to]
            if len(new_pairs) < MIN_WORDS:
                repeats.append(_describe(c, A, book, 'repeat'))
                continue
            if len(new_pairs) < len(c['pairs']):
                c2 = _candidate(A, book, new_pairs)
                c2['trimmed'] = True
                c = c2
            d = _describe(c, A, book, 'read')
            reasons = []
            if last is not None:
                jump = c['b0'] - last['b1']
                d['jump'] = jump
                if jump > BIG_JUMP:
                    reasons.append('قفزة في الكتاب')
            if c['n'] < GREEN_WORDS:
                reasons.append('قراءة قصيرة')
            if c['weight'] < GREEN_WEIGHT:
                reasons.append('كلمات مميزة قليلة')
            if c['density'] < 0.7:
                reasons.append('كلام كتير مش مطابق جوه المقطع')
            if c['prob'] < 0.5:
                reasons.append('التفريغ مش واثق')
            if c.get('ctx') and c['weight'] < MIN_WEIGHT:
                reasons.append('عبارة محفوظة (اتقبلت لأنها جاية في مكانها)')
            d['reasons'] = reasons
            d['confidence'] = 'red' if reasons else 'green'
            reads.append(d)
            read_to = max(read_to, c['b1'])
            last = c
        elif read_to >= 0 and c['b0'] <= read_to and c['b1'] >= _track_start(track) - 50:
            repeats.append(_describe(c, A, book, 'repeat'))
        else:
            others.append(_describe(c, A, book, 'other'))

    # نفس الكلام ممكن يطابق كذا مكان في الكتاب (رياض فيه أحاديث متكررة في أبواب تانية):
    # لو وقته جوه قراءة أو إعادة، يبقى هو هو، مش استشهاد
    taken = [(r['t0'], r['t1']) for r in reads + repeats]

    def overlaps(d):
        return any(min(d['t1'], b1) - max(d['t0'], a0) > 0.3 * (d['t1'] - d['t0']) for a0, b1 in taken)

    others = [o for o in others if not overlaps(o)]
    others = _dedupe_time(others)
    # «استشهاد» من نفس الحتة اللي بيتشرح فيها الدرس = إعادة، مش استشهاد
    if reads:
        lo, hi = min(r['b0'] for r in reads) - 150, max(r['b1'] for r in reads) + 150
        def in_lesson(o):
            return any(lo <= b <= hi for b in [o['b0']] + (o.get('alsoB') or []))
        inside = [o for o in others if in_lesson(o)]
        others = [o for o in others if not in_lesson(o)]
        repeats += inside
    # نفس الاستشهاد اتقال مرتين ورا بعض = واحد
    merged = []
    for o in sorted(others, key=lambda x: x['t0']):
        if merged and merged[-1]['from'] == o['from'] and o['t0'] - merged[-1]['t1'] < 10:
            merged[-1]['t1'] = max(merged[-1]['t1'], o['t1'])
            continue
        merged.append(o)
    others = merged
    # الكارت على الشاشة: قواعد أشد بكتير (قرار 60) — كلمات كتير، ومطابقة شبه كاملة،
    # ومش عبارة محفوظة متكررة في كل حتة (زي خطبة الحاجة)
    for o in others:
        o['card'] = is_card(o)

    # حاجات قربت من الشرط ومعدّتهوش، وجنب خط القراءة: ممكن تكون قراءة فاتت
    near = [_describe(c, A, book, 'near') for c in weak]
    for c in cands:
        if _accept(c) or c['n'] < 3:
            continue
        if any(min(c['t1'], b1) - max(c['t0'], a0) > 0 for a0, b1 in taken):
            continue
        if any(abs(c['b0'] - r['b1']) < 300 or abs(c['b0'] - r['b0']) < 300 for r in reads):
            if c['weight'] >= MIN_WEIGHT * 0.6:
                near.append(_describe(c, A, book, 'near'))
    return {'reads': reads, 'repeats': repeats, 'others': others, 'near': near,
            'asr_words': len(A), 'candidates': len(cands)}


def is_card(o):
    return bool(o['n'] >= CARD_WORDS and o['density'] >= 0.8 and o['weight'] >= CARD_WEIGHT
                and len(o.get('alsoAt') or []) <= 2)


def quran_citations(words, quran_book, busy):
    """الآيات اللي الشيخ استشهد بيها وهو بيشرح (في دروس غير التفسير). busy = أوقات القراءة من الكتاب."""
    A = asr_tokens(words)
    out = []
    for c in candidates(A, quran_book):
        if not _accept(c):
            continue
        d = _describe(c, A, quran_book, 'quran')
        if any(min(d['t1'], b1) - max(d['t0'], a0) > 0.3 * (d['t1'] - d['t0']) for a0, b1 in busy):
            continue
        d['alsoAt'] = []
        d['card'] = is_card(d)
        out.append(d)
    return _dedupe_time(out)


FAR = 2500             # حتة أبعد من كده عن جيرانها في خط القراءة = غريبة


def _drop_outliers(track):
    far = []
    changed = True
    while changed and len(track) >= 2:
        changed = False
        for k, c in enumerate(track):
            prev = track[k - 1] if k > 0 else None
            nxt = track[k + 1] if k + 1 < len(track) else None
            d_prev = abs(c['b0'] - prev['b1']) if prev else None
            d_next = abs(nxt['b0'] - c['b1']) if nxt else None
            ds = [d for d in (d_prev, d_next) if d is not None]
            if ds and min(ds) > FAR:
                far.append(c)
                track = track[:k] + track[k + 1:]
                changed = True
                break
    return track, far


def _dedupe_time(items):
    """لو أكتر من مكان في الكتاب طابق نفس الكلام، نسيب الأقوى."""
    items = sorted(items, key=lambda d: -d['weight'])
    out = []
    for d in items:
        if not any(min(d['t1'], o['t1']) - max(d['t0'], o['t0']) > 0.5 * (d['t1'] - d['t0']) for o in out):
            d['alsoAt'] = []
            out.append(d)
        else:
            for o in out:
                if min(d['t1'], o['t1']) - max(d['t0'], o['t0']) > 0:
                    o.setdefault('alsoAt', []).append(d['from'])
                    o.setdefault('alsoB', []).append(d['b0'])
                    break
    return sorted(out, key=lambda d: d['t0'])


def _track_start(track):
    return track[0]['b0'] if track else 0


def _describe(c, A, book, kind):
    p0, p1 = book.para_of(c['b0']), book.para_of(c['b1'])
    return {
        'kind': kind,
        't0': round(c['t0'], 2), 't1': round(c['t1'], 2),
        'b0': c['b0'], 'b1': c['b1'], 'n': c['n'], 'weight': c['weight'], 'rare': c['rare'],
        'density': c['density'], 'prob': c['prob'],
        'from': book.where(c['b0']), 'to': book.where(c['b1']),
        'para0': p0['id'], 'para1': p1['id'],
        'hadith0': p0.get('hadith'), 'hadith1': p1.get('hadith'),
        'text': source_excerpt(book, c['b0'], c['b1']),
        'heard': ' '.join(A[i]['n'] for i in range(c['a0'], c['a1'] + 1)),
        'words': [(round(A[i]['s'], 2), round(A[i]['e'], 2), j) for i, j, _ in c['pairs']],
    }


def source_excerpt(book, b0, b1):
    """النص بالحرف من المصدر، من أول كلمة اتقرت لآخر كلمة (حتى لو على أكتر من فقرة)."""
    out = []
    pi0, pi1 = book.tok_para[b0], book.tok_para[b1]
    for pi in range(pi0, pi1 + 1):
        p = book.paras[pi]
        s = book.tok_span[b0][0] if pi == pi0 else 0
        e = book.tok_span[b1][1] if pi == pi1 else len(p['text'])
        out.append(p['text'][s:e])
    return ' … '.join(out)
