// Sürüm kapısı: sunucu `X-Client-Version >= 2.4.0` gördüğünde cevap anahtarını
// yanıttan düşürüyor. Mobil çevrimdışı da puanlayabildiği için anahtarı PAKETTEKİ
// dosyadan tamamlamak zorunda; yoksa her cevap sessizce yanlış sayılır.
//
// Bu testler o tamamlamayı ve "anahtarı bilinmeyen soruyu yanlış sayma" kuralını kilitler.
import 'dart:convert';

import 'package:flutter/services.dart' show rootBundle;
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:prep_master/app_version.dart';
import 'package:prep_master/models/exam_result.dart';
import 'package:prep_master/models/listening_track.dart';
import 'package:prep_master/models/question.dart';
import 'package:prep_master/models/university.dart';
import 'package:prep_master/screens/exam_result_screen.dart';
import 'package:prep_master/services/api_service.dart';
import 'package:prep_master/services/outbox.dart';
import 'package:shared_preferences/shared_preferences.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  group('Sürüm bilgisi', () {
    test('kAppVersion pubspec ile aynı olmalı', () async {
      final pubspec = await rootBundle.loadString('pubspec.yaml').catchError((_) => '');
      if (pubspec.isEmpty) return; // pubspec varlık olarak paketlenmiyorsa atla
      expect(pubspec.contains('version: $kAppVersion+'), isTrue,
          reason: 'app_version.dart ile pubspec.yaml elle aynı tutulmalı');
    });

    test('sürüm x.y.z biçiminde', () {
      expect(RegExp(r'^\d+\.\d+\.\d+$').hasMatch(kAppVersion), isTrue, reason: kAppVersion);
    });
  });

  group('Paketteki cevap anahtarı', () {
    test('soru anahtarı paketten okunuyor ve dolu', () async {
      final tablo = await ApiService().soruCevapAnahtari();
      expect(tablo.length, greaterThan(1000), reason: 'questions.json paketlenmemiş olabilir');
      final ornek = tablo.values.first;
      expect(ornek['correct_answer'], isNotEmpty);
    });

    test('dinleme anahtarı paketten okunuyor ve dolu', () async {
      final tablo = await ApiService().dinlemeCevapAnahtari();
      // Pakette YALNIZCA genel dinleme içeriği var (32 parça, 88 soru); ücretli
      // üniversite parçaları APK'ya konmuyor, anahtarları da burada bulunmaz.
      expect(tablo.length, greaterThan(50), reason: 'listening.json paketlenmemiş olabilir');
    });

    test('ikinci çağrı önbellekten geliyor (aynı nesne)', () async {
      final a = await ApiService().soruCevapAnahtari();
      final b = await ApiService().soruCevapAnahtari();
      expect(identical(a, b), isTrue);
    });
  });

  group('anahtariTamamla', () {
    test('ayıklanmış yanıttaki anahtarı paketten doldurur', () async {
      final paket = await ApiService().soruCevapAnahtari();
      final id = paket.keys.first;
      final beklenen = paket[id]!['correct_answer'];

      // Sunucunun 2.4.0'a verdiği yanıt: anahtar ve çözüm YOK.
      final ayiklanmis = <dynamic>[
        {'id': id, 'question': 'Soru metni', 'options': []},
      ];
      ApiService().anahtariTamamla(ayiklanmis, paket);
      expect(ayiklanmis.first['correct_answer'], beklenen);
    });

    test('sunucudan gelen dolu anahtarı EZMEZ', () async {
      final paket = await ApiService().soruCevapAnahtari();
      final id = paket.keys.first;
      final kayit = <String, dynamic>{'id': id, 'correct_answer': 'ZZZ'};
      ApiService().anahtariTamamla([kayit], paket);
      expect(kayit['correct_answer'], 'ZZZ',
          reason: 'sunucu düzeltmiş olabilir; paket onu geri almamalı');
    });

    test('pakette olmayan soruyu olduğu gibi bırakır', () async {
      final paket = await ApiService().soruCevapAnahtari();
      final kayit = <String, dynamic>{'id': 'q-adm-yepyeni-0001'};
      ApiService().anahtariTamamla([kayit], paket);
      expect(kayit['correct_answer'], isNull,
          reason: 'APK sonrası eklenen soru: anahtar bilinmiyor, uydurulmamalı');
    });

    test('bozuk kayıtta patlamaz', () async {
      final paket = await ApiService().soruCevapAnahtari();
      expect(() => ApiService().anahtariTamamla(['metin', 42, null, {}], paket), returnsNormally);
    });
  });

  group('Paket içeriği sunucuyla tutarlı', () {
    test('questions.json kayıtlarında anahtar var', () async {
      final list = json.decode(await rootBundle.loadString('assets/data/questions.json')) as List<dynamic>;
      final anahtarsiz = list.where((e) => (e['correct_answer']?.toString() ?? '').isEmpty).length;
      expect(anahtarsiz, 0, reason: 'paketteki soruların hepsinde anahtar olmalı');
    });
  });

  // 2.4.0: sunucu anahtarı ayıklıyor ve ücretli havuzlar APK'da yok. Telefon
  // anahtarı bilmediği bir sınavı puanlamaya kalkarsa ya %0 ya eksik bir puan
  // gösterir. Kural: anahtar bilinmiyorsa yerel puan YOK, deneme kuyruğa girer.
  group('Çevrimdışı sınav: anahtar bilinmiyorsa kuyruk', () {
    Question soru(String id, String anahtar) => Question(
          id: id,
          universityId: 'itu',
          level: 'B2',
          category: 'Grammar',
          question: 'Soru $id',
          options: [QuestionOption(key: 'A', text: 'a'), QuestionOption(key: 'B', text: 'b')],
          correctAnswer: anahtar,
          explanationTr: '',
        );

    setUp(() => SharedPreferences.setMockInitialValues({}));

    test('anahtarı boş soru varken yerel skor ÜRETİLMEZ ve deneme kuyruğa alınır', () async {
      final sonuc = await ApiService().cevrimdisiSinavSonucu(
        sorular: [soru('q1', 'A'), soru('q2', '')],
        universityId: 'itu',
        level: 'B2',
        durationSeconds: 120,
        answers: {'q1': 'A', 'q2': 'B'},
        questionTimes: {'q1': 30, 'q2': 40},
        questionIds: ['q1', 'q2', 'q3'],
      );
      expect(sonuc.bekliyor, isTrue);
      expect(sonuc.details, isEmpty, reason: 'beklemede sonuçta doğru/yanlış dökümü olmamalı');
      expect(sonuc.correctCount, 0);
      expect(sonuc.wrongCount, 0);

      final govde = await Outbox.buildPushBody();
      final denemeler = govde!['exam_attempts'] as List;
      expect(denemeler, hasLength(1));
      final d = denemeler.first as Map;
      expect(d['pending'], isTrue);
      expect(d.containsKey('score'), isFalse, reason: 'puanı sunucu hesaplar, telefon göndermez');
      expect(d['answers'], {'q1': 'A', 'q2': 'B'});
      expect((d['question_ids'] as List).toSet(), {'q1', 'q2', 'q3'},
          reason: 'boş bırakılan soru da paydaya girsin diye gösterilenler gider');
      expect(govde.containsKey('mistakes'), isFalse,
          reason: 'yanlışları sunucu belirler; telefon tahminle Hata Kasası\'na yazmamalı');
      expect(govde.containsKey('resolved_mistakes'), isFalse);
    });

    test('hiç bulunamayan soru (ücretli havuz, pakette yok) da kuyruğa düşürür', () async {
      final sonuc = await ApiService().cevrimdisiSinavSonucu(
        sorular: [soru('q1', 'A')],
        universityId: 'odtu',
        level: 'B2',
        durationSeconds: 60,
        answers: {'q1': 'A', 'q-uni-odtu-yok': 'C'},
        questionTimes: const {},
      );
      expect(sonuc.bekliyor, isTrue);
      final govde = await Outbox.buildPushBody();
      expect((govde!['exam_attempts'] as List).first['pending'], isTrue);
    });

    test('hepsinin anahtarı biliniyorsa eskisi gibi yerel puanlanır', () async {
      final sonuc = await ApiService().cevrimdisiSinavSonucu(
        sorular: [soru('q1', 'A'), soru('q2', 'B'), soru('q3', 'A'), soru('q4', 'B')],
        universityId: 'itu',
        level: 'B2',
        durationSeconds: 100,
        answers: {'q1': 'A', 'q2': 'A', 'q3': 'A'},
        questionTimes: const {},
        questionIds: ['q1', 'q2', 'q3', 'q4'],
      );
      expect(sonuc.bekliyor, isFalse);
      expect(sonuc.totalQuestions, 4, reason: 'boş bırakılan q4 paydada');
      expect(sonuc.correctCount, 2);
      expect(sonuc.wrongCount, 2);
      expect(sonuc.score, 50);
      expect(sonuc.details, hasLength(3));

      final govde = await Outbox.buildPushBody();
      final d = (govde!['exam_attempts'] as List).first as Map;
      expect(d['pending'], isNull);
      expect(d['score'], 50);
      expect((govde['mistakes'] as List).map((m) => m['question_id']), ['q2']);
    });

    test('ExamResult.fromJson: pending yoksa bekliyor false, varsa true', () {
      expect(ExamResult.fromJson({'score': 40}).bekliyor, isFalse);
      expect(ExamResult.fromJson({'pending': true}).bekliyor, isTrue);
    });

    testWidgets('beklemede sonuç ekranı puan ve döküm göstermez', (tester) async {
      final uni = University.fromJson({'id': 'itu', 'name': 'İTÜ', 'passing_score': 60});
      final sonuc = ExamResult(
        attemptId: 1,
        score: 0,
        totalQuestions: 20,
        correctCount: 0,
        wrongCount: 0,
        durationSeconds: 60,
        timeAnalytics: const {},
        details: const [],
        bekliyor: true,
      );
      await tester.pumpWidget(MaterialApp(home: ExamResultScreen(result: sonuc, university: uni)));
      expect(find.byKey(const ValueKey('sonuc_bekliyor')), findsOneWidget);
      expect(find.text('Sonucun bağlantı gelince hesaplanacak'), findsOneWidget);
      expect(find.text('%0'), findsNothing);
      expect(find.text('Başarı Oranı'), findsNothing);
      expect(find.text('Yanlış/Boş'), findsNothing);
    });
  });

  group('Çevrimdışı dinleme: anahtar bilinmiyorsa kuyruk', () {
    ListeningQuestion soru(String id, String anahtar) => ListeningQuestion(
          id: id,
          question: 'Soru $id',
          options: [ListeningOption(key: 'A', text: 'a')],
          correctAnswer: anahtar,
          explanationTr: '',
        );

    setUp(() => SharedPreferences.setMockInitialValues({}));

    test('anahtarı bilinmeyen soru varsa null döner ve deneme kuyruğa girer', () async {
      final anahtar = await ApiService().cevrimdisiDinlemeAnahtari(
        trackId: 'lt-odtu-001',
        sorular: [soru('l1', 'A'), soru('l2', '')],
        answers: {'l1': 'A'},
        paket: const {},
      );
      expect(anahtar, isNull);
      final govde = await Outbox.buildPushBody();
      final d = (govde!['listening_attempts'] as List).single as Map;
      expect(d['track_id'], 'lt-odtu-001');
      expect(d['answers'], {'l1': 'A'});
      expect(govde.containsKey('exam_attempts'), isFalse);
    });

    test('paketteki anahtar parçadaki boş alanı tamamlar, kuyruk boş kalır', () async {
      final anahtar = await ApiService().cevrimdisiDinlemeAnahtari(
        trackId: 'lt-gen-001',
        sorular: [soru('l1', ''), soru('l2', 'B')],
        answers: {'l1': 'C'},
        paket: const {
          'l1': {'correct_answer': 'C'},
        },
      );
      expect(anahtar, {'l1': 'C', 'l2': 'B'});
      expect(await Outbox.buildPushBody(), isNull);
    });
  });
}
