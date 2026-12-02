# -*- coding: utf-8 -*-
"""
SORU BANKASI DENETLEYICISI.

Uretilen her soru partisi buradan gecmek zorunda. Amac, bankaya sessizce bozuk soru girmesini
engellemek: cozulemeyen soru, iki dogru cevabi olan soru, kopya soru, sapka harfli Turkce
aciklama, yanlis seviye etiketi.

KULLANIM
    python tools/soru_denetle.py                      # butun bankayi denetler
    python tools/soru_denetle.py parti.json           # tek bir parti dosyasini denetler
    python tools/soru_denetle.py parti.json --banka   # partiyi bankayla BIRLIKTE denetler
                                                      # (kimlik ve kopya cakismasi icin sart)

CIKIS KODU
    0 = hata yok, 1 = en az bir HATA var. Uyarilar cikis kodunu etkilemez.

NEDEN AYRI BIR BETIK: backend/test_*.py testleri bankanin BUGUNKU halini cakiyor; bu betik ise
uretim sirasinda henuz bankaya girmemis bir partiyi denetlemek icin de cagrilabiliyor.
"""
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
BANKA = KOK / "data" / "questions.json"
UNILER = KOK / "data" / "universities.json"

SEVIYELER = ("A1", "A2", "B1", "B2", "C1", "C2")
# Mevcut bankada kullanilan kategoriler. Yeni bir kategori eklenecekse BILEREK buraya yazilmali:
# arayuz ve tam deneme bolum eslemesi bu adlara bakiyor.
KATEGORILER = (
    "Grammar", "Vocabulary", "Reading", "Cloze Test", "Restatement",
    "Sentence Completion", "Paragraph Completion", "Dialogue", "Use of English",
    "Irrelevant Sentence", "Sentence Insertion", "Error Identification",
    "Word Formation", "Translation", "Listening",
)
# Inceltme (sapka) harfleri: kullanicinin yazim tercihi, Turkce metinlerde kullanilmiyor.
SAPKA = "âîûÂÎÛ"
GECERLI_ANAHTARLAR = tuple("ABCDE")

# Soru govdesinin en az bu kadar uzun olmasi beklenir; daha kisasi genelde yarim kalmis metindir.
EN_AZ_SORU = 25
EN_AZ_ACIKLAMA = 30


def _uni_kimlikleri():
    try:
        return {u["id"] for u in json.loads(UNILER.read_text(encoding="utf-8"))} | {"general"}
    except Exception:
        return set()


def _normalize(metin: str) -> str:
    """Kopya karsilastirmasi icin: kucuk harf, tek bosluk, noktalama yok, parantezli etiket yok."""
    metin = re.sub(r"^\[[^\]]*\]\s*", "", metin or "")
    metin = unicodedata.normalize("NFKC", metin).lower()
    metin = re.sub(r"[^\w\s]", " ", metin, flags=re.UNICODE)
    return re.sub(r"\s+", " ", metin).strip()


# ASCII'ye indirilmis Turkce kelimeler. Ureten modeller Turkce aciklamayi bazen bu bicimde
# yaziyor ("dogru secenek bu yapiyi kullanir") ve metin Turkce GIBI gorunuyor ama ogrenciye
# yanlis yazim ogretiyor. Tek tek harf aramak yetmiyor, cunku kisa bir cumlede hic Turkce harf
# olmamasi mesru olabilir; bu yuzden ASCII'ye inmis BILINEN kelimeler araniyor.
# Listeye YALNIZCA dogru yaziminda Turkce harf BULUNAN kelimeler girer. "tekil", "zaman",
# "nesne", "zarf", "edat", "ifade", "soru", "olumsuz" gibi kelimeler Turkce harf icermeden de
# dogru yazilir; listede olsalardi duzgun yazilmis bir aciklama haksiz yere soyulmus sayilirdi.
ASCII_TURKCE = (
    "dogru", "yanlis", "icin", "degil", "cumle", "cumlede", "cumlenin", "yapisi", "yapi",
    "secenek", "secenekler", "secenegi", "kullanilir", "kullanir", "kullanilan", "oznenin",
    "ozne", "gectigi", "gecmis", "oldugu", "oldugundan", "cozum", "cozumu", "aciklama",
    "gerektigi", "baglac", "sifat", "cogul", "kalip", "anlamini", "anlami", "karsilik",
    "karsit", "dusuk", "yuksek", "ogrenci", "sinav", "gelecegi", "bulundugu", "verildigi",
    "icerir",
)
# IGNORECASE KULLANILMIYOR - bilerek. Python'un IGNORECASE'i noktasiz 'ı' ile 'i'yi esdeger
# sayiyor, yani DOGRU yazilmis "kullanılır" da "kullanilir" kalibina uyuyor ve denetim duzgun
# Turkce metni soyulmus sayiyordu. Bunun yerine metin str.lower() ile kucultulup eslestiriliyor:
# lower() 'I' harfini 'i' yapar ama 'ı' harfine dokunmaz, dolayisiyla ayrim korunur.
_ASCII_TR_RE = re.compile(r"\b(" + "|".join(ASCII_TURKCE) + r")\b")


