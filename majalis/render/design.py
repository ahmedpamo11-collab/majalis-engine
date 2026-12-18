"""هوية «مجالس» على الشاشة: كل الأشكال صفحات HTML بتترسم صور (PNG شفافة) بمتصفح.

القواعد:
- النص اللي جوه الكتاب والكروت من المصدر بالحرف (بنشيل بس أرقام الحواشي وعلامات صفحات المطبوع
  اللي مش من الكلام نفسه)، والتفريغ عمره ما يظهر.
- مفيش أي حركة CSS: الصورة بتتاخد بعد ما الخطوط تخلص تحميل (فكرة اتعلمناها من «بث الدروس العلمية»).
- الإطار: 1920×1080.
"""
import html
import os
import re

FONTS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'assets', 'fonts')
W, H = 1920, 1080

# مكان الشيخ في مشهد الكتاب (الشباك اللي الفيديو بيبان منه)
WIN = (96, 150, 640, 800)          # x, y, w, h
PAGE = (800, 70, 1040, 940)        # كارت الصفحة

GREEN, DEEP, GOLD, GOLD_HI, CREAM, INK = '#0F2E26', '#08201A', '#C9A45C', '#E4C98E', '#F6EFDC', '#1E2A25'

_AR = str.maketrans('0123456789', '٠١٢٣٤٥٦٧٨٩')


def ar(n):
    return str(n).translate(_AR)


def _fonts_css():
    f = lambda name, fam, w: "@font-face{font-family:%s;font-weight:%d;src:url('file://%s/%s')}" % (fam, w, FONTS, name)
    return ''.join([
        f('scheherazade-new-400-arabic.woff2', 'SN', 400), f('scheherazade-new-700-arabic.woff2', 'SN', 700),
        f('noto-kufi-arabic-600-arabic.woff2', 'NK', 600), f('noto-kufi-arabic-700-arabic.woff2', 'NK', 700),
        f('ibm-plex-sans-arabic-500-arabic.woff2', 'PX', 500), f('ibm-plex-sans-arabic-600-arabic.woff2', 'PX', 600),
        f('ibm-plex-sans-arabic-500-latin.woff2', 'PX', 500),
    ])


# نقش هندسي (نجمة ثمانية) خفيف — مرسوم بالكود
def _pattern(color=GOLD, alpha=0.08, size=120):
    s, c, r = size, size / 2, size * 0.34
    import math
    def sq(rot):
        pts = ['%.1f,%.1f' % (c + r * math.cos(rot + k * math.pi / 2), c + r * math.sin(rot + k * math.pi / 2)) for k in range(4)]
        return '<polygon points="%s"/>' % ' '.join(pts)
    g = sq(math.pi / 4) + sq(0) + '<circle cx="%.1f" cy="%.1f" r="%.1f"/>' % (c, c, r * 0.42)
    for x, y in ((0, 0), (s, 0), (0, s), (s, s)):
        g += '<circle cx="%d" cy="%d" r="%.1f"/>' % (x, y, r * 0.42)
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d"><g fill="none" stroke="%s" '
           'stroke-opacity="%.2f" stroke-width="1.2">%s</g></svg>') % (s, s, color, alpha, g)
    import urllib.parse
    return 'url("data:image/svg+xml;utf8,%s")' % urllib.parse.quote(svg)


BASE_CSS = """
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1920px;height:1080px;background:transparent;overflow:hidden}
body{direction:rtl;font-family:PX,sans-serif;color:%(cream)s;-webkit-font-smoothing:antialiased}
.abs{position:absolute}
""" % {'cream': CREAM}


def page_doc(body, css=''):
    return ('<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><style>%s%s%s</style></head>'
            '<body>%s</body></html>') % (_fonts_css(), BASE_CSS, css, body)


# ───────────── تنضيف نص المصدر للعرض (من غير ما نغيّر كلمة) ─────────────
_FOOT = re.compile(r'\s*\(\s*¬\s*[\d\u0660-\u0669]+\s*\)')
_PAGEM = re.compile(r'\s*⦗[^⦘]*⦘\s*')


_LEADNUM = re.compile(r'^\s*[\d\u0660-\u0669]+\s*-\s*')


def clean_display(text):
    return re.sub(r'\s{2,}', ' ', _PAGEM.sub(' ', _FOOT.sub('', text))).strip()


def _excerpt(text, hs, he, before=170, after=330):
    """لو النص طويل: نعرض حتة حوالين الجزء المقروء، والحواف بـ «…» (كل كلمة فيها من المصدر)."""
    if len(text) <= 620:
        return text, hs, he, False, False
    a = max(0, hs - before)
    b = min(len(text), he + after)
    if a > 0:
        sp = text.rfind(' ', 0, a + 1)
        a = sp + 1 if sp > 0 else a
    if b < len(text):
        sp = text.find(' ', b)
        b = sp if sp > 0 else b
    return text[a:b], hs - a, he - a, a > 0, b < len(text)


