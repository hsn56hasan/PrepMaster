# -*- coding: utf-8 -*-
"""
URETILEN SORU PARTILERINI BANKAYA BIRLESTIRIR.

KULLANIM
    python tools/soru_birlestir.py <klasor-ya-da-dosyalar> [--yaz]

    --yaz verilmezse HICBIR SEY YAZILMAZ: yalnizca ne olacagini gosterir (kuru kosum).

NE YAPAR
    1. Parti dosyalarini okur (JSON dizisi ya da {"questions": [...]}).
    2. Soru govdesinin basindaki etiketi BANKANIN kanonik bicimine cevirir:
       "[İTÜ Proficiency • B2 #7]". Ureten ajanlar ASCII yazabiliyor ("[ITU Proficiency - B2 #7]");
       ogrenci iki farkli bicimi yan yana gormesin diye burada tek bicime indiriliyor.
    3. "#n" numaralarini (universite, seviye) basina bankadaki en buyuk numaradan devam ettirir.
    4. Kimlik cakismasi varsa durur.
    5. tools/soru_denetle.py denetimini banka baglaminda kosturur; HATA varsa YAZMAZ.
    6. Gecerse data/questions.json'a ekler (2 bosluk girinti, Turkce harfler kacirilmadan).

NEDEN AYRI BETIK: uretim ile bankaya yazma ayrik tutuluyor. Ureten ajan dogrudan bankaya
yazmaz; boylece 12 MB'lik dosya 20 ajan tarafindan ayni anda bozulamaz ve her parti once
denetimden gecer.
"""
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "tools"))

import soru_denetle as sd  # noqa: E402

BANKA = KOK / "data" / "questions.json"
UNILER = KOK / "data" / "universities.json"

ETIKET = re.compile(r"^\s*\[[^\]]*\]\s*")


def _kisa_adlar():
    return {u["id"]: (u.get("short_name") or u["id"].upper()) for u in
            json.loads(UNILER.read_text(encoding="utf-8"))}


def _sinav_adi():
    return {u["id"]: (u.get("exam_short") or u.get("exam_name") or "").strip() for u in
            json.loads(UNILER.read_text(encoding="utf-8"))}


def _mevcut_numara(banka):
    """(universite, seviye) basina bankadaki en buyuk "#n" numarasi."""
    en_buyuk = defaultdict(int)
    for q in banka:
        m = re.search(r"#(\d+)\]", q.get("question", ""))
        if m:
            anahtar = (q.get("university_id"), (q.get("level") or "").upper())
            en_buyuk[anahtar] = max(en_buyuk[anahtar], int(m.group(1)))
    return en_buyuk


def partileri_oku(yollar):
    dosyalar = []
    for y in yollar:
        p = Path(y)
        if p.is_dir():
            dosyalar.extend(sorted(p.glob("*.json")))
        elif p.exists():
            dosyalar.append(p)
        else:
            print(f"  ATLANDI (yok): {p}")
    sorular, kaynak = [], {}
    for d in dosyalar:
        try:
            veri = json.loads(d.read_text(encoding="utf-8"))
        except Exception as e:
            print(f"  ATLANDI (bozuk JSON): {d.name} -> {type(e).__name__}")
            continue
        if isinstance(veri, dict):
            veri = veri.get("questions") or veri.get("sorular") or []
        if not isinstance(veri, list):
            print(f"  ATLANDI (dizi degil): {d.name}")
            continue
        for q in veri:
            if isinstance(q, dict):
                sorular.append(q)
                kaynak[id(q)] = d.name
        print(f"  okundu: {d.name} ({len(veri)} soru)")
    return sorular, kaynak


def etiketleri_duzelt(sorular, banka):
    """Govde etiketini kanonik bicime cevirir ve numaralari bankadan devam ettirir."""
    kisa, sinav = _kisa_adlar(), _sinav_adi()
    sayac = _mevcut_numara(banka)
    for q in sorular:
        uni = q.get("university_id")
        sev = (q.get("level") or "").upper()
        q["level"] = sev
        govde = ETIKET.sub("", q.get("question", "")).strip()
        anahtar = (uni, sev)
        sayac[anahtar] += 1
        ad = kisa.get(uni, (uni or "").upper())
        sn = sinav.get(uni, "")
        onek = f"[{ad} {sn} • {sev} #{sayac[anahtar]}]" if sn else f"[{ad} • {sev} #{sayac[anahtar]}]"
        q["question"] = f"{onek} {govde}"
    return sorular


def main(argv):
    yaz = "--yaz" in argv
    yollar = [a for a in argv[1:] if not a.startswith("--")]
    if not yollar:
        print(__doc__)
        return 2

    banka = json.loads(BANKA.read_text(encoding="utf-8"))
    print(f"BANKA: {len(banka)} soru")
    print("PARTILER:")
    yeni, _ = partileri_oku(yollar)
    if not yeni:
        print("Birlestirilecek soru yok.")
        return 1
    print(f"  toplam {len(yeni)} yeni soru")

    etiketleri_duzelt(yeni, banka)

    hatalar, uyarilar = sd.denetle(yeni, banka, parti_adi="yeni")
    print(f"\nDENETIM: {len(hatalar)} hata, {len(uyarilar)} uyari")
    for h in hatalar[:40]:
        print("  [HATA ]", h)
    if len(hatalar) > 40:
        print(f"  ... {len(hatalar) - 40} hata daha")
    for u in uyarilar[:10]:
        print("  [UYARI]", u)
    if len(uyarilar) > 10:
        print(f"  ... {len(uyarilar) - 10} uyari daha")

    say = Counter((q.get("university_id"), q.get("level")) for q in yeni)
    print("\nDAGILIM:")
    for (u, s), n in sorted(say.items()):
        print(f"  {u:<18} {s}  {n}")
    anahtar = Counter(q.get("correct_answer") for q in yeni)
    print("  dogru cevap anahtarlari:", dict(sorted(anahtar.items(), key=lambda x: str(x[0]))))

    if hatalar:
        print("\nHATA VAR: banka DEGISTIRILMEDI.")
        return 1
    if not yaz:
        print("\nKURU KOSUM: banka degistirilmedi. Yazmak icin --yaz ekleyin.")
        return 0

    banka.extend(yeni)
    BANKA.write_text(json.dumps(banka, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nYAZILDI: data/questions.json artik {len(banka)} soru.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
