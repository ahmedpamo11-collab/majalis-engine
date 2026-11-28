"""صفحة المراجعة: كل مرة الكتاب هيظهر فيها، وأحمد يعدّي على الأحمر بس ويدوس «اعتماد».

بتتفتح جوه Colab نفسه (والحفظ بيروح على الدرايف على طول)، وكمان بتتحفظ كملف review.html في فولدر الدرس.
"""
import base64
import html
import json
import os

from . import pipeline

CSS = """
:root{--g:#0F2E26;--g2:#173f35;--gold:#C9A45C;--cream:#F6EFDC;--red:#b4432f;--ok:#3d7a4f;--ink:#1d2a26}
*{box-sizing:border-box}
.mj{direction:rtl;font-family:'IBM Plex Sans Arabic','Noto Kufi Arabic',Tahoma,sans-serif;color:var(--ink);background:var(--cream);
 padding:18px;border-radius:14px;max-width:980px;margin:auto}
.mj h1{font-family:'Noto Kufi Arabic',sans-serif;color:var(--g);font-size:22px;margin:0 0 4px}
.mj .sub{color:#5b6b64;font-size:14px;margin-bottom:14px}
.mj .bar{display:flex;gap:8px;flex-wrap:wrap;align-items:center;position:sticky;top:0;background:var(--cream);padding:8px 0;z-index:2;border-bottom:1px solid #e3d8bd}
.mj .pill{background:#fff;border:1px solid #e3d8bd;border-radius:999px;padding:5px 12px;font-size:13px}
.mj .pill b{color:var(--g)}
.mj button{font-family:inherit;cursor:pointer;border-radius:9px;border:1px solid #d6c9a6;background:#fff;padding:6px 10px;font-size:14px}
.mj button.main{background:var(--g);color:var(--cream);border-color:var(--g);font-weight:700;padding:9px 18px}
.mj button.on{outline:2px solid var(--gold)}
.mj .card{background:#fff;border:1px solid #e8dfc8;border-right:6px solid var(--ok);border-radius:12px;padding:12px 14px;margin:10px 0}
.mj .card.red{border-right-color:var(--red)}
.mj .card.off{opacity:.45}
.mj .card.near{border-right-color:#9aa39f;background:#fbfaf6}
.mj .head{display:flex;gap:10px;flex-wrap:wrap;align-items:center;justify-content:space-between}
.mj .time{font-weight:700;color:var(--g);font-variant-numeric:tabular-nums;unicode-bidi:plaintext}
.mj .where{color:#6a5a2e;font-size:13px}
.mj .why{color:var(--red);font-size:13px}
.mj .txt{font-family:'Scheherazade New','Amiri',serif;font-size:21px;line-height:1.9;margin:8px 0;color:#1b1b1b}
.mj .heard{font-size:12px;color:#8a948f;margin-top:-4px}
.mj .row{display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin-top:6px}
.mj audio{height:32px;max-width:260px}
.mj .lbl{font-size:12px;color:#7b857f}
.mj .sec{margin-top:22px;color:var(--g);font-weight:700;font-family:'Noto Kufi Arabic',sans-serif}
.mj .msg{margin-top:12px;padding:10px;border-radius:10px;background:#e8f1ea;display:none}
.mj .hide{display:none}
"""

JS = r"""
(function(){
const D = window.__MJ;
const st = {};
D.segments.forEach(s => st['s'+s.id] = {keep:true, start:s.start, end:s.end});
D.near.forEach((n,i) => st['n'+(i+1)] = {keep:false, start:Math.max(0,n.t0-0.5), end:n.t1+1.2});
const fmt = t => { t=Math.max(0,t); const m=Math.floor(t/60), s=(t%60); return m+':'+(s<10?'0':'')+s.toFixed(1); };
function paint(){
  let kept=0, off=0;
  for (const k in st){
    const c=document.getElementById('c-'+k); if(!c) continue;
    c.classList.toggle('off', !st[k].keep);
    c.querySelector('.time').textContent = 'من '+fmt(st[k].start)+' لـ '+fmt(st[k].end);
    c.querySelector('.k').classList.toggle('on', st[k].keep);
    c.querySelector('.x').classList.toggle('on', !st[k].keep);
    if (st[k].keep) kept++; else if (k[0]=='s') off++;
  }
  document.getElementById('mj-kept').textContent = kept;
}
window.mjKeep = (k,v) => { st[k].keep=v; paint(); };
window.mjNudge = (k,f,d) => { st[k][f]=Math.max(0, +(st[k][f]+d).toFixed(2)); paint(); };
window.mjRedOnly = b => { document.querySelectorAll('.mj .card.green').forEach(c=>c.classList.toggle('hide', b)); };
window.mjSave = async () => {
  const out = {lesson:D.lesson, settings:D.settings, engine:D.engine, savedAt:new Date().toISOString(),
    segments: D.segments.map(s => ({id:s.id, keep:st['s'+s.id].keep, start:st['s'+s.id].start, end:st['s'+s.id].end, autoStart:s.start, autoEnd:s.end, confidence:s.confidence})),
    added: D.near.map((n,i)=>({k:i+1, ...st['n'+(i+1)], b0:n.b0, b1:n.b1, from:n.from, to:n.to})).filter(x=>x.keep),
    note: document.getElementById('mj-note').value};
  const m = document.getElementById('mj-msg');
  try {
    if (window.google && google.colab && google.colab.kernel) {
      await google.colab.kernel.invokeFunction('majalis.save', [JSON.stringify(out)], {});
      m.textContent = '✓ اتحفظ على الدرايف (decisions.json). تقدر تقفل الصفحة.';
    } else {
      const a=document.createElement('a'); a.href=URL.createObjectURL(new Blob([JSON.stringify(out,null,1)],{type:'application/json'}));
      a.download='decisions.json'; a.click();
      m.textContent = '✓ اتنزّل ملف decisions.json. ارفعه في فولدر الدرس على الدرايف.';
    }
  } catch(e){ m.textContent = '✗ ما اتحفظش: '+e; }
  m.style.display='block';
};
paint();
})();
"""


