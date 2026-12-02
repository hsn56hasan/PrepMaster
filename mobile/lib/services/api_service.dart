import 'dart:convert';
import 'dart:io' show Platform;
import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart' show rootBundle;
import 'package:shared_preferences/shared_preferences.dart';

import 'auth_http.dart';
import 'outbox.dart';
import 'sync_service.dart';

import '../models/university.dart';
import '../models/question.dart';
import '../models/vocabulary.dart';
import '../models/writing_guide.dart';
import '../models/mistake_item.dart';
import '../models/exam_result.dart';
import '../models/listening_track.dart';
import '../models/essay_evaluation_result.dart';
import '../models/speaking_task.dart';
import '../models/speaking_evaluation_result.dart';
import '../models/konusma_oturumu.dart';
import '../models/lesson_path.dart';

class ApiService {
  /// Testler gercek aga cikmak yerine bunu kullanir. Projenin kendi deseni
  /// (SpeechService.debugOverride, DinlemeServisi.debugSahte) ile ayni.
  /// Olmazsa ekran testleri gercek HTTP cagrisi yapiyor ve `.timeout` zamanlayicisi
  /// test bittikten sonra askida kaliyor ("A Timer is still pending").
  @visibleForTesting
  static KonusmaApiSahtesi? konusmaDebugSahte;
  static final ApiService _instance = ApiService._internal();
  factory ApiService() => _instance;
  ApiService._internal();

  // Smart base URL detection
  String _customBaseUrl = '';

  String get baseUrl {
    if (_customBaseUrl.isNotEmpty) return _customBaseUrl;
    if (kIsWeb) return 'http://127.0.0.1:8050';
    try {
      if (Platform.isAndroid) {
        // Canlı site (Cloudflare korumasının arkasından geçsin diye Railway adresi yerine alan adı)
        return 'https://prepkampus.com';
      }
    } catch (_) {}
    return 'https://prepkampus.com';
  }

  void setBaseUrl(String url) {
    _customBaseUrl = url;
  }

  // --- Universities ---
  Future<List<University>> getUniversities() async {
    try {
      final res = await AuthHttp.instance.get(Uri.parse('$baseUrl/api/universities')).timeout(const Duration(seconds: 3));
      if (res.statusCode == 200) {
        final List<dynamic> list = json.decode(utf8.decode(res.bodyBytes));
        return list.map((e) => University.fromJson(e)).toList();
      }
    } catch (_) {}
    // Fallback to local asset
    final jsonStr = await rootBundle.loadString('assets/data/universities.json');
    final List<dynamic> list = json.decode(jsonStr);
    return list.map((e) => University.fromJson(e)).toList();
  }

  // --- Questions ---
  Future<List<Question>> getQuestions({String? universityId, String? level, String? category}) async {
    try {
      var uri = Uri.parse('$baseUrl/api/questions').replace(queryParameters: {
        if (universityId != null && universityId != 'all') 'university_id': universityId,
        if (level != null && level != 'all') 'level': level,
        if (category != null && category != 'all') 'category': category,
      });
      final res = await AuthHttp.instance.get(uri).timeout(const Duration(seconds: 3));
      if (res.statusCode == 200) {
        final List<dynamic> list = json.decode(utf8.decode(res.bodyBytes));
        // Sunucu 2.4.0'dan sonra anahtarı göndermiyor; eksikse paketten tamamla.
        // Yoksa çevrimdışı puanlama ve "doğru cevap" gösteren her ekran sessizce bozulur.
        anahtariTamamla(list, await soruCevapAnahtari());
        return list.map((e) => Question.fromJson(e)).toList();
      }
    } catch (_) {}

    // Fallback filter over asset questions
    final jsonStr = await rootBundle.loadString('assets/data/questions.json');
    final List<dynamic> list = json.decode(jsonStr);
    var all = list.map((e) => Question.fromJson(e)).toList();

    return all.where((q) {
      if (universityId != null && universityId != 'all') {
        if (q.universityId != universityId && q.universityId != 'general') return false;
      }
      if (level != null && level != 'all') {
        if (q.level.toUpperCase() != level.toUpperCase()) return false;
      }
      if (category != null && category != 'all') {
        if (q.category.toLowerCase() != category.toLowerCase()) return false;
      }
      return true;
    }).toList();
  }

  // --- Cevap anahtarı: paketteki dosya ---
  // Sunucu sürüm kapısında (X-Client-Version >= 2.4.0) `correct_answer` ve
  // `explanation_tr` alanlarını yanıttan düşürüyor. `getQuestions()` çevrimiçiyken
  // API'yi tercih ettiği ve pakete YALNIZCA istek başarısız olursa düştüğü için,
  // anahtar sessizce boş string olarak geliyordu (Question.fromJson'da `?? ''`).
  // Sonuç: çevrimdışı puanlama her cevabı yanlış sayar, üstelik hepsini Hata
  // Kasası'na yazar. Hiçbir yerde hata görünmez.
  //
  // Çözüm kök noktada: API'den gelen kayıtta anahtar yoksa PAKETTEKİ dosyadan
  // tamamlanır. Böylece soru metni sunucudan (güncel), anahtar paketten gelir ve
  // anahtarı kullanan onlarca çağrı yeri olduğu gibi çalışmaya devam eder.
  static Map<String, Map<String, String>>? _soruAnahtariOnbellek;
  static Map<String, Map<String, String>>? _dinlemeAnahtariOnbellek;

  static Map<String, Map<String, String>> _anahtarTablosu(
      List<dynamic> kayitlar, {bool icIceSorular = false}) {
    final out = <String, Map<String, String>>{};
    void ekle(dynamic q) {
      final id = q['id']?.toString();
      if (id == null) return;
      final d = q['correct_answer']?.toString() ?? '';
      final a = q['explanation_tr']?.toString() ?? '';
      if (d.isNotEmpty || a.isNotEmpty) {
        out[id] = {'correct_answer': d, 'explanation_tr': a};
      }
    }
    for (final k in kayitlar) {
      if (icIceSorular) {
        for (final q in (k['questions'] as List<dynamic>? ?? const [])) {
          ekle(q);
        }
      } else {
        ekle(k);
      }
    }
    return out;
  }

  Future<Map<String, Map<String, String>>> soruCevapAnahtari() async {
    if (_soruAnahtariOnbellek != null) return _soruAnahtariOnbellek!;
    var out = <String, Map<String, String>>{};
    try {
      out = _anahtarTablosu(
          json.decode(await rootBundle.loadString('assets/data/questions.json')) as List<dynamic>);
    } catch (_) {}
    _soruAnahtariOnbellek = out;
    return out;
  }

  Future<Map<String, Map<String, String>>> dinlemeCevapAnahtari() async {
    if (_dinlemeAnahtariOnbellek != null) return _dinlemeAnahtariOnbellek!;
    var out = <String, Map<String, String>>{};
    try {
      out = _anahtarTablosu(
          json.decode(await rootBundle.loadString('assets/data/listening.json')) as List<dynamic>,
          icIceSorular: true);
    } catch (_) {}
    _dinlemeAnahtariOnbellek = out;
    return out;
  }

  /// API'den gelen ham kayıtlarda eksik anahtarı paketten tamamlar (yerinde).
  /// Saf fonksiyon; testten doğrudan çağrılabilsin diye genel.
  void anahtariTamamla(Iterable<dynamic> sorular, Map<String, Map<String, String>> paket) {
    for (final q in sorular) {
      if (q is! Map) continue;
      final id = q['id']?.toString();
      if (id == null) continue;
      final p = paket[id];
      if (p == null) continue;
      if ((q['correct_answer']?.toString() ?? '').isEmpty && p['correct_answer']!.isNotEmpty) {
        q['correct_answer'] = p['correct_answer'];
      }
      if ((q['explanation_tr']?.toString() ?? '').isEmpty && p['explanation_tr']!.isNotEmpty) {
        q['explanation_tr'] = p['explanation_tr'];
      }
    }
  }

  /// Dinleme sınavını SUNUCUDA puanlar. Yanıt `per_question` listesinde her soru için
  /// is_correct, correct_answer ve çözüm döner. Bağlantı yoksa null döner; çağıran
  /// paketteki anahtara düşer (bkz. [dinlemeCevapAnahtari]).
  Future<Map<String, dynamic>?> submitListening({
    required String trackId,
    required Map<String, String> answers,
    int durationSeconds = 0,
  }) async {
    try {
      final res = await AuthHttp.instance.post(
        Uri.parse('$baseUrl/api/listening/submit'),
        headers: {'Content-Type': 'application/json'},
        body: json.encode({
          'track_id': trackId,
          'answers': answers,
          'duration_seconds': durationSeconds,
        }),
      ).timeout(const Duration(seconds: 6));
      if (res.statusCode == 200) {
        return json.decode(utf8.decode(res.bodyBytes)) as Map<String, dynamic>;
      }
    } catch (_) {}
    return null;
  }

