"""
TAM DENEME SINAVI: üniversitenin GERÇEK bölüm yapısında sınav kurar ve ağırlıklı puanlar.

Eski `/api/exam/mock/{id}` bölüm yapısını yok sayıyordu: nereye bakarsa baksın 30 çoktan
seçmeli soru veriyor, dinleme/yazma/konuşma bölümlerini yanıta koyup arayüzde ÇÖPE atıyordu
(exam.js yalnızca `sections.multiple_choice` okuyor). Puan da düzdü; ODTÜ'de dinlemenin
%24, yazmanın %20 olması hiçbir yere yansımıyordu.

Burada her bölüm `universities.json`'daki `kind` alanına göre kendi içeriğiyle dolar,
kendi süresini taşır ve kendi ağırlığıyla toplam puana girer.

PUANLAMA SUNUCUDA: üretilen sınav oturumu veritabanında saklanır, istemciye cevap anahtarı
gitmez, gönderilen cevap sunucudaki kopyayla karşılaştırılır.
"""
import random
from typing import Any, Dict, Iterable, List, Optional, Tuple

# Bölüm türü -> o türü dolduran questions.json kategorileri.
# Sözlük SABİT: her türün karşılığında gerçekten içerik var (sayılar 01.12.2026 itibarıyla).
KIND_CATEGORIES: Dict[str, Tuple[str, ...]] = {
    "reading": ("Reading", "Paragraph Completion", "Irrelevant Sentence", "Sentence Insertion"),
    "grammar": ("Grammar", "Sentence Completion", "Error Identification", "Word Formation"),
    "vocabulary": ("Vocabulary",),
    "use_of_english": ("Use of English", "Cloze Test", "Restatement", "Translation", "Dialogue"),
}
# Dinleme türleri -> listening.json'daki `type` alanı.
# DİKKAT: alan adı `type`; `lecture_type` diye bir alan YOK (parçalarda `lecture_duration_seconds`
# var, adı benzediği için karıştırılması kolay). Yanlış alan okununca her parça while_listening
# sayılıyor ve not tutma bölümleri sessizce boş kalıyor.
LISTENING_KINDS: Dict[str, str] = {"listening": "while_listening", "note_taking": "note_taking"}
# Cevabı insan/yapay zeka değerlendirir; otomatik puanlanmaz.
OPEN_KINDS = ("writing", "speaking")
TASK_KINDS = ("reading_task",)

ALL_KINDS = tuple(KIND_CATEGORIES) + tuple(LISTENING_KINDS) + TASK_KINDS + OPEN_KINDS

LEVELS = ("A1", "A2", "B1", "B2", "C1", "C2")
# Hedef kurda yeterli soru yoksa hangi kurlardan tamamlanacağı (yakın kur önce).
ADJACENT = {
    "A1": ["A2", "B1", "B2", "C1", "C2"],
    "A2": ["B1", "A1", "B2", "C1", "C2"],
    "B1": ["B2", "A2", "C1", "A1", "C2"],
    "B2": ["B1", "C1", "A2", "C2", "A1"],
    "C1": ["B2", "C2", "B1", "A2", "A1"],
    "C2": ["C1", "B2", "B1", "A2", "A1"],
}


def _lvl(x: Dict[str, Any]) -> str:
    return (x.get("level") or "").upper()


def _sirala_kur(items: List[Dict[str, Any]], level: str, rnd: random.Random) -> List[Dict[str, Any]]:
    """Önce hedef kur, sonra yakın kurlar. Her grup kendi içinde karıştırılır."""
    gruplar: Dict[str, List[Dict[str, Any]]] = {}
    for x in items:
        gruplar.setdefault(_lvl(x), []).append(x)
    out: List[Dict[str, Any]] = []
    for k in [level] + ADJACENT.get(level, []):
        grup = gruplar.get(k, [])
        rnd.shuffle(grup)
        out.extend(grup)
    # Kuru olmayan ya da bilinmeyen kayıtlar en sona
    bilinen = set([level] + ADJACENT.get(level, []))
    kalan = [x for x in items if _lvl(x) not in bilinen]
    rnd.shuffle(kalan)
    return out + kalan


