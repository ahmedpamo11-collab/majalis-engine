"""ملف لـ Premiere (Final Cut XML — بيتفتح من File ← Import).

V1: فيديو الشيخ متقطّع عند مشاهد الكتاب (في المشهد: الفيديو بيصغر ويروح مكان الشباك).
V2: صفحة الكتاب (صورة شفافة فيها شباك الشيخ).
V3: الكروت (اسم الشيخ والاستشهادات).
A1: الصوت كامل من غير قطع. والفصول علامات (Markers) على التايملاين.
كل الصور في فولدر graphics جنب الملف. لو Premiere قال الملفات مش لاقيها: اختار أول واحدة، والباقي بيتلقط لوحده.
"""
import os
from xml.sax.saxutils import escape

from . import design

FPS = 25
DISSOLVE = 15        # فريمات (٠٫٦ ثانية)


def _f(t):
    return int(round(t * FPS))


def _rate():
    return '<rate><timebase>%d</timebase><ntsc>FALSE</ntsc></rate>' % FPS


def _file(fid, name, path, dur, w=1920, h=1080, audio=False, defined=set()):
    if fid in defined:
        return '<file id="%s"/>' % fid
    defined.add(fid)
    url = 'file://localhost/' + path.replace(os.sep, '/').lstrip('/')
    a = ('<audio><samplecharacteristics><depth>16</depth><samplerate>48000</samplerate></samplecharacteristics>'
         '<channelcount>2</channelcount></audio>') if audio else ''
    return ('<file id="%s"><name>%s</name><pathurl>%s</pathurl>%s<duration>%d</duration><media><video>'
            '<samplecharacteristics>%s<width>%d</width><height>%d</height></samplecharacteristics></video>%s</media></file>') % (
        fid, escape(name), escape(url), _rate(), dur, _rate(), w, h, a)


def _motion(scale, cx, cy):
    return ('<filter><effect><name>Basic Motion</name><effectid>basic</effectid><effectcategory>motion</effectcategory>'
            '<effecttype>motion</effecttype><mediatype>video</mediatype>'
            '<parameter><parameterid>scale</parameterid><name>Scale</name><valuemin>0</valuemin><valuemax>1000</valuemax>'
            '<value>%.2f</value></parameter>'
            '<parameter><parameterid>center</parameterid><name>Center</name><value><horiz>%.5f</horiz><vert>%.5f</vert></value></parameter>'
            '</effect></filter>') % (scale, cx, cy)


def _dissolve(start, end, align):
    return ('<transitionitem><start>%d</start><end>%d</end><alignment>%s</alignment>%s<effect><name>Cross Dissolve</name>'
            '<effectid>Cross Dissolve</effectid><effectcategory>Dissolve</effectcategory><effecttype>transition</effecttype>'
            '<mediatype>video</mediatype></effect></transitionitem>') % (start, end, align, _rate())


