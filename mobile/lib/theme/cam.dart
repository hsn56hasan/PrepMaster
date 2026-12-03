import 'dart:ui';

import 'package:flutter/material.dart';

/// Cam katmanı: web panelindeki `static/css/cam.css` dosyasının Dart karşılığı.
///
/// Fikir aynı: ekranın altında tek bir sabit renk perdesi durur, bütün yüzeyler
/// (kart, çubuk, kip penceresi) o perdenin üstünde saydam cam gibi yüzer.
///
/// Uygulamaya iki yerden bağlanır:
///   1. `main.dart` içindeki `MaterialApp.builder` -> [CamZemin] perdeyi serer,
///   2. `app_theme.dart` -> scaffold/appBar/card/dialog renklerini buradan alır.
///
/// Geri almak gerekirse: `MaterialApp.builder` satırını kaldırıp
/// `app_theme.dart` içindeki `Cam.*` çağrılarını eski sabit renklere çevirmek
/// yeterli; başka hiçbir ekrana dokunulmuş değil.
class Cam {
  const Cam._();

  static bool karanlik(BuildContext c) =>
      Theme.of(c).brightness == Brightness.dark;

  // ---------- Yüzey renkleri ----------
  // Alfa değerleri cam.css ile birebir: .40 / .64 / .22 / .88
  // Açık kip: beyaz cam. Koyu kip: koyu yeşil cam.

  /// Olağan kart ve panel yüzeyi (cam.css: --cam-yuzey).
  static const Color yuzeyAcik = Color(0x66FFFFFF);
  static const Color yuzeyKoyu = Color(0x66152A22);

  /// Çubuk ve düğme gibi okunur kalması gereken yüzeyler (--cam-yuzey-yogun).
  static const Color yogunAcik = Color(0xA3FFFFFF);
  static const Color yogunKoyu = Color(0xA311221C);

  /// Kartın içindeki iç kutular: kendi zeminine göre hafif bir ton (--cam-yuzey-ic).
  static const Color icAcik = Color(0x38FFFFFF);
  static const Color icKoyu = Color(0x0DFFFFFF);

  /// Kip pencereleri perdenin üstünde durur, bu yüzden daha opak (--cam-yuzey-kip).
  static const Color kipAcik = Color(0xE0FFFFFF);
  static const Color kipKoyu = Color(0xE611221C);

  /// Cam kenarı: açık kipte parlak beyaz çizgi, koyu kipte ince ışık.
  static const Color kenarAcik = Color(0xC7FFFFFF);
  static const Color kenarKoyu = Color(0x1AFFFFFF);

  /// Koyu kipi hiç uygulamayan ekranlar için (dinleme, konuşma, yazma, deneme,
  /// sonuç, analiz...): yazı renkleri orada sabit koyu olduğu için cam da sabit
  /// açık kalmalı, yoksa yazı kaybolur. Koyu perdenin üstünde de okunur kalsın
  /// diye olağan kart camından bir tık yoğun.
  static const Color icerik = Color(0xA3FFFFFF);

  /// Aynı ekranların alt çubukları ve açılır sayfaları: en yoğun açık cam.
  static const Color icerikKip = Color(0xE0FFFFFF);

  static Color yuzey(BuildContext c) => karanlik(c) ? yuzeyKoyu : yuzeyAcik;
  static Color yogun(BuildContext c) => karanlik(c) ? yogunKoyu : yogunAcik;
  static Color ic(BuildContext c) => karanlik(c) ? icKoyu : icAcik;
  static Color kip(BuildContext c) => karanlik(c) ? kipKoyu : kipAcik;
  static Color kenar(BuildContext c) => karanlik(c) ? kenarKoyu : kenarAcik;

  /// Yüzen pencere gölgesi. Koyu kipte gölge yerine kenar ışığı iş görür.
  static List<BoxShadow> golge(BuildContext c) => karanlik(c)
      ? const [
          BoxShadow(
            color: Color(0x40000000),
            blurRadius: 24,
            spreadRadius: -12,
            offset: Offset(0, 10),
          ),
        ]
      : const [
          BoxShadow(
            color: Color(0x140B1A15),
            blurRadius: 10,
            spreadRadius: -5,
            offset: Offset(0, 2),
          ),
          BoxShadow(
            color: Color(0x380B1A15),
            blurRadius: 44,
            spreadRadius: -24,
            offset: Offset(0, 18),
          ),
        ];

  /// Bulanıklık yarıçapı. Telefonda her kartın altına ayrı bir [BackdropFilter]
  /// koymak pahalıya geliyor; bu yüzden bulanıklık yalnızca altından içerik
  /// geçen yüzeylerde (alt çubuk, kip penceresi) kullanılır. Kartlar saydam
  /// dolguyla yetinir: perde düz bir renk geçişi olduğu için gözle fark edilmez.
  static const double bulanik = 18;
  static const double bulanikHafif = 10;

