// KONUSAN YAPAY ZEKA (mobil taraf).
//
// Dongu: ogrenci mikrofona konusur -> DinlemeServisi sesi METNE cevirir -> sunucu -> EVREN
// -> SpeechService robotun yanitini seslendirir. SES KAYDI SUNUCUYA HIC GITMIYOR.
//
// Bu testler su guvenceleri kilitler:
//   1. Sunucu yanitlarinin ayristirilmasi (EVREN puani ve kural tabanli puan AYRI alan
//      adlari kullaniyor: estimated_cefr / cefr_level).
//   2. Durum sorgusunda KALICI (404/401) ile GECICI (429, 5xx, ag) hatanin ayrilmasi.
//      Yazma tarafinda 429'u "bos deneme" saymak odenmis sonucu kaybettiriyordu.
//   3. Ekran akisi: robotun ilk sozu cizilir ve SESLENDIRILIR, ogrencinin turu balona
//      girer, bitirince puan karti cikar.
//   4. Tanima motoru yoksa ekran KAPANMAZ: yazma alani acilir.
// Hicbir test mikrofona ya da aga dokunmaz: DinlemeServisi.debugSahte ve
// SpeechService.debugOverride ile sahte motor kullanilir.
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:prep_master/models/konusma_oturumu.dart';
import 'package:prep_master/services/api_service.dart';
import 'package:prep_master/screens/konusma_chat_screen.dart';
import 'package:prep_master/services/dinleme_servisi.dart';
import 'package:prep_master/services/speech_service.dart';

/// Mikrofon yerine gecen sahte motor: verilen metni "taninmis" sayar.
class _SahteDinleme implements DinlemeSahtesi {
  _SahteDinleme({this.hazirMi = true, this.duyulan = 'I take the metro every morning.'});

  final bool hazirMi;
  final String duyulan;
  int baslatmaSayisi = 0;

  @override
  Future<bool> hazirla() async => hazirMi;

  @override
  Future<bool> baslat(ValueNotifier<String> metin, ValueNotifier<bool> dinliyor) async {
    if (!hazirMi) return false;
    baslatmaSayisi++;
    metin.value = duyulan;
    dinliyor.value = true;
    return true;
  }

  @override
  String durdur(ValueNotifier<String> metin) {
    final s = metin.value;
    metin.value = '';
    return s;
  }
}

/// Sunucu yerine gecen sahte: ekranin butun akisi aga cikmadan denenebilsin.
/// Gercek ApiService'i kullanmak, `.timeout` zamanlayicisini test bittikten sonra
/// askida birakiyordu ("A Timer is still pending").
class _SahteKonusmaApi implements KonusmaApiSahtesi {
  _SahteKonusmaApi({this.yedek = false, this.sinav = false});

  final bool yedek;
  final bool sinav;
  int turSayisi = 0;

  @override
  Future<KonusmaBaslangici?> baslat({
    required String kip,
    String? gorevId,
    String seviye = 'B2',
  }) async =>
      KonusmaBaslangici.fromJson({
        'session_id': 'test0001test0002',
        'mode': kip,
        'level': seviye,
        'robot_text': sinav ? 'Let us begin. Describe the problem.' : 'Hi! What did you do today?',
        'max_turns': 12,
        'evren_connected': true,
        'task': sinav
            ? {
                'id': gorevId ?? 'spk_x',
                'title': 'Urban transport',
                'instructions_tr': 'Sehrin ulasim sorununu anlat.',
                'prep_time_seconds': 60,
                'speak_time_seconds': 120,
              }
            : null,
      });

  @override
  Future<KonusmaTurYaniti?> tur(String oturumId, String metin) async {
    turSayisi++;
    return KonusmaTurYaniti.fromJson({
      'robot_text': yedek
          ? 'Thank you. Could you say a little more about that, with an example?'
          : 'How long does that take you each morning?',
      'fallback': yedek,
      'turn_count': turSayisi,
      'max_turns': 12,
      'word_count': turSayisi * 30,
      'can_score': turSayisi >= 2,
      'limit_reached': false,
    });
  }