# ───────────── مشهد الكتاب ─────────────
BOOK_CSS = """
.bg{left:0;top:0;width:1920px;height:1080px;background:
  radial-gradient(70%% 80%% at 62%% 45%%, #17473B 0%%, %(green)s 45%%, %(deep)s 100%%);}
.pat{left:0;top:0;width:1920px;height:1080px;background-image:%(pat)s;background-size:120px 120px;opacity:1}
.vig{left:0;top:0;width:1920px;height:1080px;background:radial-gradient(90%% 90%% at 50%% 50%%, transparent 55%%, rgba(0,0,0,.45) 100%%)}
.win-ring{border-radius:320px 320px 22px 22px;border:2.5px solid %(gold)s;box-shadow:0 0 0 10px rgba(201,164,92,.10), 0 30px 80px rgba(0,0,0,.45)}
.win-ring2{border-radius:330px 330px 30px 30px;border:1px solid rgba(201,164,92,.45)}
.card{background:linear-gradient(180deg,#FBF6EA 0%%,#F3EAD4 100%%);border-radius:18px;
  box-shadow:0 40px 90px rgba(0,0,0,.45), inset 0 0 0 1px rgba(120,90,40,.18);overflow:hidden}
.card:before{content:"";position:absolute;inset:14px;border:1.5px solid rgba(201,164,92,.75);border-radius:10px;pointer-events:none}
.card:after{content:"";position:absolute;inset:20px;border:1px solid rgba(201,164,92,.35);border-radius:7px;pointer-events:none}
.hd{position:absolute;top:44px;left:60px;right:60px;display:flex;justify-content:space-between;align-items:center;
  color:#7A6236;font:600 24px NK,sans-serif}
.hd .kitab{opacity:.85}
.bab{position:absolute;top:96px;left:70px;right:70px;text-align:center;color:#5B3F12;font:700 31px NK,sans-serif;line-height:1.55}
.rule{position:absolute;left:180px;right:180px;height:1.5px;background:linear-gradient(90deg,transparent,%(gold)s,transparent)}
.num{position:absolute;width:92px;height:92px;right:70px;display:flex;align-items:center;justify-content:center;
  color:%(green)s;font:700 30px NK,sans-serif}
.num svg{position:absolute;inset:0}
.txt{position:absolute;left:80px;right:80px;color:%(ink)s;font-family:SN,serif;text-align:justify;line-height:1.95}
.txt .dim{color:rgba(30,42,37,.38)}
.txt .hl{background:linear-gradient(180deg,transparent 58%%, rgba(201,164,92,.42) 58%%);border-radius:3px;color:#14211C}
.ft{position:absolute;bottom:42px;left:60px;right:60px;display:flex;justify-content:space-between;color:#8A7347;font:500 21px PX,sans-serif}
""" % {'green': GREEN, 'deep': DEEP, 'gold': GOLD, 'ink': INK, 'pat': _pattern()}


def _octagon(size=92):
    import math
    c = size / 2
    pts = lambda r, rot: ' '.join('%.1f,%.1f' % (c + r * math.cos(rot + k * math.pi / 4), c + r * math.sin(rot + k * math.pi / 4)) for k in range(8))
    return ('<svg width="%d" height="%d"><polygon points="%s" fill="%s" fill-opacity=".14" stroke="%s" stroke-width="2"/>'
            '<polygon points="%s" fill="none" stroke="%s" stroke-opacity=".5" stroke-width="1"/></svg>') % (
        size, size, pts(c - 3, math.pi / 8), GOLD, GOLD, pts(c - 11, math.pi / 8), GOLD)