def ascii_turkce_sayisi(metin: str) -> int:
    """Metinde ASCII'ye indirilmis Turkce kelime sayisi."""
    return len(_ASCII_TR_RE.findall((metin or "").lower()))
TURKCE_HARF = "çğıöşüÇĞİÖŞÜ"

# Govde basindaki koseli etiket ve ARDINDAN gelen yonerge cumlesi. Kalip olcumunde ikisi de
# atilir: "[İTÜ Proficiency • B2 #7] Which of the following best restates the sentence below?"
# kismi sorunun kendisi degil, kategorinin yonergesidir.
#
# YONERGE yalnizca ASAGIDAKI KALIPLARDAN birini tasiyorsa soyulur. Onceki hali her soru
# isaretiyle biten cumleyi soyuyordu ve iki kusur birden uretiyordu: (1) nokta ile biten
# yonergeler ("Choose the option that best completes the sentence.") soyulmadigi icin olcum
# icerik yerine yonergeye dusuyor ve butun parti haksiz dusuyordu - bir onarim ajani bunu
# gorup yonergeyi soru bicimine cevirmek zorunda kalmisti; (2) soru isaretiyle biten GERCEK
# bir icerik cumlesi de soyulabiliyordu. Simdi olcum yalnizca bilinen yonergelerde kayiyor.
_YONERGE_IZLERI = (
    "which of the following", "choose the", "select the", "which option",
    "best completes", "best restates", "best expresses", "closest in meaning",
    "according to the passage", "according to the text", "fill in the blank",
)
_ETIKET_RE = re.compile(r"^\s*\[[^\]]*\]\s*")
_ILK_CUMLE_RE = re.compile(r"^\s*([^.?!]{0,140}[.?!])\s*")


def yonergesiz(govde: str) -> str:
    """Govdeyi koseli etiketten ve varsa YONERGE cumlesinden arindirir."""
    govde = _ETIKET_RE.sub("", govde or "").strip()
    m = _ILK_CUMLE_RE.match(govde)
    if m:
        ilk = m.group(1).lower()
        if any(iz in ilk for iz in _YONERGE_IZLERI):
            kalan = govde[m.end():].strip()
            if kalan:
                return kalan
    return govde

# Parti duzeyi esikler. Dort secenekli soruda dogru cevabin en kisa ya da en uzun secenek olma
# orani rastgelede ~%25'tir. Bunun belirgin uzerine cikmasi, sorunun OKUNMADAN cozulebilmesi
# demek: sinav kurdu ogrenci uzunluga bakip gecer ve soru artik bilgi olcmuyor.
AZAMI_UZUNLUK_IPUCU_ORANI = 0.35
# Ayni kalibin tekrari: govdenin ilk bes kelimesi parti icinde en fazla bu kadar kez gecebilir.
AZAMI_KALIP_TEKRARI = 2


