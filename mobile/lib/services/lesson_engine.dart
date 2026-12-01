import 'dart:math';

/// Konu Yolu alıştırma türleri.
enum ExerciseType { choice, listen, match, order, quiz, type, dialogue }

/// Örnek konuşmanın bir satırı (A/B).
class DialogueLine {
  final String who;
  final String en;
  final String tr;
  const DialogueLine(this.who, this.en, this.tr);
}

/// Tek bir alıştırma. Seçenekli türlerde [answer] doğru seçeneğin metnidir.
class Exercise {
  final int key;
  final ExerciseType type;
  final String prompt;
  final String? display;
  final String? speak;
  final List<String> options;
  final String answer;
  final bool speakAnswer;
  final bool long;
  final List<MapEntry<String, String>> pairs; // eşleştirme: en -> tr
  final List<String> tokens; // cümle kurma
  final String? explain;
  final String? full; // boşluk doldurmanın tam cümlesi
  final List<DialogueLine> context; // konuşmayı tamamla: önceki satırlar
  final String? translation; // doğru cevabın Türkçesi
  // Sunucu puanlamasında seçeneklerin/kelimelerin sunucudaki kimlikleri ([options]/[tokens] ile aynı sırada).
  final List<int> optionIds;
  final List<int> tokenIds;

  const Exercise({
    required this.key,
    required this.type,
    required this.prompt,
    this.display,
    this.speak,
    this.options = const [],
    this.answer = '',
    this.speakAnswer = false,
    this.long = false,
    this.pairs = const [],
    this.tokens = const [],
    this.explain,
    this.full,
    this.context = const [],
    this.translation,
    this.optionIds = const [],
    this.tokenIds = const [],
  });

  Exercise _copy({
    List<String>? options,
    List<int>? optionIds,
    List<String>? tokens,
    List<int>? tokenIds,
    String? answer,
    String? explain,
    String? full,
    String? translation,
  }) =>
      Exercise(
        key: key,
        type: type,
        prompt: prompt,
        display: display,
        speak: speak,
        options: options ?? this.options,
        answer: answer ?? this.answer,
        speakAnswer: speakAnswer,
        long: long,
        pairs: pairs,
        tokens: tokens ?? this.tokens,
        explain: explain ?? this.explain,
        full: full ?? this.full,
        context: context,
        translation: translation ?? this.translation,
        optionIds: optionIds ?? this.optionIds,
        tokenIds: tokenIds ?? this.tokenIds,
      );

  /// Yanlış yapılıp dersin sonuna geri gelen kopya: seçenekler/kelimeler yeniden karışır.
  /// Sunucu kimlikleri seçeneklerle birlikte karışır (yerleri birbirinden kopmaz).
  Exercise reshuffled(Random rnd) {
    final o = List<int>.generate(options.length, (i) => i)..shuffle(rnd);
    final t = List<int>.generate(tokens.length, (i) => i)..shuffle(rnd);
    return _copy(
      options: [for (final i in o) options[i]],
      optionIds: optionIds.length == options.length ? [for (final i in o) optionIds[i]] : optionIds,
      tokens: [for (final i in t) tokens[i]],
      tokenIds: tokenIds.length == tokens.length ? [for (final i in t) tokenIds[i]] : tokenIds,
    );
  }

