"""
EVREN dil modeli istemcisi (OpenAI uyumlu sohbet ucu).

EVREN, sunucuları TÜRKİYE'de olan bir dil modeli geçidi; yurt dışı aktarım olmadığı için
KVKK tarafında ek sözleşme gerekmiyor. Uç OpenAI uyumlu:
    POST {EVREN_BASE_URL}/chat/completions
    Authorization: Bearer <EVREN_API_KEY>

AYARLAR (.env ve Railway ortam değişkeni):
    EVREN_API_KEY    zorunlu. Anahtar YALNIZCA ortamdan okunur; koda, günlüğe ve yanıta
                     hiçbir yerde basılmaz.
    EVREN_BASE_URL   varsayılan https://evren-llmapi.ssyz.org.tr/v1
    EVREN_MODEL      varsayılan deepseek-v4.1-flash

TASARIM KARARI — MODELE NE SORULUR, NE SORULMAZ:
Yazma değerlendirmesinde ÖLÇÜLEBİLİR alanlar (kelime sayısı, paragraf sayısı, ortalama
cümle uzunluğu, bağlaç/akademik/gayri resmi kelime listeleri) yerelde hesaplanmaya devam
eder; modele sorulmaz. Modelin işi yalnızca DÖRT ÖLÇÜT PUANI, CEFR tahmini ve Türkçe
geri bildirim. Sebebi: saydırılan bir sayıyı model yanlış sayabilir ve bu sessizce
öğrencinin puanına girer; oysa aynı sayıyı kod kesin biliyor.
"""
import json
import logging
import os
import re
from typing import Any, Dict, List, Optional

import httpx

log = logging.getLogger("prepmaster.evren")

VARSAYILAN_BASE_URL = "https://evren-llmapi.ssyz.org.tr/v1"
VARSAYILAN_MODEL = "deepseek-v4.1-flash"

# Puanlama için akış (stream) KULLANILMAZ: tek seferde tam JSON daha basit ve
# yarım kalan akışta bozuk gövde riski yok.
#
# ZAMAN AŞIMI: EVREN'deki modeller "reasoning" üretiyor, yani yanıttan önce kendi
# içinde düşünüyor. 01.12.2026'da ölçüldü (203 kelimelik kompozisyon, aynı istek):
#   gemma-4-31b         8 sn
#   qwen3.8-flash-next 22 sn
#   glm-5.3            40 sn ve içerik BOŞ (bütün bütçe düşünmeye gitti)
# Sonra aynı gün dört kez üst üste ölçüldü (203 kelimelik kompozisyon, max_tokens 4096):
#   qwen3.8-flash-next  4/4 başarılı, ortalama 38.5 sn, en uzun 55 sn
#   gemma-4-31b         2/4 başarılı, ortalama 53.0 sn, ikisi 60 sn'de düştü
# Yani geçit yük altında genel olarak yavaş; tek seferlik "8 saniye" ölçümü yanıltıcıydı.
# 90 saniye seçildi ki yavaş ama BAŞARILI yanıt çöpe gitmesin — her düşüş öğrenciye
# kural tabanlı puan verir ve aynı kompozisyon iki farklı puan alabilir, bu yüzden
# zaman aşımına düşmek "güvenli" olsa da istenmeyen bir sonuç.
# AÇIK SORUN: 38-60 saniyelik eşzamanlı istek kalıcı bir çözüm değil; doğrusu
# değerlendirmeyi arka plana almak (gönder, "değerlendiriliyor" de, sonucu sor).
ZAMAN_ASIMI_SN = 90.0


def _anahtar() -> str:
    return (os.getenv("EVREN_API_KEY") or "").strip()


def base_url() -> str:
    return (os.getenv("EVREN_BASE_URL") or VARSAYILAN_BASE_URL).strip().rstrip("/")


def model_adi() -> str:
    return (os.getenv("EVREN_MODEL") or VARSAYILAN_MODEL).strip()


def yapilandirildi() -> bool:
    """Anahtar tanımlı mı? Değilse çağıranlar kural tabanlı yola düşer."""
    return bool(_anahtar())