def _clip(ldir, name):
    f = os.path.join(ldir, 'review_clips', name + '.mp3')
    if not os.path.exists(f):
        return ''
    b64 = base64.b64encode(open(f, 'rb').read()).decode()
    return '<audio controls preload="none" src="data:audio/mpeg;base64,%s"></audio>' % b64


def _t(x):
    m = int(x // 60)
    return '%d:%04.1f' % (m, x - 60 * m)


def _card(key, s, ldir, kind):
    red = s.get('confidence') == 'red'
    cls = 'card ' + ('near' if kind == 'near' else ('red' if red else 'green'))
    why = '، '.join(s.get('reasons') or [])
    if kind == 'near':
        clips = '<span class="lbl">اسمع:</span>' + _clip(ldir, key.replace('n', 'near-'))
        why = 'ممكن تكون قراءة فاتت السستم (قريبة من الشرط ومعدّتهوش). لو هي قراءة، دوس «صح».'
    else:
        sid = s['id']
        clips = ('<span class="lbl">البداية:</span>' + _clip(ldir, 'seg-%d-a' % sid) +
                 '<span class="lbl">النهاية:</span>' + _clip(ldir, 'seg-%d-b' % sid))
    where = html.escape(s.get('from', ''))
    if s.get('to') and s.get('to') != s.get('from'):
        where += ' ← ' + html.escape(s['to'])
    return """
<div class="%s" id="c-%s">
 <div class="head"><span class="time"></span><span class="where">%s</span></div>
 %s
 <div class="txt">%s</div>
 <div class="row">%s</div>
 <div class="row">
  <button class="k" onclick="mjKeep('%s',true)">✔ صح</button>
  <button class="x" onclick="mjKeep('%s',false)">✖ مش قراءة</button>
  <span class="lbl">البداية</span><button onclick="mjNudge('%s','start',-0.5)">أبدري ½ث</button><button onclick="mjNudge('%s','start',0.5)">أتأخر ½ث</button>
  <span class="lbl">النهاية</span><button onclick="mjNudge('%s','end',-0.5)">أبدري ½ث</button><button onclick="mjNudge('%s','end',0.5)">أتأخر ½ث</button>
 </div>
</div>""" % (cls, key, where, ('<div class="why">⚠ %s</div>' % html.escape(why)) if why else '',
             html.escape(s.get('text', '')), clips, key, key, key, key, key, key)


def build_html(ldir, data, card=None):
    card = card or pipeline.read_json(os.path.join(ldir, 'lesson.json'), {})
    segs = data['segments']
    red = sum(1 for s in segs if s['confidence'] == 'red')
    head = """<div class="mj"><style>%s</style>
<h1>مراجعة %s</h1>
<div class="sub">الكتاب هيظهر %d مرة. الأحمر (%d) بس محتاج نظرة: اسمع البداية والنهاية، ولو مش قراءة دوس «مش قراءة».
النص اللي تحت كل مقطع من الكتاب بالحرف، والشاشة هتعرضه هو بس.</div>
<div class="bar"><span class="pill">هيظهر: <b id="mj-kept">%d</b></span><span class="pill">أحمر: <b>%d</b></span>
<label class="pill"><input type="checkbox" onchange="mjRedOnly(this.checked)"> الأحمر بس</label>
<button class="main" onclick="mjSave()">اعتماد وحفظ</button></div>
<div class="msg" id="mj-msg"></div>""" % (CSS, html.escape(card.get('id', data['lesson'])), len(segs), red, len(segs), red)
    body = ''.join(_card('s%d' % s['id'], s, ldir, 'seg') for s in segs)
    near = data.get('near') or []
    if near:
        body += '<div class="sec">حاجات قريبة من القراءة ومظهرتش (%d)</div>' % len(near)
        body += ''.join(_card('n%d' % k, n, ldir, 'near') for k, n in enumerate(near, 1))
    cites = data.get('citations') or []
    if cites:
        body += '<div class="sec">استشهادات من أماكن تانية في الكتاب (معلومة بس، مش هتظهر): %d</div>' % len(cites)
        body += ''.join('<div class="card near"><div class="head"><span class="time">%s</span><span class="where">%s</span></div><div class="txt">%s</div></div>'
                        % (_t(c['t0']), html.escape(c['from']), html.escape(c['text'])) for c in cites)
    foot = """<div class="sec">ملاحظة (اختياري)</div><textarea id="mj-note" style="width:100%%;min-height:60px;font-family:inherit"></textarea>
<div style="margin-top:10px"><button class="main" onclick="mjSave()">اعتماد وحفظ</button></div></div>"""
    mini = {'lesson': data['lesson'], 'settings': data['settings'], 'engine': data['engine'],
            'segments': [{k: s[k] for k in ('id', 'start', 'end', 'confidence')} for s in segs],
            'near': [{k: n[k] for k in ('t0', 't1', 'b0', 'b1', 'from', 'to')} for n in near]}
    script = '<script>window.__MJ=%s;%s</script>' % (json.dumps(mini, ensure_ascii=False), JS)
    return head + body + foot + script


def write_html(ldir, data):
    page = '<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>مراجعة</title></head><body style="margin:0;background:#efe6cf">' + build_html(ldir, data) + '</body></html>'
    with open(os.path.join(ldir, 'review.html'), 'w', encoding='utf-8') as f:
        f.write(page)


def save_decisions(ldir, out):
    """بيتحفظ القرار، ويتحسب تقرير الدقة (القرار = الحقيقة)."""
    pipeline.write_json(os.path.join(ldir, 'decisions.json'), out)
    segs = out['segments']
    removed = [s for s in segs if not s['keep']]
    kept = [s for s in segs if s['keep']]
    moved = [abs(s['start'] - s['autoStart']) for s in kept] + [abs(s['end'] - s['autoEnd']) for s in kept]
    rep = {
        'lesson': out['lesson'], 'settings': out['settings'], 'at': pipeline.now(),
        'auto': len(segs), 'keptAsIs': sum(1 for s in kept if s['start'] == s['autoStart'] and s['end'] == s['autoEnd']),
        'removed': len(removed), 'added': len(out.get('added') or []),
        'redAuto': sum(1 for s in segs if s['confidence'] == 'red'),
        'removedGreen': sum(1 for s in removed if s['confidence'] == 'green'),
        'boundaryMovedAvgSec': round(sum(moved) / len(moved), 2) if moved else 0,
    }
    tp = len(kept)
    rep['precision'] = round(tp / len(segs), 3) if segs else None
    rep['recall'] = round(tp / (tp + rep['added']), 3) if (tp + rep['added']) else None
    pipeline.write_json(os.path.join(ldir, 'report.json'), rep)
    card = pipeline.read_json(os.path.join(ldir, 'lesson.json'), {})
    card['status'] = 'اتراجع'
    card['reviewedAt'] = pipeline.now()
    pipeline.write_json(os.path.join(ldir, 'lesson.json'), card)
    return rep


def show(lid=None):
    """جوه Colab: بيعرض صفحة المراجعة لدرس (أو أول درس محتاج مراجعة)."""
    from IPython.display import HTML, display
    if not lid:
        for x in pipeline.all_lessons():
            c = pipeline.read_json(pipeline.p(pipeline.LESSONS, x, 'lesson.json'), {})
            if c.get('status') == 'محتاج مراجعة':
                lid = x
                break
    if not lid:
        print('مفيش درس محتاج مراجعة دلوقتي.')
        rows = pipeline.all_lessons()
        if not rows:
            print('ومفيش دروس خالص في 01_lessons، يعني الفيديو ما اتاستلمش. بص على رسايل الخطوة 2.')
        for x in rows:
            c = pipeline.read_json(pipeline.p(pipeline.LESSONS, x, 'lesson.json'), {})
            print('  %s: %s %s' % (x, c.get('status'), ('— ' + c['problem']) if c.get('problem') else ''))
        return
    ldir = pipeline.p(pipeline.LESSONS, lid)
    data = pipeline.read_json(os.path.join(ldir, 'segments.json'))
    try:
        from google.colab import output

        def _save(js):
            rep = save_decisions(ldir, json.loads(js))
            print('✓ %s اتحفظ. من %d مقطع: %d اتشالوا، %d اتضافوا، ومتوسط تحريك الحدود %.1f ثانية.' % (
                lid, rep['auto'], rep['removed'], rep['added'], rep['boundaryMovedAvgSec']))
        output.register_callback('majalis.save', _save)
    except ImportError:
        pass
    display(HTML(build_html(ldir, data)))
