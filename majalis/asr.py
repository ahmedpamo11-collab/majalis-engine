"""التفريغ: صوت ← كلمات، وكل كلمة بوقتها.

المحرك A (مجاني): faster-whisper large-v3 على كارت Colab.
إعدادات ضد «التأليف» (الهلوسة): كاشف الكلام VAD بيشيل السكوت، ومن غير اعتماد على الجملة اللي قبلها.
"""
import json
import os
import time

ENGINE_A = 'faster-whisper:large-v3:batched'


def has_gpu():
    try:
        import ctranslate2
        return ctranslate2.get_cuda_device_count() > 0
    except Exception:
        return False


def load_wav(path):
    """بنقرا الصوت بنفسنا (16k، قناة واحدة) بدل ما faster-whisper يفتحه بمكتبة av،
    لأن نسخ av الجديدة اتغيّرت وبتوقّعه (خطأ metadata_errors)."""
    import wave
    import numpy as np
    with wave.open(path, 'rb') as w:
        if w.getframerate() != 16000 or w.getnchannels() != 1 or w.getsampwidth() != 2:
            raise RuntimeError('الصوت لازم يبقى 16000 وقناة واحدة (audio.wav من خطوة الصوت)')
        data = w.readframes(w.getnframes())
    return np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768.0


def transcribe(wav, out_json, log=print, model_name='large-v3'):
    from faster_whisper import WhisperModel
    gpu = has_gpu()
    if not gpu:
        log('⚠️ مفيش كارت شاشة (GPU) في الجلسة دي، فالتفريغ هيبقى بطيء جداً.')
        log('   الأحسن: Runtime ← Change runtime type ← T4 GPU، وبعدين شغّل تاني.')
    model = WhisperModel(model_name, device='cuda' if gpu else 'cpu',
                         compute_type='float16' if gpu else 'int8')
    t0 = time.time()
    audio = load_wav(wav)
    log('   … الصوت %d دقيقة، والتفريغ بدأ (هيكتب سطر كل دقيقتين من الدرس)' % (len(audio) / 16000 // 60))
    if gpu:
        # على الكارت: بنفرّغ كذا حتة مع بعض (أسرع 3–4 مرات)، وكل حتة لوحدها فمفيش «تأليف» بيتنقل من حتة للتانية
        from faster_whisper import BatchedInferencePipeline
        segs, info = BatchedInferencePipeline(model=model).transcribe(
            audio, language='ar', task='transcribe', batch_size=16,
            beam_size=5, word_timestamps=True, vad_filter=True,
            no_speech_threshold=0.6, compression_ratio_threshold=2.4,
        )
    else:
        segs, info = model.transcribe(
            audio, language='ar', task='transcribe',
            beam_size=5, word_timestamps=True,
            vad_filter=True, vad_parameters={'min_silence_duration_ms': 500},
            condition_on_previous_text=False,
            no_speech_threshold=0.6, compression_ratio_threshold=2.4,
            temperature=[0.0, 0.2, 0.4],
        )
    words, lines = [], []
    last_print = 0
    for s in segs:
        lines.append({'s': round(s.start, 2), 'e': round(s.end, 2), 'text': s.text.strip()})
        for w in (s.words or []):
            t = w.word.strip()
            if t:
                words.append({'w': t, 's': round(w.start, 2), 'e': round(w.end, 2), 'p': round(w.probability, 3)})
        if s.end - last_print > 120:
            last_print = s.end
            log('   … %d دقيقة من %d (بقالي %d دقيقة)' % (s.end // 60, info.duration // 60, (time.time() - t0) // 60))
    res = {'engine': ENGINE_A, 'model': model_name, 'gpu': gpu, 'duration': info.duration,
           'seconds': round(time.time() - t0, 1), 'words': words, 'lines': lines}
    tmp = out_json + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False)
    os.replace(tmp, out_json)
    return res