  /// Sunucunun gönderdiği cevapsız alıştırma (backend/lesson_exercises.py public_exercise).
  /// Doğru cevap ekranda ancak sunucu puanladıktan sonra [revealed] ile görünür.
  factory Exercise.fromServer(Map<String, dynamic> m) {
    final type = ExerciseType.values.firstWhere((t) => t.name == m['type'], orElse: () => ExerciseType.choice);
    final rawOptions = (m['options'] as List?) ?? const [];
    final options = <String>[];
    final optionIds = <int>[];
    for (final o in rawOptions) {
      if (o is Map) {
        options.add('${o['t']}');
        optionIds.add((o['i'] as num).toInt());
      } else {
        options.add('$o');
      }
    }
    final rawTokens = (m['tokens'] as List?) ?? const [];
    return Exercise(
      key: (m['key'] as num).toInt(),
      type: type,
      prompt: '${m['prompt'] ?? ''}',
      display: (m['q'] ?? m['display']) as String?,
      speak: m['speak'] as String?,
      options: options,
      optionIds: optionIds,
      speakAnswer: m['speakAnswer'] == true,
      long: m['long'] == true || type == ExerciseType.quiz || type == ExerciseType.dialogue,
      pairs: [
        for (final p in (m['pairs'] as List?) ?? const [])
          if (p is Map) MapEntry('${p['en']}', '${p['tr']}'),
      ],
      tokens: [for (final t in rawTokens) if (t is Map) '${t['w']}'],
      tokenIds: [for (final t in rawTokens) if (t is Map) (t['id'] as num).toInt()],
      context: [
        for (final l in (m['context'] as List?) ?? const [])
          if (l is Map) DialogueLine('${l['who']}', '${l['en']}', '${l['tr'] ?? ''}'),
      ],
    );
  }

  /// Sunucunun puanlama yanıtıyla doğru cevabı ekrana açar (correct_text, explain).
  Exercise revealed({required String correctText, String? explain}) {
    switch (type) {
      case ExerciseType.quiz:
        final opt = options.firstWhere((o) => (display ?? '').replaceFirst('___', o) == correctText,
            orElse: () => '');
        return _copy(answer: opt, full: correctText, explain: explain);
      case ExerciseType.dialogue:
        final opt = options.firstWhere((o) => correctText == o || correctText.startsWith('$o ('),
            orElse: () => correctText);
        final rest = correctText.length > opt.length + 2 && correctText.startsWith('$opt (')
            ? correctText.substring(opt.length + 2, correctText.length - 1)
            : null;
        return _copy(answer: opt, translation: rest);
      case ExerciseType.match:
        return this;
      default:
        return _copy(answer: correctText);
    }
  }

  /// Ekranda gösterilecek doğru cevap.
  String get answerText {
    if (type == ExerciseType.quiz) return full ?? answer;
    if (type == ExerciseType.dialogue && translation != null) return '$answer ($translation)';
    if (type == ExerciseType.match) return pairs.map((p) => '${p.key} = ${p.value}').join(' · ');
    return answer;
  }
}

List<T> _shuffle<T>(List<T> list, Random rnd) => List<T>.of(list)..shuffle(rnd);

class _Item {
  final String en;
  final String tr;
  const _Item(this.en, this.tr);
}