def parti_denetimi(sorular, *, parti_adi="parti"):
    """PARTI DUZEYI denetim: tek tek sorulara bakarak gorulemeyen kusurlar.

    Soru bazli denetim bunlari yakalayamaz, cunku her soru kendi basina kusursuzdur; kusur
    partinin DAGILIMINDA. Pilot uretimde tam olarak bu uc kusur cikti ve mekanik kapiyi
    gectigi icin fark edilmesi ajan incelemesine kalmisti."""
    hatalar, uyarilar = [], []
    n = len(sorular)
    if not n:
        return hatalar, uyarilar

    # 1. Uzunluk ipucu
    en_kisa = en_uzun = 0
    for q in sorular:
        secenekler = [(o or {}).get("text") or "" for o in (q.get("options") or [])
                      if isinstance(o, dict)]
        dogru = next((((o or {}).get("text") or "") for o in (q.get("options") or [])
                      if isinstance(o, dict) and o.get("key") == q.get("correct_answer")), None)
        if dogru is None or len(set(len(s) for s in secenekler)) <= 1:
            continue
        if len(dogru) == min(len(s) for s in secenekler):
            en_kisa += 1
        if len(dogru) == max(len(s) for s in secenekler):
            en_uzun += 1
    for ad, sayi in (("en KISA", en_kisa), ("en UZUN", en_uzun)):
        oran = sayi / n
        if oran > AZAMI_UZUNLUK_IPUCU_ORANI:
            hatalar.append(
                f"{parti_adi}: {sayi}/{n} soruda dogru cevap {ad} secenek (%{oran * 100:.0f}); "
                f"esik %{AZAMI_UZUNLUK_IPUCU_ORANI * 100:.0f}. Soru okunmadan cozulebiliyor.")

    # 2. Turkce aciklama gercekten Turkce mi.
    # DIKKAT: "hic Turkce harf yok" testi YETERSIZ. Aciklamanin basligindaki tek bir kelime
    # ("Cozumu") testi geciyor, govdenin tamami ASCII'ye soyulmus olsa bile. Bu yuzden olcu
    # ASCII'ye inmis Turkce KELIME SAYISI: iki ya da daha fazlasi varsa metin soyulmustur.
    ascii_tr = [q.get("id") for q in sorular
                if ascii_turkce_sayisi(q.get("explanation_tr")) >= 2]
    if ascii_tr:
        hatalar.append(
            f"{parti_adi}: {len(ascii_tr)} sorunun Turkce aciklamasi ASCII'ye indirilmis "
            f"(Turkce harf yok). Ornek: {', '.join(str(k) for k in ascii_tr[:5])}")

    # 3. Kalip tekrari.
    # DIKKAT: yonerge cumlesi ("Which of the following best restates the sentence below?")
    # kategorinin KENDI kalibidir, kusur degil: Restatement sorulari zaten boyle sorulur.
    # Bu yuzden olcum yonergeden SONRAKI icerige yapiliyor; yoksa butun Restatement partileri
    # haksiz yere dusuyordu (ilk olcumde tam olarak bu oldu).
    kaliplar = Counter()
    for q in sorular:
        sozcukler = _normalize(yonergesiz(q.get("question", ""))).split()
        if len(sozcukler) >= 5:
            kaliplar[" ".join(sozcukler[:5])] += 1
    tekrar = {k: v for k, v in kaliplar.items() if v > AZAMI_KALIP_TEKRARI}
    if tekrar:
        toplam = sum(v - AZAMI_KALIP_TEKRARI for v in tekrar.values())
        ornek = sorted(tekrar.items(), key=lambda x: -x[1])[:3]
        hatalar.append(
            f"{parti_adi}: {len(tekrar)} kalip {AZAMI_KALIP_TEKRARI}'den fazla tekrar ediyor "
            f"(fazla {toplam} soru). En siki: " +
            "; ".join(f'"{k[:48]}..." x{v}' for k, v in ornek))

    # 4. Dogru cevap anahtari dagilimi (uyari): bir anahtar %40'i asarsa tahmin avantaji olur.
    anahtar = Counter(q.get("correct_answer") for q in sorular)
    for k, v in anahtar.items():
        if v / n > 0.40:
            uyarilar.append(f"{parti_adi}: dogru cevaplarin %{v / n * 100:.0f}'i {k} secenegi")

    # 4b. KATEGORI BLOGU basina dagilim. Ogrenci bir DOSYA degil bir BOLUM cozuyor: dosya
    # genelinde dengeli gorunen anahtar, tek bir kategori blogunda carpik olabilir. Gercek
    # ornek: bir partinin Cloze blogunun %48'i A, Reading blogunun 21 sorusundan yalnizca
    # 1'i A idi; dosya geneli %26 oldugu icin olcum bunu hic gormuyordu.
    bloklar = {}
    for q in sorular:
        bloklar.setdefault(q.get("category"), []).append(q.get("correct_answer"))
    for kategori, anahtarlar in bloklar.items():
        if len(anahtarlar) < 15:
            continue
        say = Counter(anahtarlar)
        for k, v in say.items():
            if v / len(anahtarlar) > 0.45:
                hatalar.append(
                    f"{parti_adi}: {kategori} blogunda dogru cevaplarin %{v / len(anahtarlar) * 100:.0f}'i "
                    f"{k} secenegi ({v}/{len(anahtarlar)}). Ogrenci bolumu bu egilimle gecer.")
        eksik = [k for k in GECERLI_ANAHTARLAR[:4] if say.get(k, 0) <= 1]
        if eksik and len(anahtarlar) >= 20:
            uyarilar.append(
                f"{parti_adi}: {kategori} blogunda {', '.join(eksik)} secenegi neredeyse hic "
                f"dogru degil ({len(anahtarlar)} soru); o secenegi okumayan ogrenci ceza almiyor")

    # 5. ANAHTAR SIRASI. Dagilimin dengeli olmasi YETMEZ: A,B,C,D,A,B,C,D... dongusu kusursuz
    # dengelidir ama ogrenci ilk dort soruyu cozup gerisini sayarak gecer. Bagimsiz denetciler
    # uretilen partilerde tam olarak bu donguyu buldu, mekanik denetim ise gormuyordu.
    # Olcu: ardisik ciftlerde anahtarin bir sonrakine (A->B->C->D->A) gecme orani. Rastgelede
    # ~%25 olur; %60'i asmasi mekanik bir dongu demektir.
    sirali = [q.get("correct_answer") for q in sorular if q.get("correct_answer") in GECERLI_ANAHTARLAR]
    if len(sirali) >= 12:
        dizi = "ABCD"
        ileri = sum(1 for a, b in zip(sirali, sirali[1:])
                    if a in dizi and b == dizi[(dizi.index(a) + 1) % 4])
        oran = ileri / (len(sirali) - 1)
        if oran > 0.60:
            hatalar.append(
                f"{parti_adi}: anahtar sirasi MEKANIK dongu (ardisik ciftlerin %{oran * 100:.0f}'i "
                f"A->B->C->D sirasini izliyor). Dagilim dengeli olsa bile ogrenci sayarak gecer; "
                f"anahtarlari karistirin.")
        elif oran > 0.45:
            uyarilar.append(
                f"{parti_adi}: anahtar sirasinda dongu egilimi (%{oran * 100:.0f}); rastgele ~%25")

    return hatalar, uyarilar