def _soru_sec(questions: Iterable[Dict[str, Any]], kind: str, university_id: str,
              level: str, adet: int, kullanilan: set, rnd: random.Random) -> List[Dict[str, Any]]:
    """Bir çoktan seçmeli bölümü doldurur.

    Öncelik: üniversitenin KENDİ havuzu -> genel havuz. İkisinde de kur sırası gözetilir.
    `kullanilan` aynı sınavda bir sorunun iki bölümde çıkmasını engeller.
    """
    kategoriler = set(KIND_CATEGORIES.get(kind, ()))
    uygun = [q for q in questions
             if q.get("category") in kategoriler and q.get("id") not in kullanilan
             and q.get("options")]
    kendi = [q for q in uygun if q.get("university_id") == university_id]
    genel = [q for q in uygun if q.get("university_id") == "general"]
    sirali = _sirala_kur(kendi, level, rnd) + _sirala_kur(genel, level, rnd)

    secilen = sirali[:adet]
    for q in secilen:
        kullanilan.add(q["id"])
    return secilen


def _parca_sec(tracks: Iterable[Dict[str, Any]], kind: str, university_id: str,
               level: str, adet: int, kullanilan: set, rnd: random.Random) -> List[Dict[str, Any]]:
    """Dinleme bölümü: istenen soru sayısını karşılayacak kadar PARÇA seçer.

    Parça başına soru sayısı sabit değil, o yüzden sayı tam tutmayabilir; bölüm
    kaç soru getirdiyse puanlama onun üzerinden yapılır (ağırlık yine bölümün).
    """
    tip = LISTENING_KINDS[kind]
    uygun = [t for t in tracks
             if (t.get("type") or "while_listening") == tip
             and t.get("id") not in kullanilan and t.get("questions")]
    kendi = [t for t in uygun if t.get("university_id") == university_id]
    genel = [t for t in uygun if t.get("university_id") == "general"]
    sirali = _sirala_kur(kendi, level, rnd) + _sirala_kur(genel, level, rnd)

    secilen: List[Dict[str, Any]] = []
    toplam = 0
    for t in sirali:
        if toplam >= adet:
            break
        secilen.append(t)
        kullanilan.add(t["id"])
        toplam += len(t.get("questions") or [])
    return secilen


def _gorev_sec(tasks: Iterable[Dict[str, Any]], university_id: str, level: str,
               adet: int, kullanilan: set, rnd: random.Random) -> List[Dict[str, Any]]:
    uygun = [t for t in tasks if t.get("id") not in kullanilan and t.get("questions")]
    kendi = [t for t in uygun if t.get("university_id") == university_id]
    sirali = _sirala_kur(kendi or uygun, level, rnd)
    secilen: List[Dict[str, Any]] = []
    toplam = 0
    for t in sirali:
        if toplam >= adet:
            break
        secilen.append(t)
        kullanilan.add(t["id"])
        toplam += len(t.get("questions") or [])
    return secilen


def _acik_sec(prompts: Iterable[Dict[str, Any]], university_id: str, level: str,
              adet: int, rnd: random.Random) -> List[Dict[str, Any]]:
    uygun = list(prompts)
    kendi = [p for p in uygun if p.get("university_id") == university_id]
    sirali = _sirala_kur(kendi or uygun, level, rnd)
    return sirali[:max(1, adet)]


