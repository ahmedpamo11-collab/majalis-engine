"""خط الشغل: «الوارد» ← فولدر لكل درس ← صوت ← تفريغ ← مطابقة ← مقاطع للمراجعة ← الإخراج.

التفريغ: لو جنب الفيديو ملف ترجمة بنفس الاسم (RYS-012.srt من Subtitle Edit) بنعتمد عليه هو (قرار 62).

كل خطوة بتكتب نتيجتها وجنبها علامة «خلصت». لو Colab فصل، بتشغّل تاني فبيكمّل من مكان ما وقف.
ولا خطوة بتمسح أو تغيّر فيديو المونتير (source.*): بيتنقل من «الوارد» لفولدر الدرس وخلاص.
"""
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import time

from . import VERSION, books, match, segments

ROOT = os.environ.get('MAJALIS_ROOT', '/content/drive/MyDrive/مجالس_نظام')
INBOX, LESSONS, INDEX, LOGS = '00_inbox', '01_lessons', '02_index', '99_logs'
VIDEO_EXT = ('.mp4', '.mov', '.m4v', '.mkv', '.avi', '.mts')
NAME_RE = re.compile(r'^(RYS|TAF)[-_ ]?(\d{1,4})', re.I)

_log_file = None


def p(*a):
    return os.path.join(ROOT, *a)


def say(msg):
    print(msg, flush=True)
    if _log_file:
        with open(_log_file, 'a', encoding='utf-8') as f:
            f.write(msg + '\n')


def read_json(path, default=None):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def write_json(path, obj):
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def now():
    return datetime.datetime.now().strftime('%Y-%m-%d %H:%M')


def setup():
    global _log_file
    for d in (INBOX, LESSONS, INDEX, LOGS):
        os.makedirs(p(d), exist_ok=True)
    _log_file = p(LOGS, 'run-' + datetime.datetime.now().strftime('%Y%m%d-%H%M%S') + '.txt')


# ───────────── الاستلام ─────────────

def lesson_id(fname):
    stem = os.path.splitext(os.path.basename(fname))[0]
    m = NAME_RE.match(stem)
    if m:
        return '%s-%03d' % (m.group(1).upper(), int(m.group(2))), m.group(1).upper()
    safe = re.sub(r'[\\/:*?"<>|]+', '_', stem).strip() or 'lesson'
    return safe, None


def fingerprint(path):
    h = hashlib.sha1()
    size = os.path.getsize(path)
    h.update(str(size).encode())
    with open(path, 'rb') as f:
        h.update(f.read(8 << 20))
        if size > 16 << 20:
            f.seek(-(8 << 20), 2)
            h.update(f.read())
    return h.hexdigest()[:16]


def _hint_folders():
    """لو الفيديو مش في المكان المظبوط: نوري أحمد الفولدرات اللي شبهه عشان نعرف الفرق."""
    base = os.path.dirname(ROOT)
    try:
        names = os.listdir(base)
    except OSError:
        say('   ⚠️ الدرايف مش متوصّل (%s مش موجود).' % base)
        return
    like = [n for n in names if 'مجالس' in n or 'inbox' in n.lower() or 'majalis' in n.lower()]
    if like:
        say('   الفولدرات اللي شبهه في الدرايف: ' + ' | '.join('«%s»' % n for n in like))
    for n in like:
        full = os.path.join(base, n)
        if os.path.isdir(full) and full != ROOT:
            say('   ⚠️ فيه فولدر اسمه «%s» مختلف عن «%s» (ممكن مسافة أو حرف زيادة).' % (n, os.path.basename(ROOT)))
    vids = []
    for dirpath, _, files in os.walk(ROOT):
        vids += [os.path.relpath(os.path.join(dirpath, f), ROOT) for f in files if f.lower().endswith(VIDEO_EXT)]
    if vids:
        say('   فيديوهات لقيتها جوه «%s» بس مش في 00_inbox: %s' % (os.path.basename(ROOT), ' | '.join(vids[:10])))


