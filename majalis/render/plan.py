"""خطة الإخراج: من نتيجة المطابقة لقايمة «إيه يظهر إمتى» (مستقلة عن برنامج الإخراج).

نفس الخطة دي بتطلع منها: الفيديو النهائي (ffmpeg)، وملف Premiere (XML)، وفصول يوتيوب.
"""
from . import design

TRANS = 0.6            # مدة دخول/خروج مشهد الكتاب (الشيخ بيصغر ويروح جوه المحراب)
SAFE_EDGE = 90         # ولا كارت استشهاد في أول/آخر دقيقة ونص (المقدمة والخاتمة زي ما هم)
CITE_MIN, CITE_MAX = 5.0, 10.0


def _split_by_para(book, part):
    """جزء القراءة ممكن يعدّي من حديث للي بعده: نقسمه على الفقرات، وكل فقرة ليها وقتها."""
    pieces = {}
    for s, e, j in part['words']:
        pi = book.tok_para[j]
        d = pieces.setdefault(pi, {'t0': s, 't1': e, 'j0': j, 'j1': j})
        d['t0'], d['t1'] = min(d['t0'], s), max(d['t1'], e)
        d['j0'], d['j1'] = min(d['j0'], j), max(d['j1'], j)
    out = []
    for pi in sorted(pieces):
        d = pieces[pi]
        p = book.paras[pi]
        out.append({'para': pi, 't0': d['t0'], 't1': d['t1'],
                    'hs': book.tok_span[d['j0']][0],
                    'he': book.tok_span[d['j1']][1], 'hadith': p.get('hadith'),
                    'label': book.where(d['j0'])})
    return out


def build(book, analysis, segs, duration, lesson):
    plan = {'lesson': lesson, 'duration': duration, 'book': book.key, 'book_scenes': [], 'cards': [], 'chapters': []}
    last_hadith = None
    for g in segs:
        if g['end'] - g['start'] < 1 or (duration and g['start'] >= duration):
            continue
        pages = []
        for part in g['parts']:
            for pc in _split_by_para(book, part):
                pages.append(pc)
        # الصفحة بتتغير لما الشيخ يبدأ فقرة جديدة (أو جزء تاني من نفس الفقرة)
        views = []
        for pc in pages:
            start = max(g['start'], pc['t0'] - 0.4)
            if views and views[-1]['para'] == pc['para']:
                views[-1]['he'] = max(views[-1]['he'], pc['he'])
                views.append(dict(views[-1], at=start, hs=pc['hs'], he=pc['he']))
            else:
                views.append({'at': start, 'para': pc['para'], 'hs': pc['hs'], 'he': pc['he'], 'label': pc['label']})
            if pc['hadith'] and pc['hadith'] != last_hadith:
                plan['chapters'].append({'t': max(0.0, g['start']), 'title': pc['label']})
                last_hadith = pc['hadith']
        views[0]['at'] = g['start']
        plan['book_scenes'].append({'start': g['start'], 'end': g['end'], 'confidence': g['confidence'], 'views': views})
    # كارت اسم الشيخ بعد بداية الدرس بشوية
    busy = [(b['start'] - 1, b['end'] + 1) for b in plan['book_scenes']]
    t = 10.0
    for a0, b1 in sorted(busy):
        if t + 7 <= a0:
            break
        t = max(t, b1 + 1)
    plan['cards'].append({'kind': 'name', 'start': t, 'end': t + 7})
    cites = list(analysis.get('others') or []) + list(analysis.get('quran') or [])
    for c in sorted(cites, key=lambda c: -c['weight']):
        if not c.get('card'):
            continue
        t0, t1 = c['t0'] - 0.3, c['t1'] + 2.0
        t1 = min(max(t1, t0 + CITE_MIN), t0 + CITE_MAX)
        if t0 < SAFE_EDGE or t1 > duration - SAFE_EDGE:
            continue
        if any(min(t1, b1) - max(t0, a0) > 0 for a0, b1 in busy):
            continue
        if any(min(t1, x['end']) - max(t0, x['start']) > 0 for x in plan['cards']):
            continue
        plan['cards'].append({'kind': 'cite', 'start': t0, 'end': t1, 'text': c['text'], 'source': c['from'],
                              'type': 'quran' if c['kind'] == 'quran' else 'hadith', 'b0': c['b0']})
    plan['cards'].sort(key=lambda x: x['start'])
    return plan


def chapters_text(plan):
    """فصول يوتيوب: نفس الوقت = فصل واحد (حديث ٧٤٩–٧٥١)، وبين كل فصل والتاني ١٠ ثواني على الأقل."""
    rows = []
    for c in plan['chapters']:
        t = int(c['t'])
        if rows and t - rows[-1][0] < 10:
            first = rows[-1][1].split('–')[0]
            num = c['title'].replace('حديث ', '')
            rows[-1][1] = first + '–' + num
            continue
        rows.append([t, c['title']])
    lines = ['%d:%02d %s' % (t // 60, t % 60, title) for t, title in rows]
    if lines and not lines[0].startswith('0:00'):
        lines.insert(0, '0:00 المقدمة')
    return '\n'.join(lines)