  @override
  Future<KonusmaDurumu?> bitir(String oturumId) async => KonusmaDurumu.fromJson(const {
        'session_id': 'test0001test0002',
        'status': 'done',
        'scorer': 'evren',
        'turn_count': 2,
        'scoring_pending': false,
        'daily_quota': {'used': 1, 'limit': 30},
        'result': {
          'overall_score': 74,
          'is_passing': true,
          'estimated_cefr': 'C1 (Mastery)',
          'fluency_score': 20,
          'pronunciation_score': 18,
          'lexical_score': 17,
          'grammar_score': 19,
          'word_count': 150,
          'speaking_rate_wpm': 125,
          'strengths_tr': ['Akicilik iyi.'],
          'improvements_tr': ['Baglac cesitlendir.'],
          'corrections': [
            {'said': 'I am go', 'better': 'I am going'}
          ],
        },
      });

  @override
  Future<KonusmaDurumYaniti> durum(String oturumId) async =>
      KonusmaDurumYaniti(durum: await bitir(oturumId), durumKodu: 200);
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  group('Model: konusma baslangici', () {
    test('serbest sohbet yanitini okur', () {
      final b = KonusmaBaslangici.fromJson(const {
        'session_id': 'abc123',
        'mode': 'chat',
        'level': 'B2',
        'robot_text': 'Hi! What did you do today?',
        'max_turns': 12,
        'evren_connected': true,
        'task': null,
      });
      expect(b.oturumId, 'abc123');
      expect(b.kip, 'chat');
      expect(b.robotMetni, contains('What did you do'));
      expect(b.evrenBagli, isTrue);
      expect(b.gorevYonergesi, isNull);
    });

    test('sinav provasinda gorev alanlarini okur', () {
      final b = KonusmaBaslangici.fromJson(const {
        'session_id': 'def456',
        'mode': 'exam',
        'level': 'C1',
        'robot_text': 'Let us begin.',
        'max_turns': 12,
        'evren_connected': false,
        'task': {
          'id': 'spk_x',
          'title': 'Urban transport',
          'instructions_tr': 'Sehrin ulasim sorununu anlat.',
          'prep_time_seconds': 45,
          'speak_time_seconds': 150,
        },
      });
      expect(b.kip, 'exam');
      expect(b.gorevBasligi, 'Urban transport');
      expect(b.gorevYonergesi, contains('ulasim'));
      expect(b.hazirlikSn, 45);
      expect(b.konusmaSn, 150);
      expect(b.evrenBagli, isFalse);
    });
  });

  group('Model: tur yaniti', () {
    test('yedek yol isaretlenir', () {
      final y = KonusmaTurYaniti.fromJson(const {
        'robot_text': 'Thank you. Could you say more?',
        'fallback': true,
        'turn_count': 3,
        'max_turns': 12,
        'word_count': 58,
        'can_score': true,
        'limit_reached': false,
      });
      expect(y.yedek, isTrue, reason: 'EVREN dustugunde ekran bunu soylemeli');
      expect(y.turSayisi, 3);
      expect(y.puanlanabilir, isTrue);
      expect(y.sinirDoldu, isFalse);
    });

    test('eksik alanlarda guvenli varsayilan', () {
      final y = KonusmaTurYaniti.fromJson(const {'robot_text': 'ok'});
      expect(y.yedek, isFalse);
      expect(y.turSayisi, 0);
      expect(y.azamiTur, 12);
      expect(y.puanlanabilir, isFalse);
    });
  });