  /// Sunucuya ulaşılamadığında dinleme denemesinin cevap anahtarı.
  ///
  /// Parçadaki sorulardan BİRİNİN bile anahtarı ne pakette ne de parçanın kendisinde
  /// varsa yerel puan ÜRETİLMEZ: deneme giden kutusuna yazılır (bağlantı gelince
  /// sunucu puanlar) ve null döner. Pakette yalnızca genel dinleme içeriği var
  /// (656 parçanın 32'si); ücretli parçalar her zaman bu yola düşer.
  /// Hepsi biliniyorsa soru kimliği -> doğru cevap haritası döner.
  Future<Map<String, String>?> cevrimdisiDinlemeAnahtari({
    required String trackId,
    required List<ListeningQuestion> sorular,
    required Map<String, String> answers,
    required Map<String, Map<String, String>> paket,
    int durationSeconds = 0,
  }) async {
    final anahtar = <String, String>{};
    for (final q in sorular) {
      final dogru = paket[q.id]?['correct_answer'] ?? q.correctAnswer;
      if (dogru.isEmpty) {
        await Outbox.addListeningAttempt({
          'track_id': trackId,
          'answers': answers,
          'duration_seconds': durationSeconds,
        });
        return null;
      }
      anahtar[q.id] = dogru;
    }
    return anahtar;
  }

  // --- Vocabulary ---
  Future<List<VocabularyItem>> getVocabulary({String? level, String? search}) async {
    try {
      var uri = Uri.parse('$baseUrl/api/vocabulary').replace(queryParameters: {
        if (level != null && level != 'all') 'level': level,
        if (search != null && search.isNotEmpty) 'search': search,
      });
      final res = await AuthHttp.instance.get(uri).timeout(const Duration(seconds: 3));
      if (res.statusCode == 200) {
        final List<dynamic> list = json.decode(utf8.decode(res.bodyBytes));
        return list.map((e) => VocabularyItem.fromJson(e)).toList();
      }
    } catch (_) {}

    final jsonStr = await rootBundle.loadString('assets/data/vocabulary.json');
    final List<dynamic> list = json.decode(jsonStr);
    var all = list.map((e) => VocabularyItem.fromJson(e)).toList();

    // Apply local storage status
    final prefs = await SharedPreferences.getInstance();
    for (var v in all) {
      final savedStatus = prefs.getString('vocab_${v.id}');
      if (savedStatus != null) v.status = savedStatus;
    }

    return all.where((v) {
      if (level != null && level != 'all' && v.level.toUpperCase() != level.toUpperCase()) return false;
      if (search != null && search.isNotEmpty) {
        final s = search.toLowerCase();
        if (!v.word.toLowerCase().contains(s) &&
            !v.meaningTr.toLowerCase().contains(s) &&
            !v.definitionEn.toLowerCase().contains(s)) {
          return false;
        }
      }
      return true;
    }).toList();
  }

  Future<void> updateVocabStatus(String wordId, String status) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString('vocab_$wordId', status);

