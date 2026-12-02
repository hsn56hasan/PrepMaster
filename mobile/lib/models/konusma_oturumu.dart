/// KONUSMA ALISTIRMASI modelleri: ogrencinin yapay zekayla sesli konusmasi.
///
/// Sunucu sozlesmesi: /api/speaking/chat/{start,turn,{id}/finish,{id}}
/// Dokum SUNUCUDA tutuluyor; buradaki turlar yalnizca ekrani cizmek icin.
library;

class KonusmaTuru {
  /// 'robot' ya da 'ogrenci'
  final String rol;
  final String metin;

  const KonusmaTuru({required this.rol, required this.metin});

  bool get robotMu => rol == 'robot';

  factory KonusmaTuru.fromJson(Map<String, dynamic> json) => KonusmaTuru(
        rol: (json['rol'] as String?) ?? 'robot',
        metin: (json['metin'] as String?) ?? '',
      );
}

/// Konusmanin baslangici: robotun ilk sozu ve (sinav kipinde) gorev.
class KonusmaBaslangici {
  final String oturumId;
  final String kip; // 'exam' | 'chat'
  final String seviye;
  final String robotMetni;
  final int azamiTur;
  final bool evrenBagli;

  /// Sinav kipinde gorev bilgisi; serbest sohbette null.
  final String? gorevBasligi;
  final String? gorevYonergesi;
  final int hazirlikSn;
  final int konusmaSn;

  const KonusmaBaslangici({
    required this.oturumId,
    required this.kip,
    required this.seviye,
    required this.robotMetni,
    required this.azamiTur,
    required this.evrenBagli,
    this.gorevBasligi,
    this.gorevYonergesi,
    this.hazirlikSn = 60,
    this.konusmaSn = 120,
  });

  factory KonusmaBaslangici.fromJson(Map<String, dynamic> json) {
    final gorev = json['task'] as Map<String, dynamic>?;
    return KonusmaBaslangici(
      oturumId: (json['session_id'] as String?) ?? '',
      kip: (json['mode'] as String?) ?? 'chat',
      seviye: (json['level'] as String?) ?? 'B2',
      robotMetni: (json['robot_text'] as String?) ?? '',
      azamiTur: (json['max_turns'] as num?)?.toInt() ?? 12,
      evrenBagli: json['evren_connected'] == true,
      gorevBasligi: gorev == null ? null : (gorev['title'] as String?),
      gorevYonergesi: gorev == null ? null : (gorev['instructions_tr'] as String?),
      hazirlikSn: (gorev?['prep_time_seconds'] as num?)?.toInt() ?? 60,
      konusmaSn: (gorev?['speak_time_seconds'] as num?)?.toInt() ?? 120,
    );
  }
}

/// Bir turun sonucu: robotun karsiligi ve sayaclar.
class KonusmaTurYaniti {
  final String robotMetni;

  /// true ise EVREN'e ulasilamadi ve robot hazir bir cumleyle devam etti.
  /// Konusma KOPMUYOR: ogrenci mikrofona konustu ve karsilik bekliyor.
  final bool yedek;
  final int turSayisi;
  final int azamiTur;
  final int kelimeSayisi;

  /// Puanlama icin yeterli soz soylendi mi (altinda gunluk hak harcanmaz).
  final bool puanlanabilir;
  final bool sinirDoldu;

  const KonusmaTurYaniti({
    required this.robotMetni,
    required this.yedek,
    required this.turSayisi,
    required this.azamiTur,
    required this.kelimeSayisi,
    required this.puanlanabilir,
    required this.sinirDoldu,
  });

  factory KonusmaTurYaniti.fromJson(Map<String, dynamic> json) => KonusmaTurYaniti(
        robotMetni: (json['robot_text'] as String?) ?? '',
        yedek: json['fallback'] == true,
        turSayisi: (json['turn_count'] as num?)?.toInt() ?? 0,
        azamiTur: (json['max_turns'] as num?)?.toInt() ?? 12,
        kelimeSayisi: (json['word_count'] as num?)?.toInt() ?? 0,
        puanlanabilir: json['can_score'] == true,
        sinirDoldu: json['limit_reached'] == true,
      );
}

/// Konusmanin puani.
class KonusmaPuani {
  final int genelPuan;
  final bool gecti;
  final String cefr;
  final int kelimeSayisi;
  final double konusmaHizi;

  /// EVREN puanladiysa dolu; kural tabanli yolda bos olabilir.
  final int? akicilik;
  final int? telaffuz;
  final int? kelime;
  final int? dilbilgisi;

  final List<String> gucluYonler;
  final List<String> gelistirilecekler;

  /// "soyledigin -> daha iyisi" ciftleri.
  final List<KonusmaDuzeltmesi> duzeltmeler;

