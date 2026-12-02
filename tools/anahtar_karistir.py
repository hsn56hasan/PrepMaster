# -*- coding: utf-8 -*-
"""
DOGRU CEVAP ANAHTARLARINI KARISTIRIR.

NEDEN: uretilen partilerde cevap anahtari sik sik A,B,C,D,A,B,C,D... dongusu olarak cikiyor.
Dagilim kusursuz dengeli oldugu icin dagilim denetimi bunu gormuyor, ama ogrenci ilk dort
soruyu cozup gerisini SAYARAK gecer. Bagimsiz denetciler bunu buldu; olcumu
tools/soru_denetle.py icine de eklendi (parti_denetimi, 5. madde).

NE YAPAR: her sorunun seceneklerini tohumlu (deterministik) bir sirayla yeniden dizer ve
correct_answer'i yeni yerine gore guncelliyor. Secenek METINLERI degismez, yalnizca A/B/C/D
etiketlerinin hangi metne dustugu degisir; dolayisiyla sorunun dogrulugu korunur.

DOKUNULMAYAN SORULAR (siralama anlam tasiyabilir):
  - Secenek metninde "above", "both", "all of", "none of", "neither" gecenler
    ("all of the above" siralamaya baglidir, karistirilirsa anlamsizlasir)
  - Secenek metni tamamen sayi/tarih olanlar (artan sirali listeler)
Bu sorularin anahtarina dokunulmaz; dongu kirmak icin digerleri yeterli.

KULLANIM
    python tools/anahtar_karistir.py <klasor-ya-da-dosyalar> [--yaz]
    --yaz verilmezse yalnizca ne olacagini gosterir.
"""
import json
import random
import re
import sys
from collections import Counter
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
HARFLER = "ABCDE"
# Siralamaya bagli secenekler: karistirilmaz.
SIRA_IZLERI = ("above", "both ", "all of", "none of", "neither", "hicbiri", "hepsi")
SADECE_SAYI = re.compile(r"^[\d\s.,:/-]+$")

# Aciklamalarda secenek harfine yapilan atif: "B ve C bir iyilesme oldugunu soyler".
# Uretilen sorularin %53'unde var; secenekler karistirilinca bu atiflar YANLIS kalirdi,
# yani sessiz bir bozulma. Harfler yeni yerlerine gore TEK GECISTE yeniden eslenir.
# \b sinirlari CEFR etiketlerine (A1, B2, C1) DOKUNMAZ: "B2" icinde B'den sonra rakam
# geldigi icin kelime siniri olusmuyor. Bu, tohumlu bir denemeyle dogrulandi.
_HARF_ATIF = re.compile(r"\b([ABCD])\b")


def _atiflari_esle(metin: str, esleme: dict) -> str:
    if not metin:
        return metin
    return _HARF_ATIF.sub(lambda m: esleme.get(m.group(1), m.group(1)), metin)


def _dokunulmaz(q):
    metinler = [(o.get("text") or "") for o in (q.get("options") or [])]
    birlesik = " ".join(metinler).lower()
    if any(iz in birlesik for iz in SIRA_IZLERI):
        return True
    if metinler and all(SADECE_SAYI.match(m.strip()) for m in metinler):
        return True
    return False


def _dongu_orani(anahtarlar):
    uygun = [a for a in anahtarlar if a in "ABCD"]
    if len(uygun) < 2:
        return 0.0
    ileri = sum(1 for a, b in zip(uygun, uygun[1:]) if b == "ABCD"[("ABCD".index(a) + 1) % 4])
    return ileri / (len(uygun) - 1)


