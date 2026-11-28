---
name: majalis-maintainer
description: Use before changing anything in the majalis-engine repo (matching, segments, pipeline, review page, data). Holds the project rules and the safe way to change and test.
---

# صيانة محرك «مجالس»

## قبل ما تبدأ
1. اقرا `CLAUDE.md` (القواعد اللي ماتتكسرش).
2. افهم التغيير المطلوب واشرحه لأحمد بالعامية في سطرين قبل التنفيذ لو هيغيّر شكل الشاشة أو قرار.

## أثناء التغيير
- نصوص `data/` ماتتلمسش إلا لتصليح غلطة اتأكدنا منها من الشاملة نفسها (اكتب المرجع في رسالة الـ commit).
- أي رقم في `match.py` أو `segments.py` = تغيير في سلوك الشاشة. اتأكد إن `SETTINGS_VERSION` اتغيّر (بيتغيّر لوحده لو الرقم في القايمة).
- خطوة جديدة في `pipeline.py` = علامة `done.<خطوة>.json` + تتعاد بس لو مدخلاتها اتغيّرت.
- مفيش `rm` ولا `shutil.rmtree` على أي حاجة جوه `01_lessons` غير `work/` و`review_clips/` (حاجات بتتعمل تاني).

## الاختبار (لازم قبل أي push)
```
python -m tests.test_match
python -m tests.test_pipeline /tmp/mj
```
ولو التغيير في المطابقة: شغّله على الدروس المرجعية اللي فيها `decisions.json` وقارن `report.json` (الدقة ونسبة الأحمر) قبل وبعد. لو أي رقم بقى أوحش، ماتعتمدش.

## بعد التغيير
- رسالة commit واضحة بالإنجليزي.
- حدّث «الحالة» في `CLAUDE.md` لو مرحلة خلصت، وقول لأحمد يحدّث ملف المواصفات في البروجكت.
