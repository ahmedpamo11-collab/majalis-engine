"""التفريغ المدفوع (ElevenLabs Scribe): مش محتاج كارت شاشة، وبالاستهلاك (حوالي 0.20 دولار للساعة).

المفتاح بيتحط في Colab Secrets باسم ELEVENLABS_API_KEY، وعمره ما يتكتب في الكود ولا في الشات.
"""
import json
import math
import os
import subprocess
import time

ENGINE_E = 'elevenlabs:scribe'
URL = 'https://api.elevenlabs.io/v1/speech-to-text'
MODELS = ('scribe_v3', 'scribe_v2')


def api_key():
    try:
        from google.colab import userdata
        k = userdata.get('ELEVENLABS_API_KEY')
        if k:
            return k.strip()
    except Exception:
        pass
    return (os.environ.get('ELEVENLABS_API_KEY') or '').strip() or None


def transcribe(wav, out_json, log=print):
    import requests
    key = api_key()
    if not key:
        raise RuntimeError('مفتاح ElevenLabs مش موجود في Colab Secrets (ELEVENLABS_API_KEY).')
    mp3 = wav[:-4] + '.upload.mp3'
    if not os.path.exists(mp3):
        r = subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', wav, '-ac', '1', '-ar', '16000', '-b:a', '64k', mp3],
                           capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError(r.stderr[-500:])
    log('   … بابعت الصوت لـ ElevenLabs (%.0f ميجا)' % (os.path.getsize(mp3) / 1e6))
    t0 = time.time()
    res, used, last_err = None, None, ''
    for model in MODELS:
        with open(mp3, 'rb') as f:
            resp = requests.post(URL, headers={'xi-api-key': key}, timeout=3600,
                                 data={'model_id': model, 'language_code': 'ar', 'timestamps_granularity': 'word',
                                       'tag_audio_events': 'false', 'diarize': 'false'},
                                 files={'file': ('audio.mp3', f, 'audio/mpeg')})
        if resp.status_code == 200:
            res, used = resp.json(), model
            break
        last_err = '%s %s' % (resp.status_code, resp.text[:300])
        if resp.status_code in (401, 402, 403):
            break                                    # مفتاح غلط أو رصيد خلص: مفيش داعي نجرّب موديل تاني
    if res is None:
        hint = ''
        if last_err.startswith('401'):
            hint = ' (المفتاح غلط أو اتلغى)'
        elif last_err.startswith(('402', '403')) or 'quota' in last_err.lower() or 'credit' in last_err.lower():
            hint = ' (الرصيد خلص أو الحساب محتاج شحن)'
        raise RuntimeError('ElevenLabs رفض الطلب%s: %s' % (hint, last_err))
    words = []
    for w in res.get('words') or []:
        if w.get('type', 'word') != 'word':
            continue
        t = (w.get('text') or '').strip()
        if not t:
            continue
        lp = w.get('logprob')
        words.append({'w': t, 's': round(float(w['start']), 2), 'e': round(float(w['end']), 2),
                      'p': round(math.exp(lp), 3) if isinstance(lp, (int, float)) else 1.0})
    dur = words[-1]['e'] if words else 0
    out = {'engine': ENGINE_E, 'model': used, 'gpu': False, 'duration': dur, 'seconds': round(time.time() - t0, 1),
           'words': words, 'text': res.get('text', '')}
    tmp = out_json + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False)
    os.replace(tmp, out_json)
    return out
