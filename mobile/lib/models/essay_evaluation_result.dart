class EssayEvaluationResult {
  final int overallScore;
  final String estimatedCefr;
  final bool isPassing;
  final int wordCount;
  final int paragraphCount;
  final double avgSentenceLength;
  final int taskAchievementScore;
  final int coherenceCohesionScore;
  final int lexicalResourceScore;
  final int grammaticalRangeScore;
  final List<String> detectedTransitions;
  final List<String> detectedAcademicWords;
  final List<String> informalWordsFound;
  final List<String> strengthsTr;
  final List<String> improvementsTr;

  // Arka plan degerlendirmesi (01.12.2026). EVREN cagrisi 38-60 saniye surdugu icin sunucu
  // kural tabanli puani hemen donuyor, ayrintili degerlendirmeyi arka planda surduruyor.
  //   evaluationId -> durumu sorulacak kayit; yoksa null (kisa metin, anahtar yok, sira dolu)
  //   evrenPending -> arka planda bir EVREN isi suruyor mu
  //   status       -> yalnizca durum ucundan gelir: 'pending' | 'done' | 'failed'
  //   scorer       -> puan kimden geldi: 'rules' | 'evren'
  final String? evaluationId;
  final bool evrenPending;
  final String status;
  final String scorer;

  bool get evrenPuani => scorer == 'evren';

  EssayEvaluationResult({
    required this.overallScore,
    required this.estimatedCefr,
    required this.isPassing,
    required this.wordCount,
    required this.paragraphCount,
    required this.avgSentenceLength,
    required this.taskAchievementScore,
    required this.coherenceCohesionScore,
    required this.lexicalResourceScore,
    required this.grammaticalRangeScore,
    required this.detectedTransitions,
    required this.detectedAcademicWords,
    required this.informalWordsFound,
    required this.strengthsTr,
    required this.improvementsTr,
    this.evaluationId,
    this.evrenPending = false,
    this.status = 'done',
    this.scorer = 'rules',
  });

  factory EssayEvaluationResult.fromJson(Map<String, dynamic> json) {
    return EssayEvaluationResult(
      overallScore: json['overall_score'] ?? 0,
      estimatedCefr: json['estimated_cefr'] ?? 'B2',
      isPassing: json['is_passing'] ?? false,
      wordCount: json['word_count'] ?? 0,
      paragraphCount: json['paragraph_count'] ?? 0,
      avgSentenceLength: (json['avg_sentence_length'] as num?)?.toDouble() ?? 0.0,
      taskAchievementScore: json['task_achievement_score'] ?? 0,
      coherenceCohesionScore: json['coherence_cohesion_score'] ?? 0,
      lexicalResourceScore: json['lexical_resource_score'] ?? 0,
      grammaticalRangeScore: json['grammatical_range_score'] ?? 0,
      detectedTransitions: (json['detected_transitions'] as List? ?? []).map((e) => e.toString()).toList(),
      detectedAcademicWords: (json['detected_academic_words'] as List? ?? []).map((e) => e.toString()).toList(),
      informalWordsFound: (json['informal_words_found'] as List? ?? []).map((e) => e.toString()).toList(),
      strengthsTr: (json['strengths_tr'] as List? ?? []).map((e) => e.toString()).toList(),
      improvementsTr: (json['improvements_tr'] as List? ?? []).map((e) => e.toString()).toList(),
      evaluationId: json['evaluation_id'] as String?,
      evrenPending: json['evren_pending'] == true,
      // POST yaniti 'status' tasimaz; orada is henuz baslamis ya da hic baslamamistir.
      status: (json['status'] as String?) ?? (json['evren_pending'] == true ? 'pending' : 'done'),
      scorer: (json['scorer'] as String?) ?? 'rules',
    );
  }
}

/// Arka plan yazma degerlendirmesinin durum sorgusunun sonucu.
///
/// `sonuc` null ise istek basarisiz oldu ve `durumKodu` neden oldugunu soyler:
///   404 / 401 -> KALICI: kayit yok, baskasina ait ya da oturum dustu; bir daha denemenin
///                anlami yok.
///   429       -> HIZ SINIRI: gecici. "Bos deneme" sayilmamali, yoksa ayni cikis IP'si
///                arkasindaki ogrenci odenmis EVREN sonucunu kalici olarak kaybeder.
///   5xx / 0   -> gecici sunucu ya da ag hatasi; bir sonraki turda yine denenir.
class YazmaDurumYaniti {
  final EssayEvaluationResult? sonuc;
  final int durumKodu; // 0 = ag hatasi ya da zaman asimi

  const YazmaDurumYaniti({this.sonuc, this.durumKodu = 0});

  bool get kalici => durumKodu == 404 || durumKodu == 401;
  bool get hizSiniri => durumKodu == 429;
}