def write_xml(plan, graphics_dir, out_path, source_name, duration, name=None):
    defined = set()
    total = _f(duration)
    name = name or plan.get('lesson', 'مجالس')
    src_dur = total
    wx, wy, ww, wh = design.WIN
    scale = 100.0 * wh / design.H
    cx = (wx + ww / 2 - design.W / 2) / design.W
    cy = (wy + wh / 2 - design.H / 2) / design.H
    # V1: قطع عند كل مشهد كتاب
    cuts = [0]
    for sc in plan['book_scenes']:
        cuts += [_f(sc['start']), _f(sc['end'])]
    cuts.append(total)
    cuts = sorted(set(c for c in cuts if 0 <= c <= total))
    in_scene = lambda a: any(_f(sc['start']) <= a < _f(sc['end']) for sc in plan['book_scenes'])
    v1, k = [], 0
    for a, b in zip(cuts, cuts[1:]):
        if b <= a:
            continue
        k += 1
        filt = _motion(scale, cx, cy) if in_scene(a) else ''
        v1.append('<clipitem id="v1-%d"><name>%s</name><enabled>TRUE</enabled><duration>%d</duration>%s<start>%d</start>'
                  '<end>%d</end><in>%d</in><out>%d</out>%s%s</clipitem>' % (
                      k, escape(source_name), src_dur, _rate(), a, b, a, b,
                      _file('src', source_name, source_name, src_dur, audio=True, defined=defined), filt))
        if b != total:
            v1.append(_dissolve(b - DISSOLVE // 2, b + DISSOLVE - DISSOLVE // 2, 'center'))
    # V2: صفحات الكتاب
    v2 = []
    for si, sc in enumerate(plan['book_scenes']):
        vs = sc['views']
        for vi, v in enumerate(vs):
            a = _f(v['at']) if vi else _f(sc['start'])
            b = _f(vs[vi + 1]['at']) if vi + 1 < len(vs) else _f(sc['end'])
            if b <= a:
                continue
            fid = 'g-' + v['png']
            path = os.path.join(graphics_dir, v['png'])
            if vi == 0:
                v2.append(_dissolve(a, a + DISSOLVE, 'start-black'))
            v2.append('<clipitem id="v2-%d-%d"><name>%s</name><enabled>TRUE</enabled><duration>%d</duration>%s<start>%d</start>'
                      '<end>%d</end><in>0</in><out>%d</out>%s</clipitem>' % (
                          si, vi, escape(v['png']), 86400 * FPS, _rate(), a, b, b - a,
                          _file(fid, v['png'], path, 86400 * FPS, defined=defined)))
            if vi + 1 == len(vs):
                v2.append(_dissolve(b - DISSOLVE, b, 'end-black'))
    # V3: الكروت
    v3 = []
    for ci, c in enumerate(plan['cards']):
        if 'png' not in c:
            continue
        a, b = _f(c['start']), _f(c['end'])
        path = os.path.join(graphics_dir, c['png'])
        v3.append(_dissolve(a, a + 8, 'start-black'))
        v3.append('<clipitem id="v3-%d"><name>%s</name><enabled>TRUE</enabled><duration>%d</duration>%s<start>%d</start>'
                  '<end>%d</end><in>0</in><out>%d</out>%s</clipitem>' % (
                      ci, escape(c['png']), 86400 * FPS, _rate(), a, b, b - a,
                      _file('g-' + c['png'], c['png'], path, 86400 * FPS, defined=defined)))
        v3.append(_dissolve(b - 8, b, 'end-black'))
    a1 = ('<clipitem id="a1"><name>%s</name><enabled>TRUE</enabled><duration>%d</duration>%s<start>0</start><end>%d</end>'
          '<in>0</in><out>%d</out><file id="src"/><sourcetrack><mediatype>audio</mediatype><trackindex>1</trackindex>'
          '</sourcetrack></clipitem>') % (escape(source_name), src_dur, _rate(), total, total)
    marks = ''.join('<marker><name>%s</name><comment></comment><in>%d</in><out>-1</out></marker>' % (
        escape(c['title']), _f(c['t'])) for c in plan.get('chapters', []))
    for sc in plan['book_scenes']:
        if sc['confidence'] == 'red':
            marks += '<marker><name>راجع: الكتاب هنا مش أكيد</name><comment></comment><in>%d</in><out>-1</out></marker>' % _f(sc['start'])
    fmt = ('<format><samplecharacteristics>%s<width>1920</width><height>1080</height><pixelaspectratio>square</pixelaspectratio>'
           '<fielddominance>none</fielddominance></samplecharacteristics></format>') % _rate()
    track = lambda items: '<track>%s<enabled>TRUE</enabled><locked>FALSE</locked></track>' % ''.join(items)
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n<xmeml version="5"><sequence id="seq">'
           '<name>%s</name><duration>%d</duration>%s<timecode>%s<string>00:00:00:00</string><frame>0</frame>'
           '<displayformat>NDF</displayformat></timecode>%s<media><video>%s%s%s%s</video><audio>%s</audio></media>'
           '</sequence></xmeml>\n') % (escape(name), total, _rate(), _rate(), marks, fmt, track(v1), track(v2), track(v3),
                                       track([a1]))
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write(xml)
    return out_path
