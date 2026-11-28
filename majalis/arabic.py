"""توحيد الحروف العربية للبحث بس.

القاعدة: النص اللي بيتعرض على الشاشة عمره ما بيعدّي من هنا. التوحيد ده عشان نقارن
كلام الشيخ (التفريغ) بنص الكتاب، وبعدها نرجع للنص الأصلي بتشكيله من المصدر.
"""
import re
import unicodedata

# الرموز المختصرة في الشاملة ← الكلام اللي الشيخ بيقوله فعلاً
LIGATURES = {
    'ﷺ': 'صلى الله عليه وسلم',
    'ﷻ': 'جل جلاله',
    '﵁': 'رضي الله عنه',
    '﵂': 'رضي الله عنها',
    '﵃': 'رضي الله عنهم',
    '﵄': 'رضي الله عنهما',
    '﵇': 'عليه السلام',
    '﵎': 'تبارك وتعالى',
    '﵀': 'رحمه الله',
    '﷾': 'سبحانه وتعالى',
    '﷿': 'عز وجل',
    '﷽': 'بسم الله الرحمن الرحيم',
    'ﷲ': 'الله',
}

_DIACRITICS = re.compile('[ؐ-ًؚ-ٰٟۖ-ۭ࣓-ࣿ]')
_TATWEEL = 'ـ'
# أرقام الحواشي (¬١) وأرقام صفحات المطبوع ⦗١٠⦘ وأي حاجة بين أقواس مربعة [البقرة: ٥]
_FOOTNOTE = re.compile(r'\(\s*¬\s*[\d٠-٩]+\s*\)')
_PAGEMARK = re.compile(r'⦗[^⦘]*⦘')
_BRACKET = re.compile(r'\[[^\]]*\]')
_NON_LETTER = re.compile(r'[^ء-ي\s]')

_MAP = str.maketrans({
    'أ': 'ا', 'إ': 'ا', 'آ': 'ا', 'ٱ': 'ا', 'ٲ': 'ا', 'ٳ': 'ا',
    'ى': 'ي', 'ئ': 'ي', 'ی': 'ي',
    'ؤ': 'و',
    'ة': 'ه',
    'ء': '',
    'ک': 'ك',
})


def strip_marks(text):
    """يشيل الحواشي وأرقام الصفحات وما بين [] (زي «[البقرة: ٥]» اللي الشيخ مش بيقراه)."""
    text = _FOOTNOTE.sub(' ', text)
    text = _PAGEMARK.sub(' ', text)
    text = _BRACKET.sub(' ', text)
    return text


def expand_ligatures(text):
    for k, v in LIGATURES.items():
        text = text.replace(k, ' ' + v + ' ')
    return text


def norm_word(w):
    w = unicodedata.normalize('NFKC', w) if any('ﭐ' <= c <= '﻿' for c in w if c not in LIGATURES) else w
    w = _DIACRITICS.sub('', w).replace(_TATWEEL, '')
    w = w.translate(_MAP)
    w = _NON_LETTER.sub('', w)
    return w


def words(text):
    """نص (من الكتاب أو التفريغ) ← كلمات موحّدة."""
    text = expand_ligatures(strip_marks(text))
    out = []
    for raw in text.split():
        w = norm_word(raw)
        if w:
            out.append(w)
    return out


_PREFIXES = ('وال', 'فال', 'بال', 'كال', 'لل', 'ال', 'و', 'ف')


def stem(w):
    """جذع تقريبي: من غير «و» و«ف» و«ال» في الأول (عشان «فقال» = «قال»)."""
    for p in _PREFIXES:
        if w.startswith(p) and len(w) - len(p) >= 2:
            return w[len(p):]
    return w


def similar(a, b):
    """قد إيه الكلمتين قريبين (من 0 لـ 1)، بيسامح في أخطاء التفريغ البسيطة."""
    if a == b:
        return 1.0
    sa, sb = stem(a), stem(b)
    if sa == sb:
        return 0.95
    la, lb = len(sa), len(sb)
    if min(la, lb) <= 2:
        return 0.0
    if abs(la - lb) > 2:
        return 0.0
    d = _lev(sa, sb)
    r = 1.0 - d / max(la, lb)
    return r if r >= 0.75 else 0.0


def _lev(a, b):
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]