def sohbet(messages: List[Dict[str, str]], *, max_tokens: int = 1500,
           temperature: float = 0.2, timeout: float = ZAMAN_ASIMI_SN,
           dusunme: bool = True) -> str:
    """Tek bir sohbet isteği atar ve yanıt metnini döner.

    dusunme=False: modelin yanıttan önce "reasoning" üretmesini KAPATIR. Karşılıklı konuşma
    için şart. 02.12.2026'da ölçüldü (aynı üç kısa sohbet turu, qwen3.8-flash-next):
        düşünme açık,  max_tokens 1200 -> ortalama 10.3 sn, en uzun 15.2 sn, boş 0/3
        istemde "/no_think" eki       -> ortalama  5.6 sn ama boş 3/3 (geçit işareti tanımıyor
                                         ve bütçeyi yine düşünmeye harcıyor)
        enable_thinking=False         -> ortalama  1.0 sn, en uzun  1.3 sn, boş 0/3
    Yani tek doğru yol geçide `chat_template_kwargs` göndermek; 10 kat hızlanıyor.
    PUANLAMADA düşünme AÇIK bırakılır: kalite oradan geliyor (bkz. essay_puanla).

    Hata durumunda istisna fırlatır; çağıran yakalayıp kendi yedek yoluna düşmeli.
    Anahtar hiçbir istisna metnine girmez (httpx yalnızca URL'i yazar).
    """
    anahtar = _anahtar()
    if not anahtar:
        raise RuntimeError("EVREN_API_KEY tanımlı değil.")
    govde = {
        "model": model_adi(),
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
        "stream": False,
    }
    if not dusunme:
        # Qwen3 ailesinin sohbet şablonu bu anahtarı okuyor. Desteklemeyen bir model
        # parametreyi yok sayar, yani zararı olmaz; yalnızca yavaş kalır.
        govde["chat_template_kwargs"] = {"enable_thinking": False}
    with httpx.Client(timeout=timeout) as c:
        r = c.post(f"{base_url()}/chat/completions",
                   headers={"Authorization": f"Bearer {anahtar}",
                            "Content-Type": "application/json"},
                   json=govde)
        r.raise_for_status()
        veri = r.json()
    try:
        return (veri["choices"][0]["message"]["content"] or "").strip()
    except (KeyError, IndexError, TypeError) as e:
        raise RuntimeError(f"EVREN yanıtı beklenen biçimde değil: {type(e).__name__}") from e


# ---------------------------------------------------------------- yazma değerlendirmesi

OLCUTLER = ("task_achievement_score", "coherence_cohesion_score",
            "lexical_resource_score", "grammatical_range_score")

# Kural tabanlı puanlayıcı CEFR'i açıklamalı yazıyor ("C1 (Mastery)"); istemciler bu dizeyi
# olduğu gibi gösteriyor. EVREN yalın kod döndüğü için aynı biçime çevrilir, yoksa öğrenci
# hangi yolun çalıştığına göre farklı bir etiket görürdü.
CEFR_ETIKET = {
    "A1": "A1 (Breakthrough)",
    "A2": "A2 (Elementary)",
    "B1": "B1 (Threshold)",
    "B2": "B2 (Vantage - Hazırlık Muafiyet Barajı)",
    "C1": "C1 (Mastery)",
    "C2": "C2 (Proficiency)",
}

_SISTEM = (
    "You are an experienced rater for Turkish university English proficiency exams "
    "(ODTU EPE, Bogazici BUEPT, ITU Proficiency and similar). You rate academic essays "
    "strictly but fairly, the way a university rater would. You answer ONLY with JSON."
)


def _istek_metni(essay: str, prompt: str, university: str, level: str) -> str:
    return f"""Rate the student essay below.

EXAM CONTEXT: {university} proficiency exam, target CEFR level {level}.
TASK PROMPT GIVEN TO THE STUDENT: {prompt}

Return ONLY a JSON object, no prose and no code fence, with exactly these keys:
{{
  "task_achievement_score": integer 0-25,
  "coherence_cohesion_score": integer 0-25,
  "lexical_resource_score": integer 0-25,
  "grammatical_range_score": integer 0-25,
  "estimated_cefr": one of "A1","A2","B1","B2","C1","C2",
  "strengths_tr": array of 1-3 short sentences in TURKISH,
  "improvements_tr": array of 2-4 short actionable sentences in TURKISH
}}

Rules:
- Rate against the target level {level}, not against a native speaker.
- The four scores are independent; do not make them equal out of caution.
- Turkish feedback must be concrete and point at the essay, not generic advice.
- Do NOT use the circumflex letters a-hat, i-hat or u-hat in the Turkish text.

STUDENT ESSAY:
{essay}"""


def _json_ayikla(metin: str) -> Optional[Dict[str, Any]]:
    """Yanıttan JSON nesnesini çıkarır (model kod bloğu ya da açıklama eklemiş olabilir)."""
    metin = (metin or "").strip()
    if metin.startswith("```"):
        metin = re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", metin).strip()
    try:
        d = json.loads(metin)
        return d if isinstance(d, dict) else None
    except Exception:
        pass
    i, j = metin.find("{"), metin.rfind("}")
    if i == -1 or j <= i:
        return None
    try:
        d = json.loads(metin[i:j + 1])
        return d if isinstance(d, dict) else None
    except Exception:
        return None