def build_exam(uni: Dict[str, Any], level: str, *, questions: List[Dict[str, Any]],
               listening: List[Dict[str, Any]], reading_tasks: List[Dict[str, Any]],
               writing: List[Dict[str, Any]], speaking: List[Dict[str, Any]],
               rnd: Optional[random.Random] = None) -> Dict[str, Any]:
    """Üniversitenin bölüm yapısında, CEVAPLI tam sınav üretir (sunucuda saklanır)."""
    rnd = rnd or random.Random()
    level = (level or "B2").upper()
    if level not in LEVELS:
        level = "B2"
    kullanilan: set = set()
    bolumler: List[Dict[str, Any]] = []

    for ham in uni.get("sections", []):
        kind = ham.get("kind")
        if kind not in ALL_KINDS:
            continue  # kind'i olmayan bölüm sınava girmez; veri testi bunu yakalar
        adet = int(ham.get("questions_count") or 0)
        ikincil = ham.get("secondary_kind") or ""
        # İki beceriyi birleştiren bölümde soru sayısı ikiye bölünür (ana tür fazlalığı alır).
        ana_adet, ikincil_adet = (adet - adet // 2, adet // 2) if ikincil else (adet, 0)

        bolum: Dict[str, Any] = {
            "name": ham.get("name"),
            "kind": kind,
            "secondary_kind": ikincil,
            "weight_percent": int(ham.get("weight_percent") or 0),
            "duration_minutes": int(ham.get("duration_minutes") or 0),
            "description": ham.get("description") or "",
            "questions": [],
            "tracks": [],
            "tasks": [],
            "prompts": [],
        }

        def doldur(k: str, n: int) -> None:
            if n <= 0:
                return
            if k in KIND_CATEGORIES:
                bolum["questions"].extend(_soru_sec(questions, k, uni["id"], level, n, kullanilan, rnd))
            elif k in LISTENING_KINDS:
                bolum["tracks"].extend(_parca_sec(listening, k, uni["id"], level, n, kullanilan, rnd))
            elif k in TASK_KINDS:
                bolum["tasks"].extend(_gorev_sec(reading_tasks, uni["id"], level, n, kullanilan, rnd))
            elif k == "writing":
                bolum["prompts"].extend({**p, "prompt_kind": "writing"} for p in _acik_sec(writing, uni["id"], level, n, rnd))
            elif k == "speaking":
                bolum["prompts"].extend({**p, "prompt_kind": "speaking"} for p in _acik_sec(speaking, uni["id"], level, n, rnd))

        doldur(kind, ana_adet)
        if ikincil:
            doldur(ikincil, ikincil_adet)
        bolumler.append(bolum)

    return {
        "university_id": uni["id"],
        "level": level,
        "exam_title": f"{uni.get('short_name')} {uni.get('exam_short') or ''} • {level} Tam Deneme".replace("  ", " "),
        "duration_minutes": sum(b["duration_minutes"] for b in bolumler) or int(uni.get("duration_minutes") or 120),
        "passing_score": int(uni.get("passing_score") or 60),
        "sections": bolumler,
    }


# ---------------------------------------------------------------- puanlama

def section_items(bolum: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Bölümün otomatik puanlanabilen tüm alt sorularını düz liste olarak verir."""
    out: List[Dict[str, Any]] = []
    out.extend(bolum.get("questions") or [])
    for t in bolum.get("tracks") or []:
        out.extend(t.get("questions") or [])
    for t in bolum.get("tasks") or []:
        out.extend(t.get("questions") or [])
    return out


def score_exam(exam: Dict[str, Any], answers: Dict[str, Any],
               open_scores: Optional[Dict[str, float]] = None,
               check: Optional[Any] = None) -> Dict[str, Any]:
    """Bölüm bölüm ve AĞIRLIKLI puanlar.

    answers: {soru_id: verilen cevap}
    open_scores: {bölüm adı: 0-100} — yazma/konuşma için dışarıdan gelen puan.
      Verilmeyen açık bölüm `scored=False` ile döner ve toplam ağırlıktan DÜŞÜLÜR;
      yoksa cevaplanmamış essay öğrencinin toplamını haksız yere sıfıra yakın gösterirdi.
    check: check_answer(question, chosen) — enjekte edilir (app.py'deki tek puanlama yeri).
    """
    open_scores = open_scores or {}
    bolum_sonuclari = []
    agirlikli_toplam = 0.0
    kullanilan_agirlik = 0

    for b in exam.get("sections", []):
        agirlik = int(b.get("weight_percent") or 0)
        acik = b["kind"] in OPEN_KINDS and not section_items(b)
        if acik:
            puan = open_scores.get(b["name"])
            puanlandi = puan is not None
            yuzde = float(puan) if puanlandi else 0.0
            dogru = toplam = 0
        else:
            ogeler = section_items(b)
            toplam = len(ogeler)
            dogru = sum(1 for q in ogeler if check(q, answers.get(q.get("id"))))
            puanlandi = toplam > 0
            yuzde = (dogru / toplam * 100) if toplam else 0.0

        if puanlandi:
            agirlikli_toplam += yuzde * agirlik / 100.0
            kullanilan_agirlik += agirlik

        bolum_sonuclari.append({
            "name": b.get("name"), "kind": b.get("kind"), "weight_percent": agirlik,
            "correct": dogru, "total": toplam, "percent": round(yuzde, 1), "scored": puanlandi,
        })

    # Puanlanamayan bölümlerin ağırlığı dışarıda bırakılır, kalan 100'e ölçeklenir.
    toplam_puan = round(agirlikli_toplam * 100.0 / kullanilan_agirlik, 1) if kullanilan_agirlik else 0.0
    return {
        "sections": bolum_sonuclari,
        "score": toplam_puan,
        "scored_weight": kullanilan_agirlik,
        "passed": toplam_puan >= float(exam.get("passing_score") or 60),
        "passing_score": exam.get("passing_score"),
    }