    bool sent = false;
    try {
      final res = await AuthHttp.instance.post(
        Uri.parse('$baseUrl/api/vocabulary/$wordId/status'),
        headers: {'Content-Type': 'application/json'},
        body: json.encode({'status': status}),
      ).timeout(const Duration(seconds: 2));
      sent = res.statusCode == 200;
    } catch (_) {}
    if (!sent) await Outbox.addVocab(wordId, status);
  }

  /// Seçili üniversite / seviye: web ile aynı profil kaydına yazılır.
  Future<void> updateProfile({required String universityId, required String level}) async {
    bool sent = false;
    try {
      final res = await AuthHttp.instance.post(
        Uri.parse('$baseUrl/api/profile'),
        headers: {'Content-Type': 'application/json'},
        body: json.encode({'university_id': universityId, 'current_level': level}),
      ).timeout(const Duration(seconds: 3));
      sent = res.statusCode == 200;
    } catch (_) {}
    if (!sent) await Outbox.setProfile(universityId, level);
  }

  // --- Writing Guides ---
  Future<List<WritingGuide>> getWritingGuides({String? level}) async {
    final query = level != null && level.isNotEmpty && level != 'all' ? '?level=$level' : '';
    try {
      final res = await AuthHttp.instance.get(Uri.parse('$baseUrl/api/writing-guides$query')).timeout(const Duration(seconds: 3));
      if (res.statusCode == 200) {
        final List<dynamic> list = json.decode(utf8.decode(res.bodyBytes));
        return list.map((e) => WritingGuide.fromJson(e)).toList();
      }
    } catch (_) {}

    final jsonStr = await rootBundle.loadString('assets/data/writing_guides.json');
    final List<dynamic> list = json.decode(jsonStr);
    var filtered = list;
    if (level != null && level.isNotEmpty && level != 'all') {
      final target = level.toUpperCase();
      final matched = list.where((e) => (e['level'] as String? ?? '').toUpperCase() == target).toList();
      if (matched.isNotEmpty) {
        filtered = matched;
      }
    }
    return filtered.map((e) => WritingGuide.fromJson(e)).toList();
  }

  // --- Exam Submit & Mistake Vault ---
  Future<ExamResult> submitExam({
    required String universityId,
    required String level,
    required int durationSeconds,
    required Map<String, String> answers,
    required Map<String, int> questionTimes,
    bool isMistakePractice = false,
    List<String>? questionIds,
  }) async {
    try {
      final res = await AuthHttp.instance.post(
        Uri.parse('$baseUrl/api/exam/submit'),
        headers: {'Content-Type': 'application/json'},
        body: json.encode({
          'university_id': universityId,
          'level': level,
          'duration_seconds': durationSeconds,
          'answers': answers,
          'question_times': questionTimes,
          'is_mistake_practice': isMistakePractice,
          'question_ids': ?questionIds,
        }),
      ).timeout(const Duration(seconds: 4));

      if (res.statusCode == 200) {
        final data = json.decode(utf8.decode(res.bodyBytes));
        return ExamResult.fromJson(data);
      }
    } catch (_) {}

    // Çevrimdışı: telefonda puanla, ya da anahtar bilinmiyorsa kuyruğa al.
    return cevrimdisiSinavSonucu(
      sorular: await getQuestions(),
      universityId: universityId,
      level: level,
      durationSeconds: durationSeconds,
      answers: answers,
      questionTimes: questionTimes,
      questionIds: questionIds,
    );
  }

  /// Sunucuya ulaşılamadığında sınav sonucu.
  ///
  /// Gösterilen sorulardan BİRİNİN bile cevap anahtarı cihazda yoksa (soru hiç
  /// bulunamadı ya da anahtarı boş) yerel puan ÜRETİLMEZ: 2.4.0'dan itibaren sunucu
  /// anahtarı yanıttan ayıklıyor ve ücretli üniversite havuzları APK'da yok, yani
  /// telefonun hesaplayacağı puan ya 0 ya da eksik olurdu. Deneme cevaplarıyla
  /// giden kutusuna `pending: true` olarak yazılır, bağlantı gelince sunucu puanlar
  /// (`/api/sync/push`) ve sonuç [ExamResult.bekliyor] ile döner. Hata Kasası'na da
  /// yerelde hiçbir şey yazılmaz; yanlışları sunucu belirler.
  ///
  /// Hepsinin anahtarı biliniyorsa eskisi gibi telefonda puanlanır.
  Future<ExamResult> cevrimdisiSinavSonucu({
    required List<Question> sorular,
    required String universityId,
    required String level,
    required int durationSeconds,
    required Map<String, String> answers,
    required Map<String, int> questionTimes,
    List<String>? questionIds,
  }) async {
    final qMap = {for (var q in sorular) q.id: q};

    final gosterilenIdler = <String>{...?questionIds, ...answers.keys};
    final anahtarBilinmiyor = gosterilenIdler.any((id) {
      final q = qMap[id];
      return q == null || q.correctAnswer.isEmpty;
    });
    if (anahtarBilinmiyor) {
      await Outbox.addExamAttempt({
        'pending': true,
        'university_id': universityId,
        'level': level,
        'duration_seconds': durationSeconds,
        'answers': answers,
        'question_ids': gosterilenIdler.toList(),
      });
      return ExamResult(
        attemptId: DateTime.now().millisecondsSinceEpoch,
        score: 0,
        totalQuestions: gosterilenIdler.length,
        correctCount: 0,
        wrongCount: 0,
        durationSeconds: durationSeconds,
        timeAnalytics: const {},
        details: const [],
        bekliyor: true,
      );
    }

    int correct = 0;
    List<ExamResultDetail> details = [];

    answers.forEach((qId, ans) {
      // Buraya yalnızca her sorunun anahtarı biliniyorsa gelinir (yukarıdaki kontrol).
      final q = qMap[qId];
      if (q != null) {
        final isCorrect = (ans == q.correctAnswer);
        if (isCorrect) correct++;
        details.add(ExamResultDetail(
          questionId: qId,
          category: q.category,
          level: q.level,
          questionText: q.question,
          chosenAnswer: ans,
          correctAnswer: q.correctAnswer,
          isCorrect: isCorrect,
          timeSpent: questionTimes[qId] ?? 0,
          explanationTr: q.explanationTr,
          options: q.options,
        ));
      }
    });

    // Boş bırakılan sorular da paydaya girer (yoksa boş bırakmak puanı şişirir).
    final total = gosterilenIdler.length;
    final score = ((correct / (total == 0 ? 1 : total)) * 100).roundToDouble();

    // Save mistakes locally + giden kutusuna (bağlantı gelince web ile eşitlenir)
    final prefs = await SharedPreferences.getInstance();
    List<String> rawMistakes = prefs.getStringList('local_mistakes') ?? [];
    for (var d in details) {
      if (!d.isCorrect) {
        if (!rawMistakes.contains(d.questionId)) rawMistakes.add(d.questionId);
        await Outbox.addMistake({
          'question_id': d.questionId,
          'university_id': universityId,
          'level': d.level,
          'category': d.category,
          'last_wrong_answer': d.chosenAnswer,
        });
      } else {
        rawMistakes.remove(d.questionId);
        await Outbox.addResolved(d.questionId);
      }
    }
    await prefs.setStringList('local_mistakes', rawMistakes);
    await Outbox.addExamAttempt({
      'university_id': universityId,
      'level': level,
      'score': score,
      'total_questions': total,
      'correct_count': correct,
      'duration_seconds': durationSeconds,
      'answers': answers,
    });

    return ExamResult(
      attemptId: DateTime.now().millisecondsSinceEpoch,
      score: score,
      totalQuestions: total,
      correctCount: correct,
      wrongCount: total - correct,
      durationSeconds: durationSeconds,
      timeAnalytics: {
        'avg_time_per_question': (durationSeconds / (answers.isEmpty ? 1 : answers.length)).roundToDouble(),
        'time_traps_count': details.where((d) => d.timeSpent >= 90).length,
      },
      details: details,
    );
  }

  // --- Mistake Vault ---
  Future<List<MistakeItem>> getMistakes() async {
    try {
      final res = await AuthHttp.instance.get(Uri.parse('$baseUrl/api/mistakes')).timeout(const Duration(seconds: 3));
      if (res.statusCode == 200) {
        final List<dynamic> list = json.decode(utf8.decode(res.bodyBytes));
        return list.map((e) => MistakeItem.fromJson(e)).toList();
      }
    } catch (_) {}

    // Offline local mistakes
    final prefs = await SharedPreferences.getInstance();
    List<String> localMistakeIds = prefs.getStringList('local_mistakes') ?? [];
    if (localMistakeIds.isEmpty) return [];

    final allQuestions = await getQuestions();
    final qMap = {for (var q in allQuestions) q.id: q};

    List<MistakeItem> list = [];
    for (var id in localMistakeIds) {
      final q = qMap[id];
      if (q != null) {
        list.add(MistakeItem(
          questionId: id,
          universityId: q.universityId,
          level: q.level,
          category: q.category,
          wrongCount: 1,
          lastWrongAnswer: '',
          lastWrongAt: DateTime.now().toIso8601String(),
          questionDetails: q,
        ));
      }
    }
    return list;
  }

  Future<void> resolveMistake(String questionId) async {
    final prefs = await SharedPreferences.getInstance();
    List<String> rawMistakes = prefs.getStringList('local_mistakes') ?? [];
    rawMistakes.remove(questionId);
    await prefs.setStringList('local_mistakes', rawMistakes);

    bool sent = false;
    try {
      final res = await AuthHttp.instance.post(
        Uri.parse('$baseUrl/api/mistakes/$questionId/resolve'),
        headers: {'Content-Type': 'application/json'},
      ).timeout(const Duration(seconds: 2));
      sent = res.statusCode == 200;
    } catch (_) {}
    if (!sent) await Outbox.addResolved(questionId);
  }

  Future<void> recordMistake({
    required String questionId,
    required String universityId,
    required String level,
    required String category,
    required String wrongAnswer,
  }) async {
    final prefs = await SharedPreferences.getInstance();
    List<String> rawMistakes = prefs.getStringList('local_mistakes') ?? [];
    if (!rawMistakes.contains(questionId)) {
      rawMistakes.add(questionId);
      await prefs.setStringList('local_mistakes', rawMistakes);
    }

    bool sent = false;
    try {
      // Dinleme soruları /api/exam/submit'te tanınmıyordu; kendi uç noktası var.
      final isListening = category.toLowerCase() == 'listening' || questionId.startsWith('lis_');
      final res = await AuthHttp.instance.post(
        Uri.parse(isListening ? '$baseUrl/api/listening/answer' : '$baseUrl/api/exam/submit'),
        headers: {'Content-Type': 'application/json'},
        body: json.encode(isListening
            ? {'question_id': questionId, 'chosen_answer': wrongAnswer}
            : {
                'university_id': universityId,
                'level': level,
                'duration_seconds': 60,
                'answers': {questionId: wrongAnswer},
              }),
      ).timeout(const Duration(seconds: 2));
      sent = res.statusCode == 200;
    } catch (_) {}
    if (!sent) {
      await Outbox.addMistake({
        'question_id': questionId,
        'university_id': universityId,
        'level': level,
        'category': category,
        'last_wrong_answer': wrongAnswer,
      });
    }
  }

  // --- Panel özeti (web ile aynı veri: bölüm/kur ilerlemesi, günün planı) ---
  /// Bağlantı yoksa ya da oturum yoksa null döner; ekran o zaman yalnız yerel istatistikleri gösterir.
  Future<Map<String, dynamic>?> getDashboardOverview({String? level}) async {
    try {
      final uri = Uri.parse('$baseUrl/api/dashboard/overview').replace(queryParameters: {
        if (level != null && level.isNotEmpty) 'level': level,
      });
      final res = await AuthHttp.instance.get(uri).timeout(const Duration(seconds: 4));
      if (res.statusCode == 200) {
        return json.decode(utf8.decode(res.bodyBytes)) as Map<String, dynamic>;
      }
    } catch (_) {}
    return null;
  }

  /// Seviye tespiti sonucunu hesaba yazar (günlük görevler sunucuda bundan sonra açılır).
  /// Bağlantı yoksa false döner; panel bir sonraki açılışta yereldeki sonucu yeniden gönderir.
  Future<bool> savePlacementResult({required String level, String? mastered}) async {
    try {
      final res = await AuthHttp.instance.post(
        Uri.parse('$baseUrl/api/placement/result'),
        headers: {'Content-Type': 'application/json'},
        body: json.encode({'level': level, 'mastered': (mastered == null || mastered == 'none') ? null : mastered}),
      ).timeout(const Duration(seconds: 4));
      return res.statusCode == 200;
    } catch (_) {
      return false;
    }
  }

  // --- Haftalık XP ligi (sunucu: backend/league.py) ---
  // Yanıtlar _pathRequest kalıbında: status (0 = bağlantı yok), data, error (sunucunun Türkçe açıklaması).
  Future<PathResponse> getLeague() =>
      _pathRequest(() => AuthHttp.instance.get(Uri.parse('$baseUrl/api/league')));

  Future<PathResponse> joinLeague(String nickname, {required bool acceptTerms}) => _pathRequest(
        () => AuthHttp.instance.post(
          Uri.parse('$baseUrl/api/league/join'),
          headers: {'Content-Type': 'application/json'},
          body: json.encode({'nickname': nickname, 'accept_terms': acceptTerms}),
        ),
      );

  Future<PathResponse> leaveLeague() =>
      _pathRequest(() => AuthHttp.instance.post(Uri.parse('$baseUrl/api/league/leave')));

  Future<PathResponse> redeemLeagueReward(int resultId, String universityId) => _pathRequest(
        () => AuthHttp.instance.post(
          Uri.parse('$baseUrl/api/league/rewards/$resultId/redeem'),
          headers: {'Content-Type': 'application/json'},
          body: json.encode({'university_id': universityId}),
        ),
      );

  // --- Konu Yolu (seviyeye göre ilerleyen alıştırmalı dersler) ---
  // Yanıt: status (0 = bağlantı yok), data (200 ise gövde), error (sunucunun Türkçe açıklaması).
  Future<PathResponse> _pathRequest(Future<dynamic> Function() send) async {
    try {
      final res = await send().timeout(const Duration(seconds: 8));
      final body = res.bodyBytes.isEmpty ? null : json.decode(utf8.decode(res.bodyBytes));
      if (res.statusCode == 200 && body is Map<String, dynamic>) {
        return PathResponse(200, body, null);
      }
      final detail = body is Map ? body['detail'] : null;
      return PathResponse(res.statusCode as int, null, detail is String ? detail : 'İstek tamamlanamadı (${res.statusCode}).');
    } catch (_) {
      return const PathResponse(0, null, 'Sunucuya bağlanılamadı. İnternet bağlantını kontrol et.');
    }
  }

  Future<PathResponse> getPathOverview({String? level}) {
    final uri = Uri.parse('$baseUrl/api/path/overview').replace(queryParameters: {
      if (level != null && level.isNotEmpty) 'level': level,
    });
    return _pathRequest(() => AuthHttp.instance.get(uri));
  }

  /// kind: topic (konu id), unit (ünite id) veya review (seviye kodu ya da boş).
  Future<PathResponse> getPathBundle(String kind, String? id) {
    final Uri uri;
    if (kind == 'topic') {
      uri = Uri.parse('$baseUrl/api/path/topic/${Uri.encodeComponent(id ?? '')}');
    } else if (kind == 'unit') {
      uri = Uri.parse('$baseUrl/api/path/unit/${Uri.encodeComponent(id ?? '')}');
    } else {
      uri = Uri.parse('$baseUrl/api/path/review').replace(queryParameters: {
        if (id != null && id.isNotEmpty) 'level': id,
      });
    }
    return _pathRequest(() => AuthHttp.instance.get(uri));
  }

  // Sunucu puanlamalı ders (web ile aynı uçlar): alıştırmalar sunucuda üretilir, cevaplar sunucuda
  // puanlanır, sonuç ve lig XP'si sunucuda yazılır.
  Future<PathResponse> startPathLesson(String nodeId) => _pathRequest(() => AuthHttp.instance.post(
        Uri.parse('$baseUrl/api/path/lesson/start'),
        headers: {'Content-Type': 'application/json'},
        body: json.encode({'node_id': nodeId, 'tts': true}),
      ));

  Future<PathResponse> answerPathLesson(String sessionId, int key, Object? chosen) =>
      _pathRequest(() => AuthHttp.instance.post(
            Uri.parse('$baseUrl/api/path/lesson/answer'),
            headers: {'Content-Type': 'application/json'},
            body: json.encode({'session_id': sessionId, 'key': key, 'chosen': chosen}),
          ));

  Future<PathResponse> finishPathLesson(String sessionId) => _pathRequest(() => AuthHttp.instance.post(
        Uri.parse('$baseUrl/api/path/lesson/finish'),
        headers: {'Content-Type': 'application/json'},
        body: json.encode({'session_id': sessionId}),
      ));

  /// ESKİ uç: sonucu telefon hesaplar. Yalnızca bağlantı yokken açılan derslerde kullanılır;
  /// sunucu bu yoldan lig XP'si yazmaz.
  Future<PathResponse> postPathResult({required String nodeId, required int correct, required int total}) {
    return _pathRequest(() => AuthHttp.instance.post(
          Uri.parse('$baseUrl/api/path/result'),
          headers: {'Content-Type': 'application/json'},
          body: json.encode({'node_id': nodeId, 'correct': correct, 'total': total}),
        ));
  }

  // --- Dashboard Stats ---
  Future<Map<String, dynamic>> getStats() async {
    try {
      final res = await AuthHttp.instance.get(Uri.parse('$baseUrl/api/stats')).timeout(const Duration(seconds: 3));
      if (res.statusCode == 200) {
        return json.decode(utf8.decode(res.bodyBytes));
      }
    } catch (_) {}

    final mistakes = await getMistakes();
    final vocab = await getVocabulary();
    final mastered = vocab.where((v) => v.status == 'mastered').length;

    return {
      'profile': {'streak_days': 1},
      'total_exams_taken': 1,
      'average_exam_score': 65.0,
      'mastered_vocab': mastered,
      'total_vocab': vocab.length,
      'unresolved_mistakes': mistakes.length,
      'recent_exams': [],
    };
  }

  // --- Listening Tracks ---
  Future<List<ListeningTrack>> getListeningTracks({String? universityId, String? level, String? type}) async {
    try {
      var uri = Uri.parse('$baseUrl/api/listening').replace(queryParameters: {
        if (universityId != null && universityId != 'all') 'university_id': universityId,
        if (level != null && level != 'all') 'level': level,
        if (type != null && type != 'all') 'type': type,
      });
      final res = await AuthHttp.instance.get(uri).timeout(const Duration(seconds: 3));
      if (res.statusCode == 200) {
        final List<dynamic> list = json.decode(utf8.decode(res.bodyBytes));
        // Parça soruları da sürüm kapısında ayıklanıyor; eksik anahtarı paketten tamamla.
        final paket = await dinlemeCevapAnahtari();
        for (final t in list) {
          anahtariTamamla((t['questions'] as List<dynamic>? ?? const []), paket);
        }
        return list.map((e) => ListeningTrack.fromJson(e)).toList();
      }
    } catch (_) {}

    // Fallback to local asset
    final jsonStr = await rootBundle.loadString('assets/data/listening.json');
    final List<dynamic> list = json.decode(jsonStr);
    return list.map((e) => ListeningTrack.fromJson(e)).where((item) {
      if (universityId != null && universityId != 'all' && item.universityId != universityId) return false;
      if (level != null && level != 'all' && item.level.toUpperCase() != level.toUpperCase()) return false;
      if (type != null && type != 'all' && item.type != type) return false;
      return true;
    }).toList();
  }

  // --- AI Essay Evaluator ---
  Future<EssayEvaluationResult> evaluateEssay({
    required String essay,
    String? prompt,
    String? universityId,
    String? level,
  }) async {
    try {
      final res = await AuthHttp.instance.post(
        Uri.parse('$baseUrl/api/writing/evaluate'),
        headers: {'Content-Type': 'application/json'},
        body: json.encode({
          'essay': essay,
          'prompt': prompt ?? 'General Academic Essay',
          'university_id': universityId ?? 'itu',
          'level': level ?? 'B2',
        }),
      // 01.12.2026: 5 saniyeydi. Sunucu EVREN'i isteğin içinde beklediği için (38-60 saniye)
      // bu zaman aşımı HER ZAMAN doluyordu: öğrenci zayıf yerel puanı görüyor, üstüne sunucu
      // isteği tamamladığı için GÜNLÜK HAKKI da harcanmış oluyordu. Artık sunucu kural tabanlı
      // puanı hemen dönüyor; ayrıntılı değerlendirme yazmaDegerlendirmeDurumu() ile sorulur.
      // 20 saniye yalnızca yavaş bağlantı payı; yerel yedek gerçek çevrimdışılık için kaldı.
      ).timeout(const Duration(seconds: 20));

      if (res.statusCode == 200) {
        final Map<String, dynamic> data = json.decode(utf8.decode(res.bodyBytes));
        return EssayEvaluationResult.fromJson(data);
      }
    } catch (_) {}

    // Offline Local Evaluator
    return _localEvaluateEssay(essay);
  }

  /// Arka plan yazma degerlendirmesinin durumu. Sonuc henuz hazir degilse status 'pending' doner.
  /// Istek basarisiz olursa `sonuc` null doner ve durum kodu cagirana tasinir: 429'u "bos
  /// deneme" saymak, ayni NAT arkasindaki ogrencinin odenmis sonucunu kalici kaybettiriyordu.
  Future<YazmaDurumYaniti> yazmaDegerlendirmeDurumu(String evaluationId) async {
    try {
      final res = await AuthHttp.instance
          .get(Uri.parse('$baseUrl/api/writing/evaluation/$evaluationId'))
          .timeout(const Duration(seconds: 15));
      if (res.statusCode == 200) {
        final Map<String, dynamic> data = json.decode(utf8.decode(res.bodyBytes));
        return YazmaDurumYaniti(
            sonuc: EssayEvaluationResult.fromJson(data), durumKodu: 200);
      }
      return YazmaDurumYaniti(durumKodu: res.statusCode);
    } catch (_) {}
    // Uydurma bir sonuc DONDURULMEZ: EssayEvaluationResult.fromJson({}) kurmak overallScore'u
    // 0 yapar ve ekranda duran gercek puani silerdi.
    return const YazmaDurumYaniti();
  }

  EssayEvaluationResult _localEvaluateEssay(String text) {
    final clean = text.trim();
    final words = RegExp(r"\b[A-Za-z0-9'-]+\b").allMatches(clean).map((m) => m.group(0)!).toList();
    final wordCount = words.length;

    if (wordCount < 30) {
      return EssayEvaluationResult(
        overallScore: 25,
        estimatedCefr: 'A1/A2',
        isPassing: false,
        wordCount: wordCount,
        paragraphCount: 1,
        avgSentenceLength: wordCount.toDouble(),
        taskAchievementScore: 8,
        coherenceCohesionScore: 6,
        lexicalResourceScore: 6,
        grammaticalRangeScore: 5,
        detectedTransitions: [],
        detectedAcademicWords: [],
        informalWordsFound: [],
        strengthsTr: ['Denemeye başlanmış olması.'],
        improvementsTr: [
          'Giriş, en az 2 gelişme ve 1 sonuç paragrafı oluşturun.',
          'Kelime sayısını en az 250 seviyesine çıkarın.',
          'Fikirlerinizi "For example", "Consequently" gibi bağlaçlarla destekleyin.'
        ],
      );
    }

    final paragraphs = clean.split('\n').map((p) => p.trim()).where((p) => p.isNotEmpty).toList();
    final paraCount = paragraphs.length;

    int taScore = 0;
    if (wordCount >= 250) {
      taScore += 15;
    } else if (wordCount >= 180) {
      taScore += 10;
    } else if (wordCount >= 120) {
      taScore += 6;
    } else {
      taScore += 3;
    }

    if (paraCount >= 3 && paraCount <= 5) {
      taScore += 7;
    } else if (paraCount >= 2) {
      taScore += 4;
    } else {
      taScore += 2;
    }

    final firstPara = paragraphs.isNotEmpty ? paragraphs.first.toLowerCase() : '';
    final hasThesis = ['in my opinion', 'this essay will', 'i believe', 'in my view', 'it is argued', 'firstly', 'two main']
        .any((phrase) => firstPara.contains(phrase));
    if (hasThesis) taScore += 3;
    taScore = taScore.clamp(5, 25);

    final transitionsCatalog = [
      'furthermore', 'moreover', 'in addition', 'additionally', 'consequently',
      'as a result', 'therefore', 'thus', 'on the other hand', 'in contrast',
      'nevertheless', 'nonetheless', 'firstly', 'secondly', 'thirdly',
      'for instance', 'for example', 'to illustrate', 'in conclusion', 'to sum up',
      'in particular', 'specifically', 'subsequently', 'despite', 'although'
    ];
    final textLower = clean.toLowerCase();
    final foundTransitions = transitionsCatalog.where((t) => textLower.contains(t)).toList();
    final ccScore = (foundTransitions.length * 3 + (paraCount >= 3 ? 5 : 0)).clamp(6, 25);

    final academicKeywords = [
      'significant', 'significantly', 'demonstrate', 'illustrate', 'crucial',
      'essential', 'fundamental', 'mitigate', 'phenomenon', 'consequence',
      'substantial', 'implement', 'perspective', 'evident', 'facilitate',
      'comprehensive', 'implication', 'predominant', 'indicate', 'perception',
      'correlation', 'diminish', 'enhance', 'advocate', 'prevalent', 'framework',
      'infrastructure', 'inevitable', 'profound', 'diversity', 'sustainable'
    ];
    final foundAcademic = academicKeywords.where((w) => textLower.contains(w)).toList();

    final informalKeywords = ['a lot of', 'lots of', 'gonna', 'wanna', 'kids', 'stuff', 'thing', 'really good', 'bad', 'huge'];
    final foundInformal = informalKeywords.where((w) => textLower.contains(w)).toList();

    final lexScore = (8 + foundAcademic.length * 2 - foundInformal.length * 2).clamp(6, 25);

    final sentences = clean.split(RegExp(r'[.!?]+')).map((s) => s.trim()).where((s) => s.length > 3).toList();
    final avgSentenceLen = wordCount / (sentences.isNotEmpty ? sentences.length : 1);

    final complexConnectors = ['although', 'whereas', 'while', 'even though', 'since', 'unless', 'provided that', 'because'];
    final foundComplex = complexConnectors.where((c) => textLower.contains(c)).length;

    final passiveMarkers = ['is considered', 'are considered', 'was found', 'were found', 'has been', 'have been', 'is believed', 'can be seen', 'be implemented'];
    final hasPassive = passiveMarkers.where((p) => textLower.contains(p)).length;

    int grammarScore = 10;
    if (avgSentenceLen >= 12 && avgSentenceLen <= 26) grammarScore += 6;
    if (foundComplex >= 2) grammarScore += 5;
    if (hasPassive >= 1) grammarScore += 4;
    grammarScore = grammarScore.clamp(6, 25);

    final overall = taScore + ccScore + lexScore + grammarScore;

    String cefr = 'A2 (Elementary)';
    if (overall >= 85) {
      cefr = 'C1 (Mastery)';
    } else if (overall >= 70) {
      cefr = 'B2 (Vantage - Hazırlık Muafiyet Barajı)';
    } else if (overall >= 55) {
      cefr = 'B1 (Threshold)';
    }

    final strengths = <String>[];
    if (taScore >= 18) strengths.add('Gelişmiş kelime hacmi ($wordCount kelime) ve net kompozisyon yapısı.');
    if (foundTransitions.isNotEmpty) strengths.add('Geçiş bağlaçlarının zengin kullanımı (${foundTransitions.take(4).join(", ")} vb.).');
    if (foundAcademic.isNotEmpty) strengths.add('Akademik kelime dağarcığı kullanımı (${foundAcademic.take(4).join(", ")}).');
    if (foundComplex >= 2) strengths.add('Bileşik ve karmaşık cümle yapıları (complex sentence structures).');
    if (strengths.isEmpty) strengths.add('Temel fikir akışı sağlanmış.');

    final improvements = <String>[];
    if (wordCount < 220) improvements.add('Kelime sayısı hedefin altında ($wordCount/250). Argümanlarınızı genişletin.');
    if (paraCount < 4) improvements.add('Paragraf ayrımını belirginleştirin (Giriş, 2 Gelişme, 1 Sonuç).');
    if (!hasThesis) improvements.add('Giriş paragrafının sonuna açık bir Tez Cümlesi (Thesis Statement) ekleyin.');
    if (foundTransitions.length < 4) improvements.add('Paragraflar arasında "Furthermore", "Consequently" gibi bağlaçlar kullanın.');
    if (foundInformal.isNotEmpty) improvements.add('Resmi olmayan ifadelerden kaçının (${foundInformal.join(", ")} yerine akademik alternatifler seçin).');
    if (improvements.isEmpty) improvements.add('Zaman kiplerini kontrol ederek C2 düzeyine yaklaşabilirsiniz.');

    return EssayEvaluationResult(
      overallScore: overall,
      estimatedCefr: cefr,
      isPassing: overall >= 65,
      wordCount: wordCount,
      paragraphCount: paraCount,
      avgSentenceLength: double.parse(avgSentenceLen.toStringAsFixed(1)),
      taskAchievementScore: taScore,
      coherenceCohesionScore: ccScore,
      lexicalResourceScore: lexScore,
      grammaticalRangeScore: grammarScore,
      detectedTransitions: foundTransitions,
      detectedAcademicWords: foundAcademic,
      informalWordsFound: foundInformal,
      strengthsTr: strengths,
      improvementsTr: improvements,
    );
  }

  // --- Speaking Tasks & Offline Evaluator ---
  Future<List<SpeakingTask>> getSpeakingTasks({String? universityId, String? level}) async {
    final queryParams = <String>[];
    if (universityId != null && universityId.isNotEmpty && universityId != 'all') {
      queryParams.add('university_id=$universityId');
    }
    if (level != null && level.isNotEmpty && level != 'all') {
      queryParams.add('level=$level');
    }
    final queryString = queryParams.isNotEmpty ? '?${queryParams.join('&')}' : '';

    try {
      final res = await AuthHttp.instance.get(Uri.parse('$baseUrl/api/speaking$queryString')).timeout(const Duration(seconds: 3));
      if (res.statusCode == 200) {
        final List<dynamic> data = json.decode(utf8.decode(res.bodyBytes));
        return data.map((e) => SpeakingTask.fromJson(e)).toList();
      }
    } catch (_) {}

    // Offline asset fallback
    try {
      final jsonStr = await rootBundle.loadString('assets/data/speaking.json');
      final List<dynamic> data = json.decode(jsonStr);
      var filtered = data;
      if (level != null && level.isNotEmpty && level != 'all') {
        final target = level.toUpperCase();
        final matched = data.where((e) => (e['level'] as String? ?? '').toUpperCase() == target).toList();
        if (matched.isNotEmpty) {
          filtered = matched;
        }
      }
      return filtered.map((e) => SpeakingTask.fromJson(e)).toList();
    } catch (_) {
      return [];
    }
  }

  Future<SpeakingEvaluationResult> evaluateSpeaking({
    required String transcript,
    required String taskId,
    required int durationSeconds,
  }) async {
    // Try backend evaluation
    try {
      final res = await AuthHttp.instance.post(
        Uri.parse('$baseUrl/api/speaking/evaluate'),
        headers: {'Content-Type': 'application/json'},
        body: json.encode({
          'transcript': transcript,
          'task_id': taskId,
          'duration_seconds': durationSeconds,
        }),
      ).timeout(const Duration(seconds: 4));

      if (res.statusCode == 200) {
        final data = json.decode(utf8.decode(res.bodyBytes));
        return SpeakingEvaluationResult.fromJson(data);
      }
    } catch (_) {}

    // Offline smart speech evaluator fallback
    final words = RegExp(r"\b[A-Za-z']+\b").allMatches(transcript).map((m) => m.group(0)!).toList();
    final wordCount = words.length;
    final duration = durationSeconds > 15 ? durationSeconds : 60;
    final wpm = double.parse(((wordCount / duration) * 60).toStringAsFixed(1));
    final textLower = transcript.toLowerCase();

    int fluencyScore = 14;
    if (wpm >= 100 && wpm <= 160) {
      fluencyScore = 23;
    } else if (wpm >= 80) {
      fluencyScore = 19;
    }

    final academicKeywords = [
      'fundamental', 'significant', 'mitigate', 'consequently', 'furthermore',
      'paradigm', 'infrastructure', 'mobility', 'autonomy', 'subsidize',
      'intermittency', 'biodiversity', 'unprecedented', 'catalyze', 'sustainable'
    ];
    final foundAcademic = academicKeywords.where((w) => textLower.contains(w)).toList();
    final lexicalScore = (10 + foundAcademic.length * 3).clamp(8, 25);

    final connectors = ['although', 'because', 'while', 'furthermore', 'however', 'therefore', 'for instance'];
    final foundConnectors = connectors.where((c) => textLower.contains(c)).toList();
    final grammarScore = (10 + foundConnectors.length * 3).clamp(8, 25);

    final taskScore = (12 + (wordCount >= 70 ? 8 : 4)).clamp(8, 25);
    final overall = fluencyScore + lexicalScore + grammarScore + taskScore;

    String cefr = 'A2 (Developing)';
    if (overall >= 85) {
      cefr = 'C1 (Advanced Fluency)';
    } else if (overall >= 70) {
      cefr = 'B2 (Vantage - Muafiyet Yeterli)';
    } else if (overall >= 55) {
      cefr = 'B1 (Independent)';
    }

    final strengths = <String>[];
    if (fluencyScore >= 20) {
      strengths.add('Akıcı konuşma temposu ($wpm kelime/dk) sınav standartlarına çok uygun.');
    } else {
      strengths.add('Konuşma akışı temel düzeyde tamamlandı.');
    }
    if (foundAcademic.isNotEmpty) {
      strengths.add('Akademik kelime kullanımı (${foundAcademic.take(3).join(", ")}).');
    }

    final improvements = <String>[];
    if (wpm < 100) {
      improvements.add('Konuşma temponuz $wpm WPM. İdeal hazırlık temposu 110-150 WPM aralığıdır.');
    }
    if (foundAcademic.length < 2) {
      improvements.add('Akademik bağlaçlar ve konuya özgü terimler kullanmaya çalışın.');
    }

    return SpeakingEvaluationResult(
      wordCount: wordCount,
      speakingRateWpm: wpm,
      overallScore: overall,
      cefrLevel: cefr,
      isPassing: overall >= 65,
      fluencyScore: fluencyScore,
      lexicalScore: lexicalScore,
      grammaticalScore: grammarScore,
      taskScore: taskScore,
      detectedAcademicWords: foundAcademic,
      detectedTransitions: foundConnectors,
      strengthsTr: strengths,
      improvementsTr: improvements,
      modelTranscript: 'Sample model answer with fluent academic delivery.',
    );
  }

  // --- Full Mock Exam ---
  Future<Map<String, dynamic>> getMockExam(String universityId, {String? level}) async {
    final query = level != null && level.isNotEmpty && level != 'all' ? '?level=$level' : '';
    try {
      final res = await AuthHttp.instance.get(Uri.parse('$baseUrl/api/exam/mock/$universityId$query')).timeout(const Duration(seconds: 4));
      if (res.statusCode == 200) {
        final Map<String, dynamic> data = json.decode(utf8.decode(res.bodyBytes));
        if (data['sections'] != null && data['sections']['multiple_choice'] != null) {
          final List<dynamic> qList = data['sections']['multiple_choice'];
          data['parsed_questions'] = qList.map((e) => Question.fromJson(e)).toList();
        }
        return data;
      }
    } catch (_) {}

    final allQuestions = await getQuestions(universityId: universityId, level: level);
    return {
      'exam_title': 'Resmi Muafiyet Deneme Sınavı',
      'duration_minutes': 120,
      'passing_score': 60,
      'parsed_questions': allQuestions.take(15).toList(),
    };
  }

  // --- Student Summary Report Card ---
  Future<Map<String, dynamic>> getReportSummary() async {
    try {
      final res = await AuthHttp.instance.get(Uri.parse('$baseUrl/api/report/summary')).timeout(const Duration(seconds: 4));
      if (res.statusCode == 200) {
        return json.decode(utf8.decode(res.bodyBytes));
      }
    } catch (_) {}

    final stats = await getStats();
    final mistakes = await getMistakes();
    final vocab = await getVocabulary();
    final mastered = vocab.where((v) => v.status == 'mastered').length;

    return {
      'student_profile': {
        'student_number': '040220199',
        'is_verified_student': 1,
      },
      'target_university': {
        'name': 'Üniversite Hazırlık Programı',
      },
      'readiness_status': mistakes.length <= 5 ? 'Muafiyete Hazır' : 'Geliştirilmeli (Eksikler Var)',
      'readiness_color': mistakes.length <= 5 ? 'emerald' : 'amber',
      'average_score': stats['average_exam_score'] ?? 65.0,
      'passing_score': 60,
      'total_exams_taken': stats['total_exams_taken'] ?? 1,
      'unresolved_mistakes_count': mistakes.length,
      'mistakes_by_category': <String, dynamic>{},
      'mastered_vocabulary_count': mastered,
      'total_vocabulary_count': vocab.length,
      'generated_at': DateTime.now().toString().substring(0, 16),
    };
  }

  // --- User Authentication & Session Management ---
  Future<Map<String, dynamic>> login({
    required String identifier,
    required String password,
  }) async {
    try {
      final res = await AuthHttp.instance.post(
        Uri.parse('$baseUrl/api/auth/login'),
        headers: {'Content-Type': 'application/json'},
        body: json.encode({
          'identifier': identifier,
          'password': password,
        }),
      ).timeout(const Duration(seconds: 4));

      final data = json.decode(utf8.decode(res.bodyBytes));
      if (res.statusCode == 200 && data['status'] == 'success') {
        final user = data['user'];
        await AuthHttp.saveToken((data['access_token'] ?? data['token'])?.toString());
        await saveCurrentUser(user);
        // Web'de yapılanları telefona çek, telefonda bekleyenleri gönder
        await SyncService().syncNow();
        return {'success': true, 'user': user};
      } else {
        return {'success': false, 'message': data['detail'] ?? 'Giriş başarısız.'};
      }
    } catch (e) {
      return {'success': false, 'message': 'Bağlantı hatası: ${e.toString()}'};
    }
  }

  /// Hesabı ve çalışma verilerini kalıcı olarak siler (şifre ve açık onay gerekir).
  Future<Map<String, dynamic>> deleteAccount(String password) async {
    try {
      final res = await AuthHttp.instance.post(
        Uri.parse('$baseUrl/api/account/delete'),
        headers: {'Content-Type': 'application/json'},
        body: json.encode({'password': password, 'confirm': true}),
      ).timeout(const Duration(seconds: 10));
      if (res.statusCode == 200) return {'success': true};
      String message = 'Hesap silinemedi.';
      try {
        final data = json.decode(utf8.decode(res.bodyBytes));
        if (data is Map && data['detail'] is String) message = data['detail'];
      } catch (_) {}
      if (res.statusCode == 429) message = 'Çok fazla deneme yapıldı. Birkaç dakika sonra tekrar dene.';
      return {'success': false, 'message': message};
    } catch (e) {
      return {'success': false, 'message': 'Sunucuya ulaşılamadı. İnternet bağlantını kontrol et.'};
    }
  }

  /// E-posta doğrulama bağlantısını yeniden gönderir.
  Future<Map<String, dynamic>> resendVerificationEmail() async {
    try {
      final res = await AuthHttp.instance.post(
        Uri.parse('$baseUrl/api/auth/verify-email/resend'),
      ).timeout(const Duration(seconds: 10));
      final data = json.decode(utf8.decode(res.bodyBytes));
      if (res.statusCode == 200) {
        return {'success': true, 'already': data['already_verified'] == true, 'email': data['email']};
      }
      if (res.statusCode == 429) {
        return {'success': false, 'message': 'Çok sık denendi. Biraz sonra tekrar dene.'};
      }
      return {'success': false, 'message': (data is Map && data['detail'] is String) ? data['detail'] : 'Bağlantı gönderilemedi.'};
    } catch (e) {
      return {'success': false, 'message': 'Sunucuya ulaşılamadı. İnternet bağlantını kontrol et.'};
    }
  }

  Future<Map<String, dynamic>> register({
    required String email,
    required String username,
    required String password,
    required String fullName,
    String? universityId,
    String? studentNumber,
    bool termsAccepted = false,
    bool privacyNoticeAck = false,
    bool marketingConsent = false,
  }) async {
    try {
      final res = await AuthHttp.instance.post(
        Uri.parse('$baseUrl/api/auth/register'),
        headers: {'Content-Type': 'application/json'},
        body: json.encode({
          'email': email,
          'username': username,
          'password': password,
          'full_name': fullName,
          'university_id': universityId ?? 'itu',
          'student_number': studentNumber ?? '',
          'terms_accepted': termsAccepted,
          'privacy_notice_ack': privacyNoticeAck,
          'marketing_consent': marketingConsent,
        }),
      ).timeout(const Duration(seconds: 4));

      final data = json.decode(utf8.decode(res.bodyBytes));
      if (res.statusCode == 200 && data['status'] == 'success') {
        final user = data['user'];
        await AuthHttp.saveToken((data['access_token'] ?? data['token'])?.toString());
        await saveCurrentUser(user);
        // Web'de yapılanları telefona çek, telefonda bekleyenleri gönder
        await SyncService().syncNow();
        return {'success': true, 'user': user};
      } else {
        return {'success': false, 'message': data['detail'] ?? 'Kayıt başarısız.'};
      }
    } catch (e) {
      return {'success': false, 'message': 'Bağlantı hatası: ${e.toString()}'};
    }
  }

  // --- Şifremi unuttum (kod yalnızca e-postayla gelir) ---
  /// Sunucuda e-posta ayarlıysa true; "Şifremi unuttum" bağlantısı buna göre gösterilir.
  Future<bool> isPasswordResetAvailable() async =>
      (await getPublicConfig())['password_reset_available'] == true;

  /// Sunucunun açık ayarları (demo_mode, paytr_configured, password_reset_available).
  /// Bağlantı yoksa boş döner: demo kapalı, ödeme ve şifre sıfırlama kapalı sayılır.
  Future<Map<String, dynamic>> getPublicConfig() async {
    try {
      final res = await AuthHttp.instance.get(Uri.parse('$baseUrl/api/config')).timeout(const Duration(seconds: 3));
      if (res.statusCode == 200) {
        return Map<String, dynamic>.from(json.decode(utf8.decode(res.bodyBytes)) as Map);
      }
    } catch (_) {}
    return {};
  }

  Future<Map<String, dynamic>> requestPasswordReset(String email) async {
    try {
      final res = await AuthHttp.instance.post(
        Uri.parse('$baseUrl/api/auth/forgot-password'),
        headers: {'Content-Type': 'application/json'},
        body: json.encode({'email': email}),
      ).timeout(const Duration(seconds: 8));
      final data = json.decode(utf8.decode(res.bodyBytes));
      if (res.statusCode == 200) return {'success': true, 'message': data['message']};
      return {'success': false, 'message': data['detail']?.toString() ?? 'Kod gönderilemedi.'};
    } catch (_) {
      return {'success': false, 'message': 'Şifre sıfırlama için internet bağlantısı gerekiyor.'};
    }
  }

  Future<Map<String, dynamic>> confirmPasswordReset({
    required String email,
    required String code,
    required String newPassword,
  }) async {
    try {
      final res = await AuthHttp.instance.post(
        Uri.parse('$baseUrl/api/auth/reset-password'),
        headers: {'Content-Type': 'application/json'},
        body: json.encode({'email': email, 'reset_code': code, 'new_password': newPassword}),
      ).timeout(const Duration(seconds: 8));
      final data = json.decode(utf8.decode(res.bodyBytes));
      if (res.statusCode == 200) return {'success': true, 'message': data['message']};
      return {'success': false, 'message': data['detail']?.toString() ?? 'Şifre değiştirilemedi.'};
    } catch (_) {
      return {'success': false, 'message': 'Şifre sıfırlama için internet bağlantısı gerekiyor.'};
    }
  }

  Future<Map<String, dynamic>?> getCurrentUser({int userId = 1}) async {
    try {
      final res = await AuthHttp.instance.get(Uri.parse('$baseUrl/api/auth/me')).timeout(const Duration(seconds: 3));
      if (res.statusCode == 200) {
        final user = json.decode(utf8.decode(res.bodyBytes));
        await saveCurrentUser(user);
        return user;
      }
      if (res.statusCode == 401) {
        // Oturum geçersiz: yerel kopyaya güvenme, yeniden giriş iste.
        await clearSavedUser();
        return null;
      }
    } catch (_) {}
    return await loadSavedUser();
  }

  Future<void> saveCurrentUser(Map<String, dynamic> user) async {
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setString('auth_user_data', json.encode(user));
      if (user['unlocked_universities'] is List) {
        final list = (user['unlocked_universities'] as List).map((e) => e.toString()).toList();
        await prefs.setStringList('unlocked_universities', list);
      }
      if (user['university_id'] != null) {
        await prefs.setString('current_uni_id', user['university_id'].toString());
      }
      if (user['verified_university'] != null) {
        await prefs.setString('verified_university', user['verified_university'].toString());
      }
    } catch (_) {}
  }

  Future<Map<String, dynamic>?> loadSavedUser() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final str = prefs.getString('auth_user_data');
      if (str != null) {
        return json.decode(str) as Map<String, dynamic>;
      }
    } catch (_) {}
    return null;
  }

  Future<void> clearSavedUser() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.remove('auth_user_data');
      await prefs.remove('unlocked_universities');
      await prefs.remove('verified_university');
      await prefs.remove(AuthHttp.tokenKey);
      // Bir sonraki öğrenci öncekinin ilerlemesini görmesin
      await prefs.remove('local_mistakes');
      for (final k in prefs.getKeys().where((k) => k.startsWith('vocab_')).toList()) {
        await prefs.remove(k);
      }
      await Outbox.clear();
    } catch (_) {}
  }

  // --- Student Document Scanning & Verification ---
  Future<Map<String, dynamic>> scanStudentDocument({
    String? documentText,
    String? sampleKey,
    int userId = 1,
  }) async {
    try {
      final Map<String, dynamic> body = {};
      if (documentText != null) body['document_text'] = documentText;
      if (sampleKey != null) body['sample_key'] = sampleKey;

      final res = await AuthHttp.instance.post(
        Uri.parse('$baseUrl/api/student/scan-document'),
        headers: {'Content-Type': 'application/json'},
        body: json.encode(body),
      ).timeout(const Duration(seconds: 10));

      final data = json.decode(utf8.decode(res.bodyBytes));
      if (res.statusCode == 200) {
        final matchedUni = data['matched_university_id']?.toString() ?? 'itu';
        final user = await loadSavedUser() ?? <String, dynamic>{'id': userId, 'username': 'student'};
        user['verified_university'] = matchedUni;
        user['university_id'] = matchedUni;
        user['is_verified_student'] = 1;
        user['verification_status'] = 'verified';
        List<dynamic> unlocked = data['unlocked_universities'] ?? [matchedUni, 'general'];
        if (!unlocked.contains(matchedUni)) unlocked.add(matchedUni);
        user['unlocked_universities'] = unlocked;
        await saveCurrentUser(user);

        final prefs = await SharedPreferences.getInstance();
        await prefs.setString('current_uni_id', matchedUni);
        await prefs.setString('verified_university', matchedUni);
        await prefs.setStringList('unlocked_universities', unlocked.map((e) => e.toString()).toList());

        return {'success': true, ...data};
      } else {
        return {'success': false, 'message': data['detail'] ?? 'Belge doğrulanamadı.'};
      }
    } catch (_) {}
    // Belge yalnızca sunucuda doğrulanabilir; çevrimdışıyken onay verilmez.
    return {
      'success': false,
      'message': 'Belge doğrulaması için internet bağlantısı gerekiyor.',
    };
  }

  // --- 50 TL University Membership Paywall & 3D Secure ---
  Future<Map<String, dynamic>> initiate3DSecurePayment({
    required String universityId,
    String cardHolder = 'Ahmet Yılmaz',
    String cardNumber = '5528 7900 0000 0001',
    String expireMonth = '12',
    String expireYear = '28',
    String cvv = '123',
    double amountTry = 50.0,
    int userId = 1,
  }) async {
    try {
      final res = await AuthHttp.instance.post(
        Uri.parse('$baseUrl/api/membership/3d-init'),
        headers: {'Content-Type': 'application/json'},
        body: json.encode({
          'university_id': universityId,
          'card_holder': cardHolder,
          'card_number': cardNumber,
          'expire_month': expireMonth,
          'expire_year': expireYear,
          'cvv': cvv,
          'amount_try': amountTry,
        }),
      ).timeout(const Duration(seconds: 5));

      final data = json.decode(utf8.decode(res.bodyBytes));
      if (res.statusCode == 200) {
        return {'success': true, ...data};
      }
      return {'success': false, 'message': data['detail']?.toString() ?? 'Ödeme başlatılamadı.'};
    } catch (_) {}

    // Ödeme yalnızca sunucu üzerinden alınabilir; çevrimdışı "başarılı" yanıt üretilmez.
    return {'success': false, 'message': 'Ödeme için internet bağlantısı gerekiyor.'};
  }

  Future<Map<String, dynamic>> unlockUniversityMembership({
    required String universityId,
    String cardHolder = 'Öğrenci',
    String cardNumber = '4242 4242 4242 4242',
    String? sessionId,
    String? smsCode,
    int userId = 1,
  }) async {
    try {
      final Map<String, dynamic> body = {
        'university_id': universityId,
        'card_holder': cardHolder,
        'card_number': cardNumber,
      };
      if (sessionId != null) body['session_id'] = sessionId;
      if (smsCode != null) body['sms_code'] = smsCode;

      final res = await AuthHttp.instance.post(
        Uri.parse('$baseUrl/api/membership/unlock'),
        headers: {'Content-Type': 'application/json'},
        body: json.encode(body),
      ).timeout(const Duration(seconds: 10));

      final data = json.decode(utf8.decode(res.bodyBytes));
      if (res.statusCode == 200) {
        final user = await loadSavedUser();
        List<dynamic> unlockedList = data['unlocked_universities'] ?? [];
        if (!unlockedList.contains(universityId)) {
          unlockedList.add(universityId);
        }
        if (user != null) {
          user['unlocked_universities'] = unlockedList;
          await saveCurrentUser(user);
        }
        final prefs = await SharedPreferences.getInstance();
        await prefs.setStringList('unlocked_universities', unlockedList.map((e) => e.toString()).toList());

        return {'success': true, ...data};
      } else {
        return {'success': false, 'message': data['detail'] ?? 'Ödeme alınamadı.'};
      }
    } catch (_) {}

    // Kilit yalnızca sunucu onayıyla açılır; çevrimdışıyken ücretsiz açılmaz.
    return {'success': false, 'message': 'Ödeme için internet bağlantısı gerekiyor.'};
  }

  // --- PayTR ile üniversite paketi satın alma (sitedeki akışın aynısı) ---
  /// Ödemeyi başlatır: sunucu PayTR'den güvenli ödeme sayfası adresi alır. Kart bilgisi
  /// uygulamaya ya da sunucuya gelmez; PayTR'nin sayfasında girilir. Kilit burada AÇILMAZ,
  /// yalnızca PayTR'nin imzalı bildirimiyle sunucuda açılır.
  Future<Map<String, dynamic>> startPaytrPayment({
    required String universityId,
    required String phone,
  }) async {
    try {
      final res = await AuthHttp.instance.post(
        Uri.parse('$baseUrl/api/payment/paytr/token'),
        headers: {'Content-Type': 'application/json'},
        body: json.encode({
          'university_id': universityId,
          'user_phone': phone,
          'pre_info_accepted': true,
        }),
      ).timeout(const Duration(seconds: 15));
      final data = json.decode(utf8.decode(res.bodyBytes));
      if (res.statusCode == 200 && data['iframe_url'] != null) {
        return {'success': true, 'merchant_oid': data['merchant_oid'], 'iframe_url': data['iframe_url']};
      }
      var detail = data is Map ? data['detail'] : null;
      if (detail is List && detail.isNotEmpty) detail = 'Telefon numarasını kontrol edin (örn. 0532 123 45 67).';
      if (res.statusCode == 401) detail = 'Oturumunuzun süresi dolmuş; çıkış yapıp yeniden giriş yapın.';
      return {'success': false, 'message': detail?.toString() ?? 'Ödeme başlatılamadı.'};
    } catch (_) {
      return {'success': false, 'message': 'Ödeme için internet bağlantısı gerekiyor.'};
    }
  }

  /// Siparişin sunucudaki durumu: pending / success / failed / amount_mismatch (null: ulaşılamadı).
  Future<String?> getPaytrOrderStatus(String merchantOid) async {
    try {
      final res = await AuthHttp.instance
          .get(Uri.parse('$baseUrl/api/payment/paytr/orders/$merchantOid'))
          .timeout(const Duration(seconds: 6));
      if (res.statusCode != 200) return null;
      final data = json.decode(utf8.decode(res.bodyBytes));
      if (data['status'] == 'success') {
        final user = await loadSavedUser();
        if (user != null && data['unlocked_universities'] is List) {
          user['unlocked_universities'] = data['unlocked_universities'];
          await saveCurrentUser(user);
        }
      }
      return data['status']?.toString();
    } catch (_) {
      return null;
    }
  }

  Future<bool> checkUniversityAccess({
    required String universityId,
    int userId = 1,
  }) async {
    if (universityId == 'general' || universityId == 'all') return true;

    // 1. Check local session state first
    final user = await loadSavedUser();
    if (user != null) {
      if (user['verified_university'] == universityId) {
        return true;
      }
      final unlocked = user['unlocked_universities'];
      if (unlocked is List && unlocked.contains(universityId)) {
        return true;
      }
    }

    try {
      final prefs = await SharedPreferences.getInstance();
      final localUnlocked = prefs.getStringList('unlocked_universities');
      if (localUnlocked != null && localUnlocked.contains(universityId)) {
        return true;
      }
      final verifiedUni = prefs.getString('verified_university');
      if (verifiedUni == universityId) {
        return true;
      }
    } catch (_) {}

    // 2. Try remote backend check
    try {
      final res = await AuthHttp.instance.get(
        Uri.parse('$baseUrl/api/membership/check?university_id=$universityId'),
      ).timeout(const Duration(seconds: 3));
      if (res.statusCode == 200) {
        final data = json.decode(utf8.decode(res.bodyBytes));
        return data['has_access'] == true;
      }
    } catch (_) {}

    return false;
  }

  // --- Konusma alistirmasi: konusan yapay zeka ---
  // Dongu: ogrenci konusur -> DinlemeServisi sesi metne cevirir -> bu uclar -> EVREN
  // -> SpeechService robotun yanitini seslendirir. SES KAYDI SUNUCUYA HIC GITMIYOR.
  //
  // Turlar SENKRON: sunucu EVREN'i dusunme kapali cagiriyor, olculen sure ~1 saniye.
  // Puanlama ise arka planda surer; `konusmaDurumu` ile sorulur.

  /// Konusmayi baslatir. [kip] 'exam' (sinav provasi) ya da 'chat' (serbest sohbet).
  /// Hata ya da baglanti yoksa null doner.
  Future<KonusmaBaslangici?> konusmaBaslat({
    required String kip,
    String? gorevId,
    String seviye = 'B2',
    String? universiteId,
  }) async {
    final sahte = konusmaDebugSahte;
    if (sahte != null) {
      return sahte.baslat(kip: kip, gorevId: gorevId, seviye: seviye);
    }
    try {
      final res = await AuthHttp.instance.post(
        Uri.parse('$baseUrl/api/speaking/chat/start'),
        headers: {'Content-Type': 'application/json'},
        body: json.encode({
          'mode': kip,
          'task_id': gorevId,
          'level': seviye,
          'university_id': universiteId ?? 'general',
        }),
      ).timeout(const Duration(seconds: 30));
      if (res.statusCode == 200) {
        return KonusmaBaslangici.fromJson(
            json.decode(utf8.decode(res.bodyBytes)) as Map<String, dynamic>);
      }
    } catch (_) {}
    return null;
  }

  /// Ogrencinin soyledigini gonderir ve robotun karsiligini alir.
  Future<KonusmaTurYaniti?> konusmaTuru(String oturumId, String metin) async {
    final sahte = konusmaDebugSahte;
    if (sahte != null) return sahte.tur(oturumId, metin);
    try {
      final res = await AuthHttp.instance.post(
        Uri.parse('$baseUrl/api/speaking/chat/turn'),
        headers: {'Content-Type': 'application/json'},
        body: json.encode({'session_id': oturumId, 'text': metin}),
      ).timeout(const Duration(seconds: 40));
      if (res.statusCode == 200) {
        return KonusmaTurYaniti.fromJson(
            json.decode(utf8.decode(res.bodyBytes)) as Map<String, dynamic>);
      }
    } catch (_) {}
    return null;
  }

  /// Konusmayi kapatir ve puanlamayi baslatir. Yetersiz soz soylendiyse sunucu 422 doner;
  /// o zaman null doneriz ve ekran "biraz daha konus" der.
  Future<KonusmaDurumu?> konusmaBitir(String oturumId) async {
    final sahte = konusmaDebugSahte;
    if (sahte != null) return sahte.bitir(oturumId);
    try {
      final res = await AuthHttp.instance.post(
        Uri.parse('$baseUrl/api/speaking/chat/$oturumId/finish'),
        headers: {'Content-Type': 'application/json'},
      ).timeout(const Duration(seconds: 40));
      if (res.statusCode == 200) {
        return KonusmaDurumu.fromJson(
            json.decode(utf8.decode(res.bodyBytes)) as Map<String, dynamic>);
      }
    } catch (_) {}
    return null;
  }

  /// Puanlamanin durumu. 404/401 KALICI, 429 ve 5xx gecicidir; cagiran buna gore karar verir
  /// (yazma tarafinda 429'u "bos deneme" saymak odenmis sonucu kaybettiriyordu).
  Future<KonusmaDurumYaniti> konusmaDurumu(String oturumId) async {
    final sahte = konusmaDebugSahte;
    if (sahte != null) return sahte.durum(oturumId);
    try {
      final res = await AuthHttp.instance
          .get(Uri.parse('$baseUrl/api/speaking/chat/$oturumId'))
          .timeout(const Duration(seconds: 20));
      if (res.statusCode == 200) {
        return KonusmaDurumYaniti(
          durum: KonusmaDurumu.fromJson(
              json.decode(utf8.decode(res.bodyBytes)) as Map<String, dynamic>),
          durumKodu: 200,
        );
      }
      return KonusmaDurumYaniti(durumKodu: res.statusCode);
    } catch (_) {}
    return const KonusmaDurumYaniti();
  }
}

/// Testlerde konusma uclarinin yerine gecen arayuz.
@visibleForTesting
abstract class KonusmaApiSahtesi {
  Future<KonusmaBaslangici?> baslat({
    required String kip,
    String? gorevId,
    String seviye,
  });
  Future<KonusmaTurYaniti?> tur(String oturumId, String metin);
  Future<KonusmaDurumu?> bitir(String oturumId);
  Future<KonusmaDurumYaniti> durum(String oturumId);
}
