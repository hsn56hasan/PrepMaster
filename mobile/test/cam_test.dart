// Cam katmanının yerinde durduğunu kollar (03.12). Bozulursa tasarım
// sessizce eski opak haline dönmesin.
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:prep_master/theme/app_theme.dart';
import 'package:prep_master/theme/cam.dart';

void main() {
  group('Cam katmanı', () {
    test('zemin iki kipte de perde ve lekelerle geliyor', () {
      for (final karanlik in [false, true]) {
        final zemin = Cam.zemin(karanlik) as BoxDecoration;
        final gecis = zemin.gradient as LinearGradient;
        expect(gecis.colors.length, 3);
        for (final renk in gecis.colors) {
          expect(renk.a, 1.0, reason: 'perde opak olmalı');
        }
        expect(Cam.lekeler(karanlik), isNotEmpty);
        for (final leke in Cam.lekeler(karanlik)) {
          expect(leke.renk.a, lessThan(1.0), reason: 'leke saydam olmalı');
        }
      }
    });

    test('yüzeyler saydam, kip pencereleri daha yoğun', () {
      expect(Cam.yuzeyAcik.a, lessThan(1.0));
      expect(Cam.yuzeyKoyu.a, lessThan(1.0));
      expect(Cam.icerik.a, lessThan(1.0));
      // Okunurluk sırası: kart < yoğun yüzey < kip penceresi
      expect(Cam.yuzeyAcik.a, lessThan(Cam.yogunAcik.a));
      expect(Cam.yogunAcik.a, lessThan(Cam.kipAcik.a));
      expect(Cam.yuzeyKoyu.a, lessThan(Cam.kipKoyu.a));
    });

    test('tema zemini saydam bırakıyor, kartı cam yapıyor', () {
      for (final tema in [AppTheme.lightTheme, AppTheme.darkTheme]) {
        expect(tema.scaffoldBackgroundColor, Colors.transparent);
        expect(tema.appBarTheme.backgroundColor, Colors.transparent);
        expect(tema.cardTheme.color!.a, lessThan(1.0));
        expect(tema.dialogTheme.backgroundColor!.a, lessThan(1.0));
      }
    });

    testWidgets('CamZemin perdeyi seriyor, cam yüzey altını bulanıklaştırıyor',
        (tester) async {
      await tester.pumpWidget(
        MaterialApp(
          theme: AppTheme.lightTheme,
          builder: (context, child) =>
              CamZemin(child: child ?? const SizedBox.shrink()),
          home: const Scaffold(
            body: CamYuzey(
              bulanik: true,
              padding: EdgeInsets.all(12),
              child: Text('cam'),
            ),
          ),
        ),
      );

      expect(find.byType(CamZemin), findsOneWidget);
      expect(find.byType(BackdropFilter), findsOneWidget);
      expect(find.text('cam'), findsOneWidget);

      // Perde gerçekten boyanıyor mu: CamZemin'in kendi süslemesi renk geçişi.
      final kutu = tester.widget<DecoratedBox>(
        find
            .descendant(
              of: find.byType(CamZemin),
              matching: find.byType(DecoratedBox),
            )
            .first,
      );
      expect((kutu.decoration as BoxDecoration).gradient, isNotNull);
    });
  });
}
