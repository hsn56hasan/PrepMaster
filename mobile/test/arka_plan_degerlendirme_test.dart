// ARKA PLAN YAZMA DEGERLENDIRMESI (mobil taraf).
//
// Sunucu EVREN cagrisini artik istegin icinde beklemiyor: kural tabanli puani hemen donuyor,
// ayrintili degerlendirmeyi arka planda surduruyor. Mobil bunu iki sey yaparak kullanabiliyor:
//   1. Her istege `X-Client-Features: writing-poll` basligi gider. Bu baslik OLMADAN sunucu
//      (backend/app.py `_istemci_sorgulayabilir`) isi hic baslatmaz, cunku sonucu sormayacak bir
//      istemci icin ucretli cagri cope gider. Yayindaki 2.3 surumu tam olarak bu durumdaydi:
//      5 saniyede zaman asimina dusuyor, EVREN sonucunu hic gormuyor, ama gunluk hakki gidiyordu.
//   2. EssayEvaluationResult yeni alanlari (evaluation_id, evren_pending, status, scorer) okuyor.
//
// Bu testler o iki sozlesmeyi kilitler. Aga cikmaz.
import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:prep_master/app_version.dart';
import 'package:prep_master/models/essay_evaluation_result.dart';
import 'package:prep_master/services/auth_http.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// Istegi yakalayip hic ag kullanmadan sabit bir yanit donen ic istemci.
class _YakalayiciIstemci extends http.BaseClient {
  final List<http.BaseRequest> istekler = [];

  @override
  Future<http.StreamedResponse> send(http.BaseRequest request) async {
    istekler.add(request);
    return http.StreamedResponse(
      Stream.value(utf8.encode('{}')),
      200,
      headers: {'content-type': 'application/json'},
    );
  }
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  group('Yetenek basligi', () {
    setUp(() => SharedPreferences.setMockInitialValues({}));

    test('her istege writing-poll yetenegi gider', () async {
      final ic = _YakalayiciIstemci();
      final http.Client istemci = AuthHttp.testIcin(ic);
      await istemci.get(Uri.parse('https://ornek.test/api/writing/evaluation/abc'));

      expect(ic.istekler, hasLength(1));
      final h = ic.istekler.first.headers;
      expect(h['X-Client-Features'], 'writing-poll',
          reason: 'baslik gitmezse sunucu EVREN isini hic baslatmaz');
      // Surum kapisi baslıkları da yerinde kalmali: ayni send() icinde ekleniyorlar.
      expect(h['X-Client'], 'mobile');
      expect(h['X-Client-Version'], kAppVersion);
    });
  });

  group('EssayEvaluationResult yeni alanlar', () {
    test('POST yaniti: is suruyor', () {
      final r = EssayEvaluationResult.fromJson(const {
        'overall_score': 72,
        'evaluation_id': 'abc123',
        'evren_pending': true,
        'scorer': 'rules',
      });
      expect(r.evaluationId, 'abc123');
      expect(r.evrenPending, isTrue);
      // POST yaniti 'status' tasimaz; bekleyen is varken 'pending' sayilmali, yoksa ekran
      // baraj kararini kesin sanip yesil/kirmizi cizerdi.
      expect(r.status, 'pending');
      expect(r.evrenPuani, isFalse);
    });

    test('durum ucu yaniti: EVREN sonucu hazir', () {
      final r = EssayEvaluationResult.fromJson(const {
        'overall_score': 65,
        'status': 'done',
        'scorer': 'evren',
        'evren_pending': false,
        'is_passing': true,
      });
      expect(r.status, 'done');
      expect(r.evrenPuani, isTrue);
      expect(r.evrenPending, isFalse);
    });

    test('durum ucu yaniti: EVREN dustu, kural tabanli puan gecerli', () {
      final r = EssayEvaluationResult.fromJson(const {
        'overall_score': 61,
        'status': 'failed',
        'scorer': 'rules',
        'evren_pending': false,
      });
      expect(r.status, 'failed');
      expect(r.evrenPuani, isFalse);
      expect(r.overallScore, 61, reason: 'basarisizlikta puan silinmez');
    });

    test('yeni alanlar yoksa eski davranis bozulmuyor', () {
      // Yerel (cevrimdisi) puanlayici ve eski sunucu yanitlari bu alanlari hic gondermiyor.
      final r = EssayEvaluationResult.fromJson(const {'overall_score': 50});
      expect(r.evaluationId, isNull);
      expect(r.evrenPending, isFalse);
      expect(r.status, 'done');
      expect(r.scorer, 'rules');
    });
  });

  group('Durum sorgusu yaniti', () {
    // Ekran bu iki ayrimi kullaniyor: KALICI hatada hemen vazgecer, HIZ SINIRINI "bos deneme"
    // saymaz. 429'u bos deneme saymak, ayni cikis IP'si arkasindaki ogrencinin odenmis EVREN
    // sonucunu dokuz saniyede kalici olarak kaybettiriyordu.
    test('404 ve 401 kalici', () {
      expect(const YazmaDurumYaniti(durumKodu: 404).kalici, isTrue);
      expect(const YazmaDurumYaniti(durumKodu: 401).kalici, isTrue);
      expect(const YazmaDurumYaniti(durumKodu: 404).hizSiniri, isFalse);
    });

    test('429 gecici ve hiz siniri', () {
      const y = YazmaDurumYaniti(durumKodu: 429);
      expect(y.kalici, isFalse);
      expect(y.hizSiniri, isTrue);
    });

    test('ag hatasi ve 5xx gecici', () {
      for (final kod in [0, 500, 502, 503]) {
        final y = YazmaDurumYaniti(durumKodu: kod);
        expect(y.kalici, isFalse, reason: 'kod $kod');
        expect(y.hizSiniri, isFalse, reason: 'kod $kod');
      }
    });

    test('basarili yanitta sonuc tasiniyor', () {
      final y = YazmaDurumYaniti(
          sonuc: EssayEvaluationResult.fromJson(const {'overall_score': 65, 'status': 'done'}),
          durumKodu: 200);
      expect(y.sonuc, isNotNull);
      expect(y.sonuc!.overallScore, 65);
      expect(y.kalici, isFalse);
    });
  });
}