def _tam_sayi(v: Any, alt: int, ust: int) -> Optional[int]:
    try:
        n = int(round(float(v)))
    except (TypeError, ValueError):
        return None
    return max(alt, min(ust, n))


def _turkce_liste(v: Any, azami: int) -> List[str]:
    if not isinstance(v, list):
        return []
    out = []
    for x in v[:azami]:
        s = str(x).strip()
        # İnceltme işareti kullanıcının istemediği bir yazım; modelden gelirse sadeleştir.
        s = s.replace("â", "a").replace("î", "i").replace("û", "u")
        s = s.replace("Â", "A").replace("Î", "I").replace("Û", "U")
        if s:
            out.append(s[:300])
    return out


def essay_puanla(essay: str, prompt: str = "", university: str = "general",
                 level: str = "B2") -> Optional[Dict[str, Any]]:
    """EVREN'den dört ölçüt puanı, CEFR ve Türkçe geri bildirim alır.

    Döneni çağıran, kural tabanlı sonucun ÜZERİNE yazar; ölçülebilir alanlara dokunmaz.
    Herhangi bir aksaklıkta None döner ve çağıran kural tabanlı puanda kalır:
    anahtar yok, ağ hatası, bozuk JSON, eksik alan, aralık dışı puan.
    """
    if not yapilandirildi():
        return None
    try:
        # max_tokens CÖMERT olmalı: bu modeller yanıttan önce "reasoning" üretiyor ve
        # bütçe dar olursa düşünmeye harcayıp `content` alanını BOŞ bırakıyorlar
        # (01.12.2026'da 1500 ile gözlendi: aynı istek bir seferinde boş, bir seferinde
        # dolu döndü). JSON cevabın kendisi ~200 token; gerisi düşünme payı.
        yanit = sohbet([
            {"role": "system", "content": _SISTEM},
            {"role": "user", "content": _istek_metni(essay, prompt or "General academic essay",
                                                     university or "general", level or "B2")},
        ], max_tokens=4096)
    except Exception as exc:
        # Sessiz yutma HATA DEĞİL (çağıran kural tabanlıya düşsün), ama sebebi hiçbir yerde
        # kalmazsa canlıda "neden hep kural tabanlı?" sorusu cevaplanamaz. Yalnızca istisnanın
        # TÜRÜ ve kısaltılmış metni yazılıyor; anahtar httpx istisnalarına girmez.
        log.warning("EVREN çağrısı düştü: %s: %s", type(exc).__name__, str(exc)[:200])
        return None

    d = _json_ayikla(yanit)
    if not d:
        log.warning("EVREN yanıtından JSON çıkarılamadı (%s karakter)", len(yanit or ""))
        return None

    puanlar: Dict[str, Any] = {}
    for alan in OLCUTLER:
        n = _tam_sayi(d.get(alan), 0, 25)
        if n is None:
            # Eksik ölçüt: yarım sonuç yerine kural tabanlıya düş. Sebebi günlüğe yazılır,
            # yoksa canlıda "neden hep kural tabanlı?" sorusu cevaplanamaz.
            log.warning("EVREN yanıtında %s ölçütü yok ya da sayı değil", alan)
            return None
        puanlar[alan] = n

    cefr = str(d.get("estimated_cefr") or "").strip().upper()[:2]
    if cefr not in CEFR_ETIKET:
        log.warning("EVREN geçersiz CEFR döndü: %r", str(d.get("estimated_cefr"))[:40])
        return None

    guclu = _turkce_liste(d.get("strengths_tr"), 3)
    gelistir = _turkce_liste(d.get("improvements_tr"), 4)
    if not guclu or not gelistir:
        log.warning("EVREN geri bildirim listeleri eksik (güçlü=%s, geliştir=%s)",
                    len(guclu), len(gelistir))
        return None

    # overall = dört ölçütün toplamı. Bu ilişki yanıt sözleşmesinin parçası ve testle
    # kilitli; modelin kendi "overall" değerini göndermesine izin verilmez.
    toplam = sum(puanlar[a] for a in OLCUTLER)
    return {
        **puanlar,
        "overall_score": toplam,
        "estimated_cefr": CEFR_ETIKET[cefr],
        "is_passing": toplam >= 65,
        "strengths_tr": guclu,
        "improvements_tr": gelistir,
    }