def _blok_dengeli(sorular, anahtarlar) -> bool:
    """KATEGORI BLOGU basina denge. Ogrenci bir dosya degil bir BOLUM cozuyor; dosya genelinde
    dengeli gorunen anahtar tek bir kategori blogunda carpik olabilir (gercek ornek: Cloze
    blogunun %48'i A iken dosya geneli %26)."""
    bloklar = {}
    for q, a in zip(sorular, anahtarlar):
        bloklar.setdefault(q.get("category"), []).append(a)
    for liste in bloklar.values():
        if len(liste) < 15:
            continue
        say = Counter(liste)
        if max(say.values()) / len(liste) > 0.40:
            return False
        # Hicbir secenek "neredeyse hic dogru degil" olmasin: o secenegi okumayan ogrenci
        # ceza almazsa soru dort secenekli olmaktan cikar.
        if len(liste) >= 20 and any(say.get(k, 0) <= 1 for k in "ABCD"):
            return False
    return True


def karistir(sorular, tohum: int):
    """Anahtar dongusunu kiracak sekilde secenekleri yeniden dizer. Hedef: ardisik dongu orani
    %40'in altina insin, hicbir anahtar %40'i asmasin ve KATEGORI BLOKLARI da dengeli olsun."""
    rnd = random.Random(tohum)
    for deneme in range(400):
        yeni = []
        for q in sorular:
            if _dokunulmaz(q):
                yeni.append(q.get("correct_answer"))
                continue
            secenekler = q.get("options") or []
            dogru_metin = next((o.get("text") for o in secenekler
                                if o.get("key") == q.get("correct_answer")), None)
            sira = list(secenekler)
            rnd.shuffle(sira)
            # eski harf -> yeni harf eslemesi (aciklamadaki atiflar icin)
            esleme = {}
            for i, o in enumerate(sira):
                eski = o.get("key")
                o["key"] = HARFLER[i]
                if eski:
                    esleme[eski] = HARFLER[i]
            q["options"] = sira
            q["correct_answer"] = next((o["key"] for o in sira if o.get("text") == dogru_metin),
                                       q.get("correct_answer"))
            for alan in ("explanation_tr", "explanation_en"):
                if q.get(alan):
                    q[alan] = _atiflari_esle(q[alan], esleme)
            yeni.append(q["correct_answer"])
        oran = _dongu_orani(yeni)
        say = Counter(yeni)
        dengeli = all(v / max(1, len(yeni)) <= 0.40 for v in say.values())
        if oran < 0.40 and dengeli and _blok_dengeli(sorular, yeni):
            return oran, say, deneme + 1
    return _dongu_orani(yeni), Counter(yeni), 400


def main(argv):
    yaz = "--yaz" in argv
    yollar = [a for a in argv[1:] if not a.startswith("--")]
    if not yollar:
        print(__doc__)
        return 2
    dosyalar = []
    for y in yollar:
        p = Path(y)
        dosyalar.extend(sorted(p.glob("*.json")) if p.is_dir() else [p])

    for d in dosyalar:
        try:
            sorular = json.loads(d.read_text(encoding="utf-8"))
        except Exception as e:
            print(f"  ATLANDI {d.name}: {type(e).__name__}")
            continue
        if not isinstance(sorular, list):
            print(f"  ATLANDI {d.name}: dizi degil")
            continue
        onceki = _dongu_orani([q.get("correct_answer") for q in sorular])
        dokunulmaz = sum(1 for q in sorular if _dokunulmaz(q))
        # Tohum dosya adindan: ayni dosya her kosumda ayni sonucu verir.
        oran, say, deneme = karistir(sorular, tohum=abs(hash(d.name)) % 10**6)
        durum = "ONCE %.0f%% -> SONRA %.0f%%" % (onceki * 100, oran * 100)
        print(f"  {d.name:<18} {durum}  anahtar {dict(sorted(say.items()))}  "
              f"dokunulmaz {dokunulmaz}  deneme {deneme}")
        if yaz:
            d.write_text(json.dumps(sorular, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if not yaz:
        print("\nKURU KOSUM: dosyalar degistirilmedi. Yazmak icin --yaz ekleyin.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