def book_scene(p, hs, he, book_title='رياض الصالحين', edition='تحقيق الفحل'):
    """صفحة الكتاب + شباك الشيخ (مكانه شفاف). p = الفقرة من books، و[hs, he) = الجزء المقروء في نصها."""
    raw = p['text']
    m = _LEADNUM.match(raw)                       # رقم الحديث في أول الفقرة بيظهر في الميدالية
    if m and p.get('hadith'):
        cut = m.end()
        raw, hs, he = raw[cut:], max(0, hs - cut), max(0, he - cut)
    # نحسب أماكن الجزء المقروء بعد التنضيف
    pre, mid, post = clean_display(raw[:hs]), clean_display(raw[hs:he]), clean_display(raw[he:])
    text = ' '.join(x for x in (pre, mid, post) if x)
    a = len(pre) + (1 if pre else 0)
    b = a + len(mid)
    text, a, b, cut_l, cut_r = _excerpt(text, a, b)
    e = html.escape
    body_txt = ''
    if cut_l:
        body_txt += '<span class="dim">… </span>'
    body_txt += '<span class="dim">%s</span><span class="hl">%s</span><span class="dim">%s</span>' % (
        e(text[:a]), e(text[a:b]), e(text[b:]))
    if cut_r:
        body_txt += '<span class="dim"> …</span>'
    n = len(text)
    fs = 50 if n < 260 else 45 if n < 380 else 41 if n < 520 else 37
    x, y, w, h = PAGE
    wx, wy, ww, wh = WIN
    num = ''
    if p.get('hadith'):
        num = '<div class="num" style="top:%dpx">%s<span style="position:relative">%s</span></div>' % (178, _octagon(), ar(p['hadith']))
    bab = e(re.sub(r'^\s*[\d\u0660-\u0669]+\s*-\s*', '', p.get('babTitle') or ''))
    body = '''
<div class="abs bg"></div><div class="abs pat"></div><div class="abs vig"></div>
<div class="abs win-ring2" style="left:%dpx;top:%dpx;width:%dpx;height:%dpx"></div>
<div class="abs win-ring" style="left:%dpx;top:%dpx;width:%dpx;height:%dpx"></div>
<div class="abs card" style="left:%dpx;top:%dpx;width:%dpx;height:%dpx">
  <div class="hd"><span class="kitab">%s</span><span>%s</span></div>
  <div class="bab">%s</div>
  <div class="rule" style="top:170px"></div>
  %s
  <div class="txt" id="txt" style="top:%dpx;bottom:110px;font-size:%dpx">%s</div>
  <div class="ft"><span>%s · %s</span><span>%s</span></div>
</div>''' % (wx - 12, wy - 12, ww + 24, wh + 24, wx, wy, ww, wh, x, y, w, h,
             e(p.get('kitabTitle') or book_title), e(book_title), bab, num,
             280 if num else 200, fs, body_txt, e(book_title), e(edition),
             ('حديث رقم ' + ar(p['hadith'])) if p.get('hadith') else '')
    # الشباك: الصورة كلها مقفولة ما عدا شكل المحراب (الفيديو بيبان منه)
    hole = ('M0,0H1920V1080H0Z M{x},{yb} V{ya} A{r},{r} 0 0 1 {x2},{ya} V{yb} Z').format(
        x=wx, x2=wx + ww, ya=wy + ww / 2, yb=wy + wh, r=ww / 2)
    css = BOOK_CSS + '.bg,.pat,.vig{clip-path:path(evenodd,"%s")}' % hole
    return page_doc(body, css)


# ───────────── الكروت (فوق الشيخ) ─────────────
CARD_CSS = """
.lt{right:96px;bottom:86px;padding:22px 36px 24px 44px;border-radius:14px;
  background:linear-gradient(270deg, rgba(8,32,26,.92), rgba(15,46,38,.80));border-right:5px solid %(gold)s;
  box-shadow:0 20px 60px rgba(0,0,0,.4)}
.lt .role{font:600 24px PX,sans-serif;color:%(goldhi)s}
.lt .name{font:700 52px NK,sans-serif;color:#fff;line-height:1.35}
.lt .meta{font:500 26px PX,sans-serif;color:rgba(246,239,220,.86);margin-top:6px}
.lt .meta b{color:%(goldhi)s;font-weight:600}
.cite{left:50%%;transform:translateX(-50%%);bottom:70px;width:1500px;padding:28px 56px 26px;border-radius:18px;
  background:linear-gradient(180deg, rgba(251,246,234,.97), rgba(243,234,212,.97));color:%(ink)s;text-align:center;
  box-shadow:0 30px 80px rgba(0,0,0,.45)}
.cite:before{content:"";position:absolute;inset:9px;border:1.5px solid rgba(201,164,92,.7);border-radius:12px}
.cite .q{font:400 46px SN,serif;line-height:1.75}
.cite .src{margin-top:8px;font:600 24px PX,sans-serif;color:#7A6236}
.cite .tag{position:absolute;top:-22px;right:60px;background:%(green)s;color:%(goldhi)s;font:600 22px PX,sans-serif;
  padding:6px 20px;border-radius:999px;border:1.5px solid %(gold)s}
""" % {'gold': GOLD, 'goldhi': GOLD_HI, 'ink': INK, 'green': GREEN}


def lower_third(name, role, meta1, meta2=''):
    e = html.escape
    body = '<div class="abs lt"><div class="role">%s</div><div class="name">%s</div><div class="meta"><b>%s</b>%s</div></div>' % (
        e(role), e(name), e(meta1), (' · ' + e(meta2)) if meta2 else '')
    return page_doc(body, CARD_CSS)


def citation_card(text, source, kind):
    e = html.escape
    tag = 'قال الله تعالى' if kind == 'quran' else 'حديث'
    t = clean_display(text)
    if kind == 'quran':
        t = '﴿' + t + '﴾'
    body = '<div class="abs cite"><div class="tag">%s</div><div class="q">%s</div><div class="src">%s</div></div>' % (
        e(tag), e(t), e(source))
    return page_doc(body, CARD_CSS)
