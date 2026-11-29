"""Konu Yolu alıştırmalarının SUNUCU tarafında üretilmesi ve puanlanması.

Neden sunucuda: alıştırmalar eskiden yalnızca tarayıcıda üretiliyordu
(static/js/path.js buildExercises). Çeldiriciler rastgele örneklendiği, kelimeler
karıştırıldığı ve diyalog satırı rastgele seçildiği için sunucu hiç görmediği bir
alıştırmayı puanlayamıyordu; sonuç olarak `/api/path/result` istemcinin bildirdiği
doğru sayısını sorgusuz kabul ediyordu.

Bu modül path.js'teki üreticilerin birebir karşılığıdır: üretilen sözlükler AYNI
alanları taşır, böylece istemcideki çizim kodu değişmeden çalışır. Tek fark, dışarı
verilen kopyada cevap alanlarının bulunmamasıdır.

Mobil 2.3.1 kendi üreticisini (lesson_engine.dart) kullanmaya devam eder ve eski
`correct/total` yolundan sonuç gönderir; bu modül onu etkilemez.
"""

from __future__ import annotations

import random
import re
import unicodedata
from typing import Any, Dict, List, Optional

# Cevap alanları: dışarı verilen kopyada bulunmaz.
ANSWER_FIELDS = ("answer", "explain", "full")

_NOKTALAMA_RE = re.compile(r"[.,!?;:\"]")
_BOSLUK_RE = re.compile(r"\s+")
_ARTIKEL_RE = re.compile(r"^(to|a|an|the) ")


def normalize(s: Any) -> str:
    """path.js:570'teki `norm` ile aynı kurallar."""
    out = unicodedata.normalize("NFKC", str(s or "")).lower()
    out = out.replace("’", "'").replace("‘", "'")
    out = _NOKTALAMA_RE.sub("", out)
    return _BOSLUK_RE.sub(" ", out).strip()


def strip_article(s: str) -> str:
    """path.js:571'deki `stripArticle` ile aynı."""
    return _ARTIKEL_RE.sub("", s)


def levenshtein(a: str, b: str) -> int:
    """path.js:572'deki `lev` ile aynı: uzunluk farkı 1'den büyükse erken 2 döner."""
    m, n = len(a), len(b)
    if abs(m - n) > 1:
        return 2
    onceki = list(range(n + 1))
    for i in range(1, m + 1):
        simdiki = [i] + [0] * n
        for j in range(1, n + 1):
            simdiki[j] = min(onceki[j] + 1, simdiki[j - 1] + 1,
                             onceki[j - 1] + (0 if a[i - 1] == b[j - 1] else 1))
        onceki = simdiki
    return onceki[n]


# --------------------------------------------------------------- üreticiler

def _sample(rnd: random.Random, pool: List[Any], k: int) -> List[Any]:
    if k >= len(pool):
        secim = list(pool)
        rnd.shuffle(secim)
        return secim
    return rnd.sample(pool, k)


def _shuffle(rnd: random.Random, items: List[Any]) -> List[Any]:
    out = list(items)
    rnd.shuffle(out)
    return out


def vocab_choice(rnd, item, pool, direction):
    others = _sample(rnd, [v for v in pool if v.get("en") != item.get("en")], 3)
    if direction == "en-tr":
        return {"type": "choice", "prompt": "Bu kelimenin anlamı ne?",
                "display": item["en"], "speak": item["en"],
                "options": _shuffle(rnd, [item["tr"]] + [o["tr"] for o in others]),
                "answer": item["tr"]}
    return {"type": "choice", "prompt": "Bunun İngilizcesi hangisi?",
            "display": item["tr"],
            "options": _shuffle(rnd, [item["en"]] + [o["en"] for o in others]),
            "answer": item["en"], "speakAnswer": True}


def listen_ex(rnd, item, pool):
    others = _sample(rnd, [v for v in pool if v.get("en") != item.get("en")], 3)
    return {"type": "listen", "prompt": "Duyduğun kelimeyi seç", "speak": item["en"],
            "options": _shuffle(rnd, [item["en"]] + [o["en"] for o in others]),
            "answer": item["en"]}


def match_ex(items):
    # Eşleştirmede gizli cevap yok: çiftler zaten ekranda. Puanlama istemcinin
    # bildirdiği ıskalama sayısına dayanır (bkz. grade_match).
    return {"type": "match", "prompt": "Eşleri bul",
            "pairs": [{"en": v["en"], "tr": v["tr"]} for v in items]}