  static const BorderRadius kose = BorderRadius.all(Radius.circular(18));

  // ---------- Perde ----------

  /// Sayfanın altındaki sabit renk perdesi (cam.css: --cam-zemin).
  /// Markanın zümrüt ve adaçayı tonları birkaç yumuşak lekede dağılır.
  static Decoration zemin(bool karanlikKip) {
    return BoxDecoration(
      gradient: LinearGradient(
        begin: Alignment.topCenter,
        end: Alignment.bottomCenter,
        colors: karanlikKip
            ? const [Color(0xFF06100D), Color(0xFF0B1A15), Color(0xFF0E211A)]
            : const [Color(0xFFE9EEE7), Color(0xFFDDE6DE), Color(0xFFE8EBE2)],
        stops: const [0, .54, 1],
      ),
    );
  }

  /// Perdenin üstündeki renk lekeleri. Açık ve koyu kipte aynı yerler,
  /// ayrı yoğunluklar.
  static List<CamLeke> lekeler(bool karanlikKip) => karanlikKip
      ? const [
          CamLeke(Alignment(-0.88, -1.20), 1.5, Color(0x4D059669)),
          CamLeke(Alignment(1.00, -0.96), 1.3, Color(0x3D6FA287)),
          CamLeke(Alignment(0.28, 1.24), 1.6, Color(0x40064E3B)),
        ]
      : const [
          CamLeke(Alignment(-0.88, -1.20), 1.5, Color(0x4D059669)),
          CamLeke(Alignment(1.00, -0.96), 1.3, Color(0x526FA287)),
          CamLeke(Alignment(0.28, 1.24), 1.6, Color(0x3D059669)),
          CamLeke(Alignment(-0.52, 0.16), 1.1, Color(0x29E3C489)),
        ];
}

/// Perdedeki tek bir renk lekesi: merkez, yarıçap, renk.
class CamLeke {
  final Alignment merkez;
  final double yaricap;
  final Color renk;
  const CamLeke(this.merkez, this.yaricap, this.renk);
}

/// Bütün uygulamanın altına serilen perde. `MaterialApp.builder` içinde
/// kullanılır, böylece açılan her sayfa ve kip penceresi aynı zemini paylaşır.
class CamZemin extends StatelessWidget {
  final Widget child;
  const CamZemin({super.key, required this.child});

  @override
  Widget build(BuildContext context) {
    final karanlikKip = Theme.of(context).brightness == Brightness.dark;
    return DecoratedBox(
      decoration: Cam.zemin(karanlikKip),
      child: Stack(
        children: [
          // Lekeler perdenin bir parçası: dokunulmaz ve yeniden boyanmaz.
          for (final leke in Cam.lekeler(karanlikKip))
            Positioned.fill(
              child: IgnorePointer(
                child: DecoratedBox(
                  decoration: BoxDecoration(
                    gradient: RadialGradient(
                      center: leke.merkez,
                      radius: leke.yaricap,
                      colors: [leke.renk, leke.renk.withAlpha(0)],
                      stops: const [0, .62],
                    ),
                  ),
                ),
              ),
            ),
          child,
        ],
      ),
    );
  }
}

/// Yüzen cam pencere: saydam dolgu, parlak kenar, yumuşak gölge.
/// Altından içerik geçen yüzeylerde [bulanik] açılır.
class CamYuzey extends StatelessWidget {
  final Widget child;
  final EdgeInsetsGeometry? padding;
  final BorderRadius kose;
  final bool bulanik;
  final bool yogun;

  const CamYuzey({
    super.key,
    required this.child,
    this.padding,
    this.kose = Cam.kose,
    this.bulanik = false,
    this.yogun = false,
  });

  @override
  Widget build(BuildContext context) {
    final govde = Container(
      padding: padding,
      decoration: BoxDecoration(
        color: yogun ? Cam.yogun(context) : Cam.yuzey(context),
        borderRadius: kose,
        border: Border.all(color: Cam.kenar(context)),
      ),
      child: child,
    );
    return DecoratedBox(
      decoration: BoxDecoration(
        borderRadius: kose,
        boxShadow: Cam.golge(context),
      ),
      child: ClipRRect(
        borderRadius: kose,
        child: bulanik
            ? BackdropFilter(
                filter: ImageFilter.blur(
                  sigmaX: Cam.bulanik,
                  sigmaY: Cam.bulanik,
                ),
                child: govde,
              )
            : govde,
      ),
    );
  }
}