  group('Model: puan', () {
    test('EVREN puani: dort olcut ve duzeltmeler', () {
      final d = KonusmaDurumu.fromJson(const {
        'session_id': 'abc',
        'status': 'done',
        'scorer': 'evren',
        'turn_count': 4,
        'scoring_pending': false,
        'daily_quota': {'used': 2, 'limit': 30},
        'result': {
          'overall_score': 74,
          'is_passing': true,
          'estimated_cefr': 'C1 (Mastery)',
          'fluency_score': 20,
          'pronunciation_score': 18,
          'lexical_score': 17,
          'grammar_score': 19,
          'word_count': 150,
          'speaking_rate_wpm': 125,
          'strengths_tr': ['Akicilik iyi.'],
          'improvements_tr': ['Baglac cesitlendir.'],
          'corrections': [
            {'said': 'I am go', 'better': 'I am going'}
          ],
        },
      });
      expect(d.evrenPuani, isTrue);
      expect(d.bitti, isTrue);
      expect(d.puan!.genelPuan, 74);
      expect(d.puan!.olcutlerVar, isTrue);
      expect(d.puan!.cefr, 'C1 (Mastery)');
      expect(d.puan!.duzeltmeler.single.dahaIyisi, 'I am going');
      expect(d.hakKullanilan, 2);
    });

    test('kural tabanli puan: cefr_level alanini okur ve olcutler bos kalir', () {
      // Kural tabanli puanlayici 'cefr_level' donduruyor, EVREN 'estimated_cefr'.
      // Ikisi de okunmali, yoksa ekran "-" gosterir.
      final d = KonusmaDurumu.fromJson(const {
        'session_id': 'abc',
        'status': 'failed',
        'scorer': 'rules',
        'scoring_pending': false,
        'result': {
          'overall_score': 58,
          'is_passing': false,
          'cefr_level': 'B1',
          'word_count': 60,
          'speaking_rate_wpm': 95,
          'strengths_tr': ['Konuyu anladin.'],
          'improvements_tr': ['Daha uzun konus.'],
        },
      });
      expect(d.evrenPuani, isFalse);
      expect(d.bitti, isTrue);
      expect(d.puan!.cefr, 'B1');
      expect(d.puan!.olcutlerVar, isFalse, reason: 'kural tabanli yolda dort olcut yok');
      expect(d.puan!.genelPuan, 58);
    });

    test('puanlama suruyorsa puan yok', () {
      final d = KonusmaDurumu.fromJson(const {
        'session_id': 'abc',
        'status': 'scoring',
        'scorer': '',
        'scoring_pending': true,
        'result': <String, dynamic>{},
      });
      expect(d.puanlamaSuruyor, isTrue);
      expect(d.bitti, isFalse);
      expect(d.puan, isNull);
    });
  });

  group('Durum sorgusu: kalici ve gecici hata ayrimi', () {
    test('404 ve 401 kalici', () {
      expect(const KonusmaDurumYaniti(durumKodu: 404).kalici, isTrue);
      expect(const KonusmaDurumYaniti(durumKodu: 401).kalici, isTrue);
    });

    test('429 gecici ve hiz siniri', () {
      const y = KonusmaDurumYaniti(durumKodu: 429);
      expect(y.kalici, isFalse);
      expect(y.hizSiniri, isTrue,
          reason: '429 "bos deneme" sayilmamali: odenmis puani kaybettirir');
    });

    test('5xx ve ag hatasi gecici', () {
      for (final kod in [0, 500, 503]) {
        final y = KonusmaDurumYaniti(durumKodu: kod);
        expect(y.kalici, isFalse, reason: 'kod $kod');
        expect(y.hizSiniri, isFalse, reason: 'kod $kod');
      }
    });
  });