def order_ex(rnd, phrase, vocab_pool, level):
    words = phrase["en"].strip().split()
    extra: List[str] = []
    if not (level or "").upper().startswith("A"):
        lower = [w.lower().strip(".,!?") for w in words]
        aday = [v for v in vocab_pool if " " not in v.get("en", "") and v["en"].lower() not in lower]
        extra = [v["en"] for v in _sample(rnd, aday, 2)]
    tokens = [{"id": i, "w": w} for i, w in enumerate(_shuffle(rnd, words + extra))]
    return {"type": "order", "prompt": "Cümleyi İngilizce kur", "display": phrase["tr"],
            "tokens": tokens, "answer": " ".join(words), "speak": phrase["en"]}


def quiz_ex(rnd, q):
    secenekler = _shuffle(rnd, [{"t": o, "i": i} for i, o in enumerate(q["options"])])
    return {"type": "quiz", "prompt": "Boşluğu doldur", "q": q["q"], "options": secenekler,
            "answer": q["answer"], "explain": q.get("explain_tr", ""),
            "full": q["q"].replace("___", q["options"][q["answer"]])}


def phrase_choice(rnd, phrase, phrases):
    others = _sample(rnd, [p for p in phrases if p.get("en") != phrase.get("en")], 3)
    return {"type": "choice", "prompt": "Bu cümle ne anlama geliyor?",
            "display": phrase["en"], "speak": phrase["en"], "long": True,
            "options": _shuffle(rnd, [phrase["tr"]] + [o["tr"] for o in others]),
            "answer": phrase["tr"]}


def type_ex(item):
    return {"type": "type", "prompt": "İngilizcesini yaz", "display": item["tr"],
            "answer": item["en"], "speak": item["en"]}


def dialogue_ex(rnd, dialogue, other_replies):
    if not isinstance(dialogue, list) or len(dialogue) < 2:
        return None
    b_idx = [i for i, l in enumerate(dialogue) if l.get("who") == "B" and i > 0]
    if not b_idx:
        return None
    i = b_idx[rnd.randrange(len(b_idx))]
    answer = dialogue[i]["en"]
    havuz = [t for t in dict.fromkeys(other_replies) if t and t != answer]
    options = _shuffle(rnd, [answer] + _sample(rnd, havuz, 3))
    if len(options) < 3:
        return None
    return {"type": "dialogue", "prompt": "Konuşmayı tamamla",
            "context": dialogue[max(0, i - 3):i],
            "options": options, "answer": answer, "speak": answer,
            "tr": dialogue[i].get("tr", "")}