def receive():
    found = []
    for dirpath, _, files in os.walk(p(INBOX)):
        for f in sorted(files):
            if f.lower().endswith(VIDEO_EXT) and not f.startswith('.'):
                found.append(os.path.join(dirpath, f))
    subs = {}
    for dirpath, _, files in os.walk(p(INBOX)):
        for f in files:
            if f.lower().endswith('.srt') and not f.startswith('.'):
                subs[os.path.splitext(f)[0]] = os.path.join(dirpath, f)
    if not found and not subs:
        say('«00_inbox» فاضي. (المكان اللي بدوّر فيه: %s)' % p(INBOX))
        _hint_folders()
    got = []
    for src in found:
        f = os.path.basename(src)
        s1 = os.path.getsize(src)
        time.sleep(2)
        if os.path.getsize(src) != s1:
            say('⏳ %s لسه بيترفع، هيتاخد المرة الجاية' % f)
            continue
        lid, book = lesson_id(f)
        ldir = p(LESSONS, lid)
        fp = fingerprint(src)
        card = read_json(os.path.join(ldir, 'lesson.json'))
        if card and card.get('fingerprint') == fp:
            say('↺ %s موجود قبل كده (%s)، اتساب في «الوارد» زي ما هو' % (f, lid))
            continue
        if card:
            lid = lid + '_' + datetime.datetime.now().strftime('%Y%m%d%H%M')
            ldir = p(LESSONS, lid)
            say('⚠️ فيه درس بنفس الاسم وفيديو مختلف، فالجديد اتحط باسم %s' % lid)
        os.makedirs(os.path.join(ldir, 'work'), exist_ok=True)
        dst = os.path.join(ldir, 'source' + os.path.splitext(f)[1].lower())
        shutil.move(src, dst)          # نقل بس، الفيديو نفسه ما بيتغيّرش
        sub = subs.pop(os.path.splitext(f)[0], None)
        if sub:
            _put_srt(sub, ldir)
        write_json(os.path.join(ldir, 'lesson.json'), {
            'id': lid, 'book': book or 'RYS', 'bookGuessed': book is None,
            'sourceName': f, 'source': os.path.basename(dst), 'bytes': os.path.getsize(dst),
            'fingerprint': fp, 'received': now(), 'status': 'وصل', 'engine': VERSION,
        })
        say('📥 %s ← %s%s' % (f, lid, ' (ومعاه ملف الترجمة)' if os.path.exists(os.path.join(ldir, 'source.srt')) else ''))
        got.append(lid)
    # ملف ترجمة جه لوحده لدرس موجود قبل كده
    for base, sub in subs.items():
        lid = next((x for x in all_lessons()
                    if os.path.splitext(read_json(p(LESSONS, x, 'lesson.json'), {}).get('sourceName', ''))[0] == base), None)
        if lid:
            _put_srt(sub, p(LESSONS, lid))
            c = read_json(p(LESSONS, lid, 'lesson.json'), {})
            if c.get('status') in ('اتراجع', 'اتخرج'):
                c['status'] = 'محتاج مراجعة'
                write_json(p(LESSONS, lid, 'lesson.json'), c)
            say('📥 ملف الترجمة %s ← %s' % (os.path.basename(sub), lid))
        elif not any(os.path.splitext(os.path.basename(v))[0] == base for v in found):
            say('⚠️ ملف الترجمة %s مالوش فيديو بنفس الاسم، اتساب في «الوارد».' % os.path.basename(sub))
    return got


def _put_srt(sub, ldir):
    """ملف الترجمة بيتنقل لفولدر الدرس باسم source.srt. لو فيه واحد قديم، بيتحفظ باسم تاني (مفيش مسح)."""
    dst = os.path.join(ldir, 'source.srt')
    if os.path.exists(dst):
        os.replace(dst, os.path.join(ldir, 'source.%s.srt' % datetime.datetime.now().strftime('%Y%m%d%H%M%S')))
    shutil.move(sub, dst)


# ───────────── خطوات الدرس ─────────────

def _done(ldir, step):
    return read_json(os.path.join(ldir, 'work', 'done.' + step + '.json'))


def _mark(ldir, step, **info):
    info.update({'at': now(), 'engine': VERSION})
    write_json(os.path.join(ldir, 'work', 'done.' + step + '.json'), info)


def _ff(args):
    r = subprocess.run(args, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or '')[-800:])