/// Sunucudan gelen ders paketinden (bir ya da birkaç konu) alıştırma listesi üretir.
/// Sıra kolaydan zora: önce tanıma, sonra eşleştirme/dinleme, en sonda cümle kurma ve yazma.
class LessonEngine {
  static List<Exercise> build(Map<String, dynamic> bundle, {Random? random, bool tts = true}) {
    final rnd = random ?? Random();
    final topics = ((bundle['topics'] as List?) ?? const []).cast<Map<String, dynamic>>();
    final level = (bundle['level'] as String?) ?? '';
    final vocab = <_Item>[];
    final phrases = <_Item>[];
    final quiz = <Map<String, dynamic>>[];
    final dialogues = <List<DialogueLine>>[];
    for (final t in topics) {
      for (final v in (t['vocab'] as List? ?? const [])) {
        vocab.add(_Item('${v['en']}', '${v['tr']}'));
      }
      for (final p in (t['phrases'] as List? ?? const [])) {
        phrases.add(_Item('${p['en']}', '${p['tr']}'));
      }
      for (final q in (t['quiz'] as List? ?? const [])) {
        quiz.add(Map<String, dynamic>.from(q as Map));
      }
      final sp = t['speaking'];
      final dl = sp is Map ? sp['dialogue'] : null;
      if (dl is List && dl.length >= 2) {
        dialogues.add([for (final l in dl) DialogueLine('${l['who']}', '${l['en']}', '${l['tr']}')]);
      }
    }
    if (vocab.length < 8 || phrases.length < 3 || quiz.length < 4) return const [];

    final v = _shuffle(vocab, rnd);
    final ph = _shuffle(phrases, rnd);
    final qz = _shuffle(quiz, rnd);
    var key = 0;

    Exercise choice(_Item item, {required bool enToTr}) {
      final others = _shuffle(vocab.where((x) => x.en != item.en).toList(), rnd).take(3);
      return Exercise(
        key: key++,
        type: ExerciseType.choice,
        prompt: enToTr ? 'Bu kelimenin anlamı ne?' : 'Bunun İngilizcesi hangisi?',
        display: enToTr ? item.en : item.tr,
        speak: enToTr ? item.en : null,
        speakAnswer: !enToTr,
        options: _shuffle([enToTr ? item.tr : item.en, ...others.map((o) => enToTr ? o.tr : o.en)], rnd),
        answer: enToTr ? item.tr : item.en,
      );
    }

    Exercise listen(_Item item) {
      if (!tts) return choice(item, enToTr: true);
      final others = _shuffle(vocab.where((x) => x.en != item.en).toList(), rnd).take(3);
      return Exercise(
        key: key++,
        type: ExerciseType.listen,
        prompt: 'Duyduğun kelimeyi seç',
        speak: item.en,
        options: _shuffle([item.en, ...others.map((o) => o.en)], rnd),
        answer: item.en,
      );
    }

    Exercise match(List<_Item> items) => Exercise(
          key: key++,
          type: ExerciseType.match,
          prompt: 'Eşleri bul',
          pairs: [for (final i in items) MapEntry(i.en, i.tr)],
        );

    Exercise order(_Item phrase) {
      final words = phrase.en.trim().split(RegExp(r'\s+'));
      final extra = <String>[];
      if (!level.startsWith('A')) {
        final lower = words.map((w) => w.toLowerCase().replaceAll(RegExp(r'[.,!?]'), '')).toSet();
        extra.addAll(_shuffle(
          vocab.where((x) => !x.en.contains(' ') && !lower.contains(x.en.toLowerCase())).map((x) => x.en).toList(),
          rnd,
        ).take(2));
      }
      return Exercise(
        key: key++,
        type: ExerciseType.order,
        prompt: 'Cümleyi İngilizce kur',
        display: phrase.tr,
        speak: phrase.en,
        tokens: _shuffle([...words, ...extra], rnd),
        answer: words.join(' '),
      );
    }

    Exercise quizEx(Map<String, dynamic> q) {
      final opts = (q['options'] as List).map((o) => '$o').toList();
      final ans = opts[(q['answer'] as num).toInt()];
      final text = '${q['q']}';
      return Exercise(
        key: key++,
        type: ExerciseType.quiz,
        prompt: 'Boşluğu doldur',
        display: text,
        options: _shuffle(opts, rnd),
        answer: ans,
        explain: q['explain_tr'] as String?,
        full: text.replaceFirst('___', ans),
        long: true,
      );
    }

    Exercise phraseChoice(_Item phrase) {
      final others = _shuffle(phrases.where((x) => x.en != phrase.en).toList(), rnd).take(3);
      return Exercise(
        key: key++,
        type: ExerciseType.choice,
        prompt: 'Bu cümle ne anlama geliyor?',
        display: phrase.en,
        speak: phrase.en,
        long: true,
        options: _shuffle([phrase.tr, ...others.map((o) => o.tr)], rnd),
        answer: phrase.tr,
      );
    }

    final replies = [for (final d in dialogues) for (final l in d) if (l.who == 'B') l.en];
    final replyPool = replies.length >= 4 ? replies : [...replies, ...phrases.map((p) => p.en)];

    Exercise? dialogueEx(List<DialogueLine>? d) {
      if (d == null) return null;
      final bIdx = [for (var i = 1; i < d.length; i++) if (d[i].who == 'B') i];
      if (bIdx.isEmpty) return null;
      final i = bIdx[rnd.nextInt(bIdx.length)];
      final answer = d[i].en;
      final pool = _shuffle(replyPool.where((r) => r != answer).toSet().toList(), rnd).take(3).toList();
      if (pool.length < 2) return null;
      return Exercise(
        key: key++,
        type: ExerciseType.dialogue,
        prompt: 'Konuşmayı tamamla',
        context: d.sublist(i - 3 < 0 ? 0 : i - 3, i),
        options: _shuffle([answer, ...pool], rnd),
        answer: answer,
        speak: answer,
        translation: d[i].tr,
        long: true,
      );
    }

    Exercise typeEx(_Item item) => Exercise(
          key: key++,
          type: ExerciseType.type,
          prompt: 'İngilizcesini yaz',
          display: item.tr,
          speak: item.en,
          answer: item.en,
        );

    if (topics.length == 1 || vocab.length < 11 || quiz.length < 5) {
      return <Exercise?>[
        choice(v[0], enToTr: true), choice(v[1], enToTr: true), choice(v[2], enToTr: false),
        match(v.sublist(3, 8)),
        listen(v[4]),
        order(ph[0]), quizEx(qz[0]), quizEx(qz[1]),
        phraseChoice(ph[1]), dialogueEx(dialogues.isEmpty ? null : dialogues.first), typeEx(v[5]), order(ph[2]),
        quizEx(qz[2]), quizEx(qz[3]),
      ].whereType<Exercise>().toList();
    }
    final dl = _shuffle(dialogues, rnd);
    return <Exercise?>[
      choice(v[0], enToTr: true), choice(v[1], enToTr: false), choice(v[2], enToTr: true),
      match(v.sublist(3, 8)),
      listen(v[8]),
      order(ph[0]), quizEx(qz[0]), dialogueEx(dl.isEmpty ? null : dl[0]), quizEx(qz[1]), phraseChoice(ph[1]),
      typeEx(v[9]), quizEx(qz[2]), dialogueEx(dl.length > 1 ? dl[1] : null), order(ph[2]), quizEx(qz[3]),
      typeEx(v[10]), quizEx(qz[4]),
    ].whereType<Exercise>().toList();
  }