  const KonusmaPuani({
    required this.genelPuan,
    required this.gecti,
    required this.cefr,
    required this.kelimeSayisi,
    required this.konusmaHizi,
    this.akicilik,
    this.telaffuz,
    this.kelime,
    this.dilbilgisi,
    this.gucluYonler = const [],
    this.gelistirilecekler = const [],
    this.duzeltmeler = const [],
  });

  bool get olcutlerVar =>
      akicilik != null && telaffuz != null && kelime != null && dilbilgisi != null;

  factory KonusmaPuani.fromJson(Map<String, dynamic> json) {
    List<String> dizi(String anahtar) =>
        ((json[anahtar] as List?) ?? const []).map((e) => e.toString()).toList();
    return KonusmaPuani(
      genelPuan: (json['overall_score'] as num?)?.toInt() ?? 0,
      gecti: json['is_passing'] == true,
      // EVREN 'estimated_cefr', kural tabanli puanlayici 'cefr_level' donduruyor.
      cefr: (json['estimated_cefr'] as String?) ?? (json['cefr_level'] as String?) ?? '-',
      kelimeSayisi: (json['word_count'] as num?)?.toInt() ?? 0,
      konusmaHizi: (json['speaking_rate_wpm'] as num?)?.toDouble() ?? 0.0,
      akicilik: (json['fluency_score'] as num?)?.toInt(),
      telaffuz: (json['pronunciation_score'] as num?)?.toInt(),
      kelime: (json['lexical_score'] as num?)?.toInt(),
      dilbilgisi: (json['grammar_score'] as num?)?.toInt(),
      gucluYonler: dizi('strengths_tr'),
      gelistirilecekler: dizi('improvements_tr'),
      duzeltmeler: ((json['corrections'] as List?) ?? const [])
          .whereType<Map>()
          .map((e) => KonusmaDuzeltmesi.fromJson(Map<String, dynamic>.from(e)))
          .toList(),
    );
  }
}

/// Durum sorgusunun sonucu. `durum` null ise istek basarisiz oldu ve `durumKodu` nedenini
/// soyluyor:
///   404 / 401 -> KALICI: oturum yok, baskasina ait ya da oturum dustu; yeniden denemenin
///                anlami yok.
///   429       -> HIZ SINIRI: gecici. "Bos deneme" sayilmamali; yazma tarafinda bunu saymak
///                ayni cikis IP'si arkasindaki ogrencinin odenmis sonucunu kaybettiriyordu.
///   5xx / 0   -> gecici sunucu ya da ag hatasi.
class KonusmaDurumYaniti {
  final KonusmaDurumu? durum;
  final int durumKodu; // 0 = ag hatasi ya da zaman asimi

  const KonusmaDurumYaniti({this.durum, this.durumKodu = 0});

  bool get kalici => durumKodu == 404 || durumKodu == 401;
  bool get hizSiniri => durumKodu == 429;
}

class KonusmaDuzeltmesi {
  final String soylenen;
  final String dahaIyisi;

  const KonusmaDuzeltmesi({required this.soylenen, required this.dahaIyisi});

  factory KonusmaDuzeltmesi.fromJson(Map<String, dynamic> json) => KonusmaDuzeltmesi(
        soylenen: (json['said'] as String?) ?? '',
        dahaIyisi: (json['better'] as String?) ?? '',
      );
}

/// Oturumun o andaki hali (bitirme ve durum sorgusu ayni bicimi donuyor).
class KonusmaDurumu {
  final String oturumId;

  /// 'active' | 'scoring' | 'done' | 'failed'
  final String durum;

  /// 'evren' | 'rules' | ''
  final String puanlayici;
  final int turSayisi;
  final bool puanlamaSuruyor;
  final KonusmaPuani? puan;
  final int hakKullanilan;
  final int hakSiniri;

  const KonusmaDurumu({
    required this.oturumId,
    required this.durum,
    required this.puanlayici,
    required this.turSayisi,
    required this.puanlamaSuruyor,
    this.puan,
    this.hakKullanilan = 0,
    this.hakSiniri = 0,
  });

  bool get evrenPuani => puanlayici == 'evren';
  bool get bitti => durum == 'done' || durum == 'failed';

  factory KonusmaDurumu.fromJson(Map<String, dynamic> json) {
    final sonuc = json['result'] as Map<String, dynamic>?;
    final hak = json['daily_quota'] as Map<String, dynamic>?;
    return KonusmaDurumu(
      oturumId: (json['session_id'] as String?) ?? '',
      durum: (json['status'] as String?) ?? 'active',
      puanlayici: (json['scorer'] as String?) ?? '',
      turSayisi: (json['turn_count'] as num?)?.toInt() ?? 0,
      puanlamaSuruyor: json['scoring_pending'] == true,
      puan: (sonuc == null || sonuc.isEmpty) ? null : KonusmaPuani.fromJson(sonuc),
      hakKullanilan: (hak?['used'] as num?)?.toInt() ?? 0,
      hakSiniri: (hak?['limit'] as num?)?.toInt() ?? 0,
    );
  }
}
