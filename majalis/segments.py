"""من «مقاطع القراءة» لـ«مقاطع الشاشة»: إمتى الكتاب يظهر وإمتى يختفي، من غير رعشة."""

PRE = 0.5          # الكتاب يظهر قبل أول كلمة بنص ثانية
POST = 1.2         # ويفضل ثانية وشوية بعد آخر كلمة
MERGE_GAP = 4.0    # لو الوقفة بين قرايتين أقل من 4 ثواني، الكتاب يفضل
MIN_SHOT = 4.0     # مفيش لقطة (كتاب أو شيخ) أقل من 4 ثواني


def build(reads, duration):
    segs = []
    for r in sorted(reads, key=lambda r: r['t0']):
        s = max(0.0, r['t0'] - PRE)
        e = min(duration, r['t1'] + POST) if duration else r['t1'] + POST
        if segs and s - segs[-1]['end'] < MERGE_GAP:
            g = segs[-1]
            g['end'] = max(g['end'], e)
            g['parts'].append(r)
        else:
            segs.append({'start': s, 'end': e, 'parts': [r]})
    # أقل لقطة: الكتاب
    for g in segs:
        if g['end'] - g['start'] < MIN_SHOT:
            g['end'] = g['start'] + MIN_SHOT
    # أقل لقطة: الشيخ بين مقطعين ← لو أقل من 4 ثواني، ندمج
    out = []
    for g in segs:
        if out and g['start'] - out[-1]['end'] < MIN_SHOT:
            out[-1]['end'] = max(out[-1]['end'], g['end'])
            out[-1]['parts'] += g['parts']
        else:
            out.append(g)
    if duration:
        for g in out:
            g['end'] = min(g['end'], duration)
    res = []
    for k, g in enumerate(out, 1):
        reasons = sorted({x for p in g['parts'] for x in p.get('reasons', [])})
        res.append({
            'id': k,
            'start': round(g['start'], 2), 'end': round(g['end'], 2),
            'confidence': 'red' if reasons else 'green', 'reasons': reasons,
            'from': g['parts'][0]['from'], 'to': g['parts'][-1]['to'],
            'b0': g['parts'][0]['b0'], 'b1': g['parts'][-1]['b1'],
            'hadith0': g['parts'][0].get('hadith0'), 'hadith1': g['parts'][-1].get('hadith1'),
            'text': ' … '.join(p['text'] for p in g['parts']),
            'parts': [{k2: p[k2] for k2 in ('t0', 't1', 'b0', 'b1', 'n', 'weight', 'words')} for p in g['parts']],
        })
    return res