  /// Karşılaştırma için sadeleştirme: küçük harf, noktalama yok, tek boşluk.
  static String normalize(String s) => s
      .toLowerCase()
      .replaceAll('’', "'")
      .replaceAll(RegExp(r'[.,!?;:"]'), '')
      .replaceAll(RegExp(r'\s+'), ' ')
      .trim();

  static String _stripArticle(String s) => s.replaceFirst(RegExp(r'^(to|a|an|the) '), '');

  /// Yazma alıştırması: baştaki to/a/an/the yok sayılır; 5+ harfli cevapta tek harf hatası kabul edilir.
  static ({bool ok, bool typo}) checkTyped(String input, String answer) {
    final a = _stripArticle(normalize(input));
    final b = _stripArticle(normalize(answer));
    if (a.isEmpty) return (ok: false, typo: false);
    if (a == b) return (ok: true, typo: false);
    if (b.length >= 5 && _distance(a, b) <= 1) return (ok: true, typo: true);
    return (ok: false, typo: false);
  }

  static int _distance(String a, String b) {
    if ((a.length - b.length).abs() > 1) return 2;
    final prev = List<int>.generate(b.length + 1, (i) => i);
    for (var i = 1; i <= a.length; i++) {
      var diag = prev[0];
      prev[0] = i;
      for (var j = 1; j <= b.length; j++) {
        final tmp = prev[j];
        prev[j] = [prev[j] + 1, prev[j - 1] + 1, diag + (a[i - 1] == b[j - 1] ? 0 : 1)].reduce(min);
        diag = tmp;
      }
    }
    return prev[b.length];
  }

  /// Sunucuyla aynı yıldız eşikleri (%90 üç, %70 iki, %50 bir).
  static int starsFor(int pct) => pct >= 90 ? 3 : pct >= 70 ? 2 : pct >= 50 ? 1 : 0;
}