def build_exercises(bundle: Dict[str, Any], tts: bool = True,
                    rnd: Optional[random.Random] = None) -> List[Dict[str, Any]]:
    """path.js:286 buildExercises'in birebir karşılığı."""
    rnd = rnd or random.Random()
    topics = bundle.get("topics") or []
    level = bundle.get("level") or ""
    vocab = [v for t in topics for v in (t.get("vocab") or [])]
    phrases = [p for t in topics for p in (t.get("phrases") or [])]
    quiz = [q for t in topics for q in (t.get("quiz") or [])]
    dialogues = [d for d in ((t.get("speaking") or {}).get("dialogue") or [] for t in topics) if d]
    replies = [l["en"] for d in dialogues for l in d if l.get("who") == "B"]
    reply_pool = replies if len(replies) >= 4 else replies + [p["en"] for p in phrases]

    ex: List[Optional[Dict[str, Any]]] = []
    tek_konu = len(topics) == 1 or len(vocab) < 11 or len(quiz) < 5
    if tek_konu:
        if len(vocab) < 6 or len(phrases) < 3 or len(quiz) < 4:
            return []
        v, ph, qz = _shuffle(rnd, vocab), _shuffle(rnd, phrases), _shuffle(rnd, quiz)
        ex += [vocab_choice(rnd, v[0], vocab, "en-tr"), vocab_choice(rnd, v[1], vocab, "en-tr"),
               vocab_choice(rnd, v[2], vocab, "tr-en")]
        ex.append(match_ex(v[3:8]))
        ex.append(listen_ex(rnd, v[4], vocab) if tts else vocab_choice(rnd, v[4], vocab, "en-tr"))
        ex += [order_ex(rnd, ph[0], vocab, level), quiz_ex(rnd, qz[0]), quiz_ex(rnd, qz[1])]
        ex += [phrase_choice(rnd, ph[1], phrases),
               dialogue_ex(rnd, dialogues[0] if dialogues else None, reply_pool),
               type_ex(v[5]), order_ex(rnd, ph[2], vocab, level)]
        ex += [quiz_ex(rnd, qz[2]), quiz_ex(rnd, qz[3])]
    else:
        v, ph, qz = _shuffle(rnd, vocab), _shuffle(rnd, phrases), _shuffle(rnd, quiz)
        dl = _shuffle(rnd, dialogues)
        ex += [vocab_choice(rnd, v[0], vocab, "en-tr"), vocab_choice(rnd, v[1], vocab, "tr-en"),
               vocab_choice(rnd, v[2], vocab, "en-tr")]
        ex.append(match_ex(v[3:8]))
        ex.append(listen_ex(rnd, v[8], vocab) if tts else vocab_choice(rnd, v[8], vocab, "tr-en"))
        ex += [order_ex(rnd, ph[0], vocab, level), quiz_ex(rnd, qz[0]),
               dialogue_ex(rnd, dl[0] if dl else None, reply_pool), quiz_ex(rnd, qz[1]),
               phrase_choice(rnd, ph[1], phrases)]
        ex += [type_ex(v[9]), quiz_ex(rnd, qz[2]),
               dialogue_ex(rnd, dl[1] if len(dl) > 1 else None, reply_pool),
               order_ex(rnd, ph[2], vocab, level), quiz_ex(rnd, qz[3]), type_ex(v[10]),
               quiz_ex(rnd, qz[4])]

    temiz = [e for e in ex if e]
    for i, e in enumerate(temiz):
        e["key"] = i
    return temiz


def public_exercise(ex: Dict[str, Any]) -> Dict[str, Any]:
    """Cevap alanları olmadan kopya. `quiz` tipinde `options` zaten karıştırılmış
    olduğu için doğru şıkkın yeri de sızmaz."""
    return {k: v for k, v in ex.items() if k not in ANSWER_FIELDS}


# --------------------------------------------------------------- puanlama

def grade(ex: Dict[str, Any], chosen: Any) -> Dict[str, Any]:
    """path.js:583 checkAnswer ile aynı kurallar.

    Dönüş: {is_correct, typo, correct_text}
    """
    tip = ex.get("type")
    dogru = False
    typo = False
    correct_text = ""

    if tip in ("choice", "listen", "dialogue"):
        dogru = str(chosen) == str(ex.get("answer"))
        correct_text = (f"{ex.get('answer')} ({ex.get('tr')})"
                        if tip == "dialogue" and ex.get("tr") else str(ex.get("answer", "")))
    elif tip == "quiz":
        try:
            dogru = int(chosen) == int(ex.get("answer"))
        except (TypeError, ValueError):
            dogru = False
        correct_text = ex.get("full", "")
    elif tip == "order":
        # İstemci seçilen token kimliklerini gönderir; cümleyi SUNUCU kurar.
        try:
            kimlikler = [int(x) for x in (chosen or [])]
        except (TypeError, ValueError):
            kimlikler = []
        sozluk = {t["id"]: t["w"] for t in ex.get("tokens", [])}
        kurulan = " ".join(sozluk[i] for i in kimlikler if i in sozluk)
        dogru = normalize(kurulan) == normalize(ex.get("answer"))
        correct_text = ex.get("answer", "")
    elif tip == "type":
        a = strip_article(normalize(chosen))
        b = strip_article(normalize(ex.get("answer")))
        dogru = a == b
        if not dogru and len(b) >= 5 and levenshtein(a, b) <= 1:
            dogru = True
            typo = True
        correct_text = ex.get("answer", "")
    elif tip == "match":
        # Eşleştirmede gizli cevap yok; istemci ıskalama sayısını bildirir.
        try:
            iska = int(chosen)
        except (TypeError, ValueError):
            iska = 0
        dogru = iska <= 1
        correct_text = ""

    return {"is_correct": bool(dogru), "typo": typo, "correct_text": correct_text,
            "explain": ex.get("explain", "")}
