"""
Mobil testleri için sunucu ders fikstürü üretir: mobile/test/fixtures/server_lesson.json

Mobil uygulama dersleri sunucu puanlamasıyla çalıştırır (/api/path/lesson/start|answer|finish).
Testler sunucunun GERÇEKTE gönderdiği alıştırma biçimiyle çalışsın diye fikstür, sunucunun kendi
kodundan (backend/lesson_exercises.py) üretilir. Sunucu biçimi değişirse bu betik yeniden çalıştırılır:
    python scripts/make_mobile_lesson_fixture.py
"""
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

import lesson_exercises  # noqa: E402
from lesson_path import LessonPath  # noqa: E402

NODE = "a1-03"

lp = LessonPath.load(ROOT / "data" / "lessons.json")
topic = lp.topics[NODE]
bundle = {"kind": "topic", "id": NODE, "level": topic["_level"], "title_tr": topic["title_tr"],
          "unit_title": "Ünite", "topics": [lp.public_topic(topic)]}
exercises = lesson_exercises.build_exercises(bundle, tts=True, rnd=random.Random(3))


def correct_chosen(ex):
    t = ex["type"]
    if t == "quiz":
        return ex["answer"]
    if t == "order":
        kalan = list(ex["tokens"])
        ids = []
        for w in ex["answer"].split():
            tok = next(k for k in kalan if k["w"] == w)
            kalan.remove(tok)
            ids.append(tok["id"])
        return ids
    if t == "match":
        return 0
    return ex["answer"]


cases = []
for ex in exercises:
    chosen = correct_chosen(ex)
    ok = lesson_exercises.grade(ex, chosen)
    assert ok["is_correct"], ex
    wrong = lesson_exercises.grade(ex, {"quiz": -1, "order": [], "match": 99}.get(ex["type"], ""))
    assert not wrong["is_correct"], ex
    cases.append({"key": ex["key"], "type": ex["type"], "correct_chosen": chosen,
                  "graded_correct": ok, "graded_wrong": wrong})

out = {
    "node_id": NODE,
    "bundle": bundle,
    "start": {"session_id": "0123abcd-0000-4000-8000-0123456789ab", "node_id": NODE,
              "total": len(exercises),
              "exercises": [lesson_exercises.public_exercise(e) for e in exercises]},
    "cases": cases,
}
dest = ROOT / "mobile" / "test" / "fixtures" / "server_lesson.json"
dest.parent.mkdir(parents=True, exist_ok=True)
dest.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"{dest} ({len(exercises)} alıştırma: {sorted({e['type'] for e in exercises})})")
