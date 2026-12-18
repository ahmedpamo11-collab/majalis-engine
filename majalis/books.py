"""نصوص الكتب: بتتقرا من data/ زي ما هي من المصدر، وبيتعمل منها «شريط كلمات» للبحث.

كل كلمة في الشريط عارفة: هي في أنهي فقرة، ومكانها بالظبط في النص الأصلي (عشان التظليل بعدين).
"""
import json
import math
import os
import re
from collections import Counter, defaultdict

from . import arabic

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data')
_AR_DIGITS = str.maketrans('٠١٢٣٤٥٦٧٨٩', '0123456789')
_SKIP = re.compile(r'\(\s*¬\s*[\d٠-٩]+\s*\)|⦗[^⦘]*⦘|\[[^\]]*\]')


def _num(s):
    s = (s or '').translate(_AR_DIGITS).strip()
    return int(s) if s.isdigit() else None


class Book:
    """شريط كلمات واحد للكتاب كله، بالترتيب."""

    def __init__(self, key, title, paras, search_map=None):
        self.key = key
        self.search_map = search_map or {}
        self.title = title
        self.paras = paras            # [{id, kind, bab, babTitle, kitab, hadith, page, text}]
        self.tok = []                 # الكلمات الموحّدة
        self.tok_para = []            # رقم الفقرة لكل كلمة
        self.tok_span = []            # (بداية، نهاية) الكلمة في نص الفقرة الأصلي
        for pi, p in enumerate(paras):
            p['tok0'] = len(self.tok)
            t = p['text']
            for k_, v_ in self.search_map.items():
                t = t.replace(k_, v_)          # نفس الطول، فأماكن الكلمات في النص الأصلي ما بتتغيرش
            for w, span in tokens_with_spans(t):
                self.tok.append(w)
                self.tok_para.append(pi)
                self.tok_span.append(span)
            p['tok1'] = len(self.tok)
        # وزن الكلمة: الكلمات المتكررة في كل الكتاب (قال، عن، الله) وزنها قليل
        df = Counter()
        for p in paras:
            df.update(set(self.tok[p['tok0']:p['tok1']]))
        n = max(1, len(paras))
        self.idf = {w: math.log((n + 1) / (c + 0.5)) for w, c in df.items()}
        self.max_idf = math.log((n + 1) / 0.5)
        # فهرس التلات كلمات ← أماكنها
        self.tri = defaultdict(list)
        for i in range(len(self.tok) - 2):
            self.tri[(self.tok[i], self.tok[i + 1], self.tok[i + 2])].append(i)
        self.stem_tri = defaultdict(list)
        st = [arabic.stem(w) for w in self.tok]
        self._stems = st
        for i in range(len(st) - 2):
            self.stem_tri[(st[i], st[i + 1], st[i + 2])].append(i)

    def weight(self, w):
        return self.idf.get(w, self.max_idf)

    def para_of(self, tok_index):
        return self.paras[self.tok_para[tok_index]]

    def where(self, tok_index):
        """وصف مكان الكلمة للبني آدم: الباب والحديث."""
        p = self.para_of(tok_index)
        if p.get('kind') == 'ayah':
            return '%s %d' % (p['surahName'], p['ayah'])
        if p.get('hadith'):
            return 'حديث %d' % p['hadith']
        return (p.get('babTitle') or p.get('kitabTitle') or self.title)[:60]


def tokens_with_spans(text):
    skip = [m.span() for m in _SKIP.finditer(text)]

    def skipped(a, b):
        return any(s <= a < e or s < b <= e for s, e in skip)

    for m in re.finditer(r'\S+', text):
        a, b = m.span()
        if skipped(a, b):
            continue
        for w in arabic.words(m.group(0)):
            yield w, (a, b)


_cache = {}


def riyad():
    if 'RYS' in _cache:
        return _cache['RYS']
    d = json.load(open(os.path.join(DATA, 'riyad', 'book.json'), encoding='utf-8'))
    kitabs = [k[0] for k in d['k']]
    paras = []
    for e in d['b']:
        kitab, bab_no, bab_title, page = e[0], e[1], e[2], e[3]
        kt = kitabs[kitab] if 0 <= kitab < len(kitabs) else ''
        for label, items in e[5]:
            h = _num(label)
            for k, (text, pg) in enumerate(items):
                paras.append({
                    'id': len(paras), 'kind': 'hadith' if h else 'text',
                    'kitab': kitab, 'kitabTitle': kt,
                    'bab': _num(bab_no), 'babTitle': bab_title,
                    'hadith': h, 'part': k, 'page': _num(pg) or _num(page), 'text': text,
                })
    b = Book('RYS', 'رياض الصالحين', paras)
    b.source = d.get('src')
    _cache['RYS'] = b
    return b


AR_NUM = str.maketrans('0123456789', '٠١٢٣٤٥٦٧٨٩')


def quran():
    """القرآن آية آية (نفس نص تطبيق التفسير). الألف الخنجرية بتتحول ألف عشان البحث بس."""
    if 'QUR' in _cache:
        return _cache['QUR']
    q = json.load(open(os.path.join(DATA, 'quran', 'quran.json'), encoding='utf-8'))
    paras = []
    for s in q:
        for v in s['verses']:
            paras.append({'id': len(paras), 'kind': 'ayah', 'surah': s['id'], 'surahName': s['name'],
                          'ayah': v['id'], 'hadith': None, 'text': v['text'],
                          'babTitle': '%s %d' % (s['name'], v['id'])})
    b = Book('QUR', 'القرآن الكريم', paras, search_map={'\u0670': 'ا'})
    _cache['QUR'] = b
    return b


def get(key):
    if key == 'RYS':
        return riyad()
    if key == 'QUR':
        return quran()
    raise KeyError('الكتاب ده لسه مش متجهّز: %s' % key)