  group('Ekran akisi', () {
    final seslendirilen = <String>[];

    setUp(() {
      seslendirilen.clear();
      SpeechService.debugOverride = (metin, {required slow}) async {
        seslendirilen.add(metin);
        return true;
      };
    });

    tearDown(() {
      SpeechService.debugOverride = null;
      DinlemeServisi.debugSahte = null;
      ApiService.konusmaDebugSahte = null;
    });

    testWidgets('robotun ilk sozu cizilir ve SESLENDIRILIR', (tester) async {
      DinlemeServisi.debugSahte = _SahteDinleme();
      ApiService.konusmaDebugSahte = _SahteKonusmaApi();
      await tester.pumpWidget(const MaterialApp(
        home: KonusmaChatScreen(kip: 'chat', seviye: 'B2'),
      ));
      await tester.pumpAndSettle();
      expect(find.textContaining('What did you do today'), findsOneWidget);
      expect(find.text('YAPAY ZEKA'), findsOneWidget);
      expect(seslendirilen, contains('Hi! What did you do today?'),
          reason: 'robotun sozu sesli okunmali, yoksa konusma alistirmasi olmaz');
      expect(find.text('Konusmaya basla'), findsOneWidget);
    });

    testWidgets('mikrofon turu: ogrencinin sozu balona girer, robot cevaplar',
        (tester) async {
      DinlemeServisi.debugSahte =
          _SahteDinleme(duyulan: 'I take the metro every morning.');
      ApiService.konusmaDebugSahte = _SahteKonusmaApi();
      await tester.pumpWidget(const MaterialApp(
        home: KonusmaChatScreen(kip: 'chat', seviye: 'B2'),
      ));
      await tester.pumpAndSettle();

      // Birinci dokunus dinlemeyi baslatir, ikincisi gonderir.
      await tester.tap(find.byKey(const Key('konusma_mikrofon')));
      await tester.pumpAndSettle();
      expect(find.text('Bitirdim, gonder'), findsOneWidget);
      await tester.tap(find.byKey(const Key('konusma_mikrofon')));
      await tester.pumpAndSettle();

      expect(find.textContaining('I take the metro every morning'), findsOneWidget);
      expect(find.text('SEN'), findsOneWidget);
      expect(find.textContaining('How long does that take'), findsOneWidget);
      expect(seslendirilen.last, contains('How long does that take'));
    });

    testWidgets('bitirince puan karti cikar', (tester) async {
      DinlemeServisi.debugSahte = _SahteDinleme();
      ApiService.konusmaDebugSahte = _SahteKonusmaApi();
      await tester.pumpWidget(const MaterialApp(
        home: KonusmaChatScreen(kip: 'chat', seviye: 'B2'),
      ));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('konusma_bitir')));
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('konusma_sonuc')), findsOneWidget);
      expect(find.textContaining('Konusma Puani: 74'), findsOneWidget);
      expect(find.textContaining('EVREN dil modeli'), findsOneWidget);
      expect(find.text('20 / 25'), findsOneWidget);
      expect(find.textContaining('I am going', findRichText: true), findsOneWidget,
          reason: 'duzeltmeler RichText icinde ciziliyor');
    });

    testWidgets('EVREN dustugunde konusma kopmaz, uyari gorunur', (tester) async {
      DinlemeServisi.debugSahte = _SahteDinleme();
      ApiService.konusmaDebugSahte = _SahteKonusmaApi(yedek: true);
      await tester.pumpWidget(const MaterialApp(
        home: KonusmaChatScreen(kip: 'chat', seviye: 'B2'),
      ));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('konusma_mikrofon')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('konusma_mikrofon')));
      await tester.pumpAndSettle();
      expect(find.textContaining('hazir bir cumleyle devam etti'), findsOneWidget);
      // Robot yine konusmus olmali: ogrenci mikrofona konustu, karsilik bekliyor.
      expect(seslendirilen.length, greaterThanOrEqualTo(2));
    });

    testWidgets('tanima motoru yoksa yazma alani acilir', (tester) async {
      DinlemeServisi.debugSahte = _SahteDinleme(hazirMi: false);
      ApiService.konusmaDebugSahte = _SahteKonusmaApi();
      await tester.pumpWidget(const MaterialApp(
        home: KonusmaChatScreen(kip: 'chat', seviye: 'B2'),
      ));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('konusma_yazma_alani')), findsOneWidget,
          reason: 'motor yoksa ekran kapanmamali, yazma yolu acilmali');
      expect(find.text('Gonder'), findsOneWidget);
      expect(find.textContaining('Soyledigini yazarak'), findsOneWidget);
    });

    testWidgets('sinav provasinda gorev yonergesi gosterilir', (tester) async {
      DinlemeServisi.debugSahte = _SahteDinleme();
      ApiService.konusmaDebugSahte = _SahteKonusmaApi(sinav: true);
      await tester.pumpWidget(const MaterialApp(
        home: KonusmaChatScreen(kip: 'exam', gorevId: 'spk_x', seviye: 'C1'),
      ));
      await tester.pumpAndSettle();
      expect(find.text('Urban transport'), findsOneWidget);
      expect(find.textContaining('Sehrin ulasim sorununu anlat'), findsOneWidget);
      expect(find.textContaining('Sinav provasi'), findsOneWidget);
    });
  });

  group('DinlemeServisi sahte dikisi', () {
    tearDown(() => DinlemeServisi.debugSahte = null);

    test('baslat/durdur taninan metni doner', () async {
      final sahte = _SahteDinleme(duyulan: 'The metro is crowded in the morning.');
      DinlemeServisi.debugSahte = sahte;
      final s = DinlemeServisi.instance;
      expect(await s.hazirla(), isTrue);
      expect(await s.baslat(), isTrue);
      expect(s.dinliyor.value, isTrue);
      final metin = await s.durdur();
      expect(metin, 'The metro is crowded in the morning.');
      expect(s.dinliyor.value, isFalse);
      expect(sahte.baslatmaSayisi, 1);
    });

    test('motor hazir degilse baslat false doner', () async {
      DinlemeServisi.debugSahte = _SahteDinleme(hazirMi: false);
      expect(await DinlemeServisi.instance.baslat(), isFalse);
    });
  });
}