def denetle(sorular, baglam=(), *, parti_adi="banka"):
    """sorular: denetlenecek liste. baglam: kimlik/kopya karsilastirmasi icin ek liste
    (orn. parti denetlenirken mevcut banka). Doner: (hatalar, uyarilar)."""
    hatalar, uyarilar = [], []
    uniler = _uni_kimlikleri()

    baglam_kimlik = {q.get("id") for q in baglam}
    baglam_govde = defaultdict(set)
    for q in baglam:
        baglam_govde[q.get("university_id")].add(_normalize(q.get("question", "")))

    gorulen_kimlik = {}
    govdeler = defaultdict(dict)

    for i, q in enumerate(sorular):
        yer = f"{parti_adi}[{i}] {q.get('id', '(kimliksiz)')}"

        kimlik = q.get("id")
        if not kimlik or not isinstance(kimlik, str):
            hatalar.append(f"{yer}: kimlik (id) yok")
        else:
            if kimlik in gorulen_kimlik:
                hatalar.append(f"{yer}: kimlik parti icinde tekrar ediyor "
                               f"(ilki {gorulen_kimlik[kimlik]}. sirada)")
            elif kimlik in baglam_kimlik:
                hatalar.append(f"{yer}: kimlik bankada ZATEN VAR")
            gorulen_kimlik[kimlik] = i
            if not re.fullmatch(r"[A-Za-z0-9_.:-]+", kimlik):
                hatalar.append(f"{yer}: kimlikte beklenmeyen karakter")

        uni = q.get("university_id")
        if uniler and uni not in uniler:
            hatalar.append(f"{yer}: universite kimligi taninmiyor: {uni!r}")

        seviye = q.get("level")
        if seviye not in SEVIYELER:
            hatalar.append(f"{yer}: seviye gecersiz: {seviye!r}")

        kategori = q.get("category")
        if kategori not in KATEGORILER:
            hatalar.append(f"{yer}: kategori taninmiyor: {kategori!r}")

        govde = (q.get("question") or "").strip()
        if len(govde) < EN_AZ_SORU:
            hatalar.append(f"{yer}: soru govdesi cok kisa ({len(govde)} karakter)")
        if kategori in ("Grammar", "Cloze Test", "Sentence Completion") and "____" not in govde:
            uyarilar.append(f"{yer}: {kategori} sorusunda bosluk (____) yok")

        # Kopya govde: ayni universite icinde ayni soruyu iki kez sormak.
        norm = _normalize(govde)
        if norm:
            if norm in govdeler[uni]:
                hatalar.append(f"{yer}: ayni universitede KOPYA soru "
                               f"(parti icinde {govdeler[uni][norm]})")
            elif norm in baglam_govde.get(uni, ()):
                hatalar.append(f"{yer}: ayni universitede bankadaki bir soruyla AYNI")
            govdeler[uni][norm] = kimlik

        secenekler = q.get("options")
        if not isinstance(secenekler, list) or not (3 <= len(secenekler) <= 5):
            hatalar.append(f"{yer}: secenek sayisi 3-5 olmali ({secenekler and len(secenekler)})")
            secenekler = secenekler if isinstance(secenekler, list) else []

        anahtarlar, metinler = [], []
        for s in secenekler:
            if not isinstance(s, dict):
                hatalar.append(f"{yer}: secenek sozluk degil")
                continue
            k, t = s.get("key"), (s.get("text") or "").strip()
            if k not in GECERLI_ANAHTARLAR:
                hatalar.append(f"{yer}: secenek anahtari gecersiz: {k!r}")
            if not t:
                hatalar.append(f"{yer}: {k} secenegi bos")
            anahtarlar.append(k)
            metinler.append(_normalize(t))
        if len(set(anahtarlar)) != len(anahtarlar):
            hatalar.append(f"{yer}: secenek anahtarlari tekrar ediyor")
        if anahtarlar and list(anahtarlar) != sorted(a for a in anahtarlar if a):
            uyarilar.append(f"{yer}: secenek anahtarlari sirali degil")
        bos_olmayan = [m for m in metinler if m]
        if len(set(bos_olmayan)) != len(bos_olmayan):
            # Iki secenek ayni ise soru COZULEMEZ: ogrenci dogruyu secse bile hangisi oldugu belirsiz.
            hatalar.append(f"{yer}: iki secenek ayni metni tasiyor")

        dogru = q.get("correct_answer")
        if dogru not in anahtarlar:
            hatalar.append(f"{yer}: correct_answer seceneklerden biri degil: {dogru!r}")

        aciklama = (q.get("explanation_tr") or "").strip()
        if len(aciklama) < EN_AZ_ACIKLAMA:
            hatalar.append(f"{yer}: Turkce aciklama yok ya da cok kisa")
        for alan in ("explanation_tr", "explanation_en", "question", "passage"):
            deger = q.get(alan)
            if isinstance(deger, str) and any(c in deger for c in SAPKA):
                hatalar.append(f"{yer}: {alan} alaninda sapka harf var")
        if aciklama and not re.search(r"[a-zA-ZçğıöşüÇĞIİÖŞÜ]", aciklama):
            hatalar.append(f"{yer}: Turkce aciklama harf icermiyor")

    return hatalar, uyarilar