def duration_of(path):
    r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path],
                       capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def step_audio(ldir, card):
    wav = os.path.join(ldir, 'work', 'audio.wav')
    if _done(ldir, 'audio') and os.path.exists(wav):
        return wav
    say('   … طلّعت الصوت')
    src = os.path.join(ldir, card['source'])
    _ff(['ffmpeg', '-y', '-v', 'error', '-i', src, '-vn', '-ac', '1', '-ar', '16000', '-c:a', 'pcm_s16le', wav + '.tmp.wav'])
    os.replace(wav + '.tmp.wav', wav)
    card['durationSec'] = round(duration_of(src), 1)
    _mark(ldir, 'audio', duration=card['durationSec'])
    return wav


ENGINE = os.environ.get('MAJALIS_ENGINE', 'auto')   # auto | free | paid


def step_asr(ldir, wav):
    """التفريغ: المجاني (A) لو فيه كارت شاشة، والمدفوع (E) لو مفيش كارت وفيه مفتاح، أو لو أحمد اختار."""
    sub = os.path.join(ldir, 'source.srt')
    if os.path.exists(sub):
        from . import srt
        h = hashlib.sha1(open(sub, 'rb').read()).hexdigest()[:10]
        words = srt.words(srt.read(sub))
        if words:
            if not _done(ldir, 'srt-' + h):
                _mark(ldir, 'srt-' + h, words=len(words))
                say('   ✓ التفريغ من ملف الترجمة (%d كلمة)' % len(words))
            return {'engine': 'srt-' + h, 'words': words, 'duration': words[-1]['e']}
        say('   ⚠️ ملف الترجمة فاضي أو مش مفهوم، فهفرّغ بالمحرك')
    from . import asr, asr_cloud
    have = [(n, read_json(os.path.join(ldir, 'work', 'asr_%s.json' % n))) for n in ('A', 'E')
            if _done(ldir, 'asr_' + n) and os.path.exists(os.path.join(ldir, 'work', 'asr_%s.json' % n))]
    if ENGINE == 'paid':
        want = 'E'
    elif ENGINE == 'free':
        want = 'A'
    elif have:
        return have[-1][1]                         # اتفرّغ قبل كده بأي محرك: نستخدمه
    elif asr.has_gpu():
        want = 'A'
    elif asr_cloud.api_key():
        say('   ⓘ مفيش كارت شاشة، فهفرّغ بـ ElevenLabs (المدفوع).')
        want = 'E'
    else:
        raise RuntimeError('مفيش كارت شاشة في الجلسة دي، ومفيش مفتاح ElevenLabs. '
                           'يا إما T4 GPU من Change runtime type، يا إما حط المفتاح في Secrets.')
    for n, r in have:
        if n == want:
            return r
    out = os.path.join(ldir, 'work', 'asr_%s.json' % want)
    if want == 'A':
        say('   … بفرّغ الكلام بالمجاني (ممكن ياخد من 5 لـ 15 دقيقة)')
        res = asr.transcribe(wav, out, log=say)
    else:
        res = asr_cloud.transcribe(wav, out, log=say)
    _mark(ldir, 'asr_' + want, engine=res['engine'], seconds=res['seconds'], words=len(res['words']))
    say('   ✓ التفريغ خلص في %d دقيقة (%d كلمة، %s)' % (res['seconds'] // 60, len(res['words']), res['engine']))
    return res


def step_match(ldir, card, asr_res):
    out = os.path.join(ldir, 'segments.json')
    key = 'match-' + match.SETTINGS_VERSION + '-' + asr_res.get('engine', '?').replace(':', '_')
    if _done(ldir, key) and os.path.exists(out):
        return read_json(out)
    book = books.get(card['book'])
    res = match.analyse(asr_res['words'], book)
    dur = card.get('durationSec') or asr_res.get('duration') or 0
    segs = segments.build(res['reads'], dur)
    busy = [(r['t0'], r['t1']) for r in res['reads'] + res['repeats'] + res['others']]
    quran = match.quran_citations(asr_res['words'], books.quran(), busy) if card['book'] != 'TAF' else []
    data = {
        'lesson': card['id'], 'book': card['book'], 'engine': VERSION, 'settings': match.SETTINGS_VERSION,
        'asr': asr_res.get('engine'),
        'durationSec': dur, 'segments': segs,
        'repeats': res['repeats'], 'citations': res['others'], 'quran': quran, 'near': res['near'],
        'stats': {'asrWords': res['asr_words'], 'candidates': res['candidates'],
                  'segments': len(segs), 'red': sum(1 for s in segs if s['confidence'] == 'red')},
    }
    if segs:
        data['startsAt'] = segs[0]['from']
        data['endsAt'] = segs[-1]['to']
    write_json(out, data)
    _mark(ldir, key, segments=len(segs))
    return data


def step_clips(ldir, card, data):
    cdir = os.path.join(ldir, 'review_clips')
    key = 'clips-' + match.SETTINGS_VERSION + '-' + (data.get('asr') or '?').replace(':', '_')
    if _done(ldir, key) and os.path.isdir(cdir):
        return
    os.makedirs(cdir, exist_ok=True)
    wav = os.path.join(ldir, 'work', 'audio.wav')
    jobs = []
    for s in data['segments']:
        jobs.append(('seg-%d-a' % s['id'], s['start'] - 3, 10))
        jobs.append(('seg-%d-b' % s['id'], s['end'] - 7, 10))
    for k, n in enumerate(data['near'], 1):
        jobs.append(('near-%d' % k, n['t0'] - 3, min(14, n['t1'] - n['t0'] + 6)))
    for f in os.listdir(cdir):                     # مقاطع قديمة من مطابقة قبل كده (حاجة بتتعمل تاني، مش أصول)
        if f.endswith('.mp3'):
            os.remove(os.path.join(cdir, f))
    for name, t, d in jobs:
        _ff(['ffmpeg', '-y', '-v', 'error', '-ss', '%.2f' % max(0, t), '-t', '%.2f' % d, '-i', wav,
             '-ac', '1', '-b:a', '48k', os.path.join(cdir, name + '.mp3')])
    _mark(ldir, key, clips=len(jobs))


def process(lid):
    ldir = p(LESSONS, lid)
    card = read_json(os.path.join(ldir, 'lesson.json'))
    if not card:
        return
    say('— %s' % lid)
    if card['book'] != 'RYS':
        say('   ⚠️ كتاب %s لسه مش متجهّز في السستم (التفسير في مرحلة 6)، فاتساب.' % card['book'])
        return
    try:
        wav = step_audio(ldir, card)
        asr_res = step_asr(ldir, wav)
        data = step_match(ldir, card, asr_res)
        step_clips(ldir, card, data)
        from . import review
        review.write_html(ldir, data)
        if card.get('status') in ('وصل', 'بيتفرّغ', None):
            card['status'] = 'محتاج مراجعة'
        card['segments'] = data['stats']['segments']
        card['red'] = data['stats']['red']
        card['startsAt'] = data.get('startsAt')
        card['endsAt'] = data.get('endsAt')
        write_json(os.path.join(ldir, 'lesson.json'), card)
        say('   ✓ %d مرة الكتاب هيظهر، منهم %d محتاجين نظرة (أحمر). من %s لـ %s' % (
            data['stats']['segments'], data['stats']['red'], data.get('startsAt', '—'), data.get('endsAt', '—')))
    except Exception as e:
        card['status'] = 'فيه مشكلة'
        card['problem'] = str(e)[-500:]
        write_json(os.path.join(ldir, 'lesson.json'), card)
        say('   ✗ %s: %s' % (lid, str(e)[-300:]))


def all_lessons():
    if not os.path.isdir(p(LESSONS)):
        return []
    return sorted(d for d in os.listdir(p(LESSONS)) if os.path.exists(p(LESSONS, d, 'lesson.json')))


def rebuild_index():
    rows = []
    for lid in all_lessons():
        c = read_json(p(LESSONS, lid, 'lesson.json'), {})
        rows.append({k: c.get(k) for k in ('id', 'book', 'status', 'received', 'durationSec', 'segments', 'red', 'startsAt', 'endsAt')})
    write_json(p(INDEX, 'lessons.json'), {'updatedAt': now(), 'lessons': rows})


def run(only=None):
    setup()
    say('==== مجالس — %s — %s ====' % (VERSION, now()))
    receive()
    for lid in ([only] if only else all_lessons()):
        c = read_json(p(LESSONS, lid, 'lesson.json'), {})
        if c.get('status') in ('اتراجع', 'اتخرج', 'اترفع'):
            continue
        process(lid)
    rebuild_index()
    say('✓ خلص.')


# ───────────── الإخراج ─────────────

def _apply_decisions(ldir, data, book):
    """قرارات المراجعة (لو موجودة): المقاطع اللي اتشالت تتشال، والحدود اللي اتعدلت تتعدل، واللي اتزوّد يتزوّد."""
    dec = read_json(os.path.join(ldir, 'decisions.json'))
    segs = [dict(s) for s in data['segments']]
    if not dec or dec.get('settings') != data.get('settings'):
        return segs, False
    by = {d['id']: d for d in dec.get('segments', [])}
    out = []
    for s in segs:
        d = by.get(s['id'])
        if d and not d['keep']:
            continue
        if d:
            s['start'], s['end'] = d['start'], d['end']
        out.append(s)
    for a in dec.get('added') or []:
        out.append({'id': 1000 + a['k'], 'start': a['start'], 'end': a['end'], 'confidence': 'green',
                    'parts': [{'words': [[a['start'], a['end'], a['b0']], [a['start'], a['end'], a['b1']]]}]})
    return sorted(out, key=lambda s: s['start']), True


def render(lid=None, video=True, preview_minutes=None):
    """الفيديو النهائي + ملف Premiere + فصول يوتيوب، في فولدر out جوه الدرس. فيديو المونتير مايتلمسش."""
    from .render import compose, plan as P, premiere, shots
    setup()
    if not lid:
        ready = [x for x in all_lessons() if read_json(p(LESSONS, x, 'segments.json'))]
        reviewed = [x for x in ready if read_json(p(LESSONS, x, 'lesson.json'), {}).get('status') == 'اتراجع']
        lid = (reviewed or ready or [None])[-1]
    if not lid:
        say('مفيش درس جاهز للإخراج.')
        return
    ldir = p(LESSONS, lid)
    card = read_json(os.path.join(ldir, 'lesson.json'), {})
    data = read_json(os.path.join(ldir, 'segments.json'))
    book = books.get(card['book'])
    segs, reviewed = _apply_decisions(ldir, data, book)
    say('— إخراج %s (%s)' % (lid, 'بعد المراجعة' if reviewed else 'من غير مراجعة'))
    dur = data.get('durationSec') or card.get('durationSec') or 0
    pl = P.build(book, {'others': data.get('citations'), 'quran': data.get('quran')}, segs, dur, lid)
    odir = os.path.join(ldir, 'out')
    gdir = os.path.join(odir, 'graphics')
    first = book.paras[pl['book_scenes'][0]['views'][0]['para']] if pl['book_scenes'] else {}
    meta = {'book': book.title, 'series': 'شرح ' + book.title, 'topic': first.get('kitabTitle', '')}
    sh = shots.Shooter()
    try:
        n = compose.make_assets(book, pl, gdir, sh, meta)
    finally:
        sh.close()
    say('   ✓ الصور (%d جديدة)' % n)
    write_json(os.path.join(odir, 'plan.json'), pl)
    with open(os.path.join(odir, 'chapters.txt'), 'w', encoding='utf-8') as f:
        f.write(P.chapters_text(pl) + '\n')
    premiere.write_xml(pl, gdir, os.path.join(odir, lid + '_premiere.xml'), card['source'], dur, lid)
    say('   ✓ ملف Premiere وفصول يوتيوب')
    if video:
        src = os.path.join(ldir, card['source'])
        t1 = preview_minutes * 60 if preview_minutes else None
        name = lid + ('_preview.mp4' if preview_minutes else '_final.mp4')
        say('   … بطلّع الفيديو (بياخد وقت قريب من طول الدرس)')
        compose.render_video(src, pl, gdir, os.path.join(odir, name), 0, t1,
                             progress=lambda t: say('     %d:%02d' % divmod(int(t), 60)))
        card['status'] = 'اتخرج'
        card['final'] = os.path.join('out', name)
        write_json(os.path.join(ldir, 'lesson.json'), card)
        say('   ✓ %s' % name)
    return odir