def ozet(sorular):
    say = Counter(q.get("university_id") for q in sorular)
    return say


def main(argv):
    arglar = [a for a in argv[1:] if not a.startswith("--")]
    bayraklar = {a for a in argv[1:] if a.startswith("--")}
    banka = json.loads(BANKA.read_text(encoding="utf-8"))

    if not arglar:
        hatalar, uyarilar = denetle(banka, parti_adi="banka")
        baslik = f"BANKA ({len(banka)} soru)"
    else:
        parti = json.loads(Path(arglar[0]).read_text(encoding="utf-8"))
        if isinstance(parti, dict):
            parti = parti.get("questions") or parti.get("sorular") or []
        baglam = banka if "--banka" in bayraklar else []
        hatalar, uyarilar = denetle(parti, baglam, parti_adi=Path(arglar[0]).name)
        # Parti duzeyi denetim YALNIZCA parti icin kosar: banka bir parti degil, 11861 sorunun
        # tamaminda kalip tekrari ve uzunluk orani anlamli bir olcu vermiyor.
        ph, pu = parti_denetimi(parti, parti_adi=Path(arglar[0]).name)
        hatalar, uyarilar = hatalar + ph, uyarilar + pu
        baslik = f"PARTI {Path(arglar[0]).name} ({len(parti)} soru)"
        if baglam:
            baslik += " + banka karsilastirmasi"

    print(baslik)
    print(f"  HATA   : {len(hatalar)}")
    print(f"  UYARI  : {len(uyarilar)}")
    for h in hatalar[:60]:
        print("  [HATA ]", h)
    if len(hatalar) > 60:
        print(f"  ... {len(hatalar) - 60} hata daha")
    for u in uyarilar[:20]:
        print("  [UYARI]", u)
    if len(uyarilar) > 20:
        print(f"  ... {len(uyarilar) - 20} uyari daha")
    return 1 if hatalar else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
