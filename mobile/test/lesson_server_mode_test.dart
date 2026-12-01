import 'dart:convert';
import 'dart:io';
import 'dart:math';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:prep_master/models/lesson_path.dart';
import 'package:prep_master/screens/lesson_screen.dart';
import 'package:prep_master/services/lesson_engine.dart';
import 'package:prep_master/services/speech_service.dart';
import 'package:prep_master/theme/app_theme.dart';

/// Mobil Konu Yolu dersi SUNUCU puanlamasıyla (01.12.2026): alıştırmalar sunucudan cevapsız gelir,
/// her cevap sunucuda puanlanır, sonuç ve lig XP'si sunucuda yazılır.
/// Fikstür sunucunun kendi kodundan üretilir: python scripts/make_mobile_lesson_fixture.py
final Map<String, dynamic> fx =
    jsonDecode(File('test/fixtures/server_lesson.json').readAsStringSync()) as Map<String, dynamic>;
final List<Map<String, dynamic>> publicEx =
    (fx['start']['exercises'] as List).cast<Map<String, dynamic>>();
final Map<int, Map<String, dynamic>> cases = {
  for (final c in (fx['cases'] as List).cast<Map<String, dynamic>>()) (c['key'] as num).toInt(): c,
};

class FakeServer {
  final calls = <String>[];
  final answers = <int, List<Object?>>{};
  int startStatus = 200;
  bool answerOffline = false;

  LessonServer api() => LessonServer(
        start: (nodeId) async {
          calls.add('start $nodeId');
          if (startStatus != 200) return const PathResponse(0, null, 'Sunucuya bağlanılamadı.');
          return PathResponse(200, (fx['start'] as Map).cast<String, dynamic>(), null);
        },
        answer: (sid, key, chosen) async {
          calls.add('answer $key');
          if (answerOffline) return const PathResponse(0, null, 'Sunucuya bağlanılamadı.');
          answers.putIfAbsent(key, () => []).add(chosen);
          final c = cases[key]!;
          final ok = jsonEncode(chosen) == jsonEncode(c['correct_chosen']);
          return PathResponse(200, (c[ok ? 'graded_correct' : 'graded_wrong'] as Map).cast<String, dynamic>(), null);
        },
        finish: (sid) async {
          calls.add('finish');
          return const PathResponse(200, {'status': 'ok', 'stars': 3, 'best_stars': 3, 'pct': 100, 'xp_gained': 15,
              'first_completion': true, 'next_topic': 'a1-04', 'league_xp': 15}, null);
        },
      );
}

/// Ekrandaki sunucu alıştırmasını, fikstürdeki doğru cevapla çözer.
Future<void> answerServerCorrectly(WidgetTester t, Map<String, dynamic> pub) async {
  final key = (pub['key'] as num).toInt();
  final c = cases[key]!;
  final ex = Exercise.fromServer(pub);
  Future<void> tapOption(int i) async {
    await t.ensureVisible(find.byKey(Key('lesson_option_$i')));
    await t.tap(find.byKey(Key('lesson_option_$i')));
    await t.pump();
    await t.tap(find.byKey(const Key('lesson_check')));
  }

  switch (ex.type) {
    case ExerciseType.choice:
    case ExerciseType.listen:
    case ExerciseType.dialogue:
      await tapOption(ex.options.indexOf(c['correct_chosen'] as String));
      break;
    case ExerciseType.quiz:
      await tapOption(ex.optionIds.indexOf((c['correct_chosen'] as num).toInt()));
      break;
    case ExerciseType.order:
      for (final id in (c['correct_chosen'] as List)) {
        final i = ex.tokenIds.indexOf((id as num).toInt());
        await t.ensureVisible(find.byKey(Key('lesson_token_$i')));
        await t.tap(find.byKey(Key('lesson_token_$i')));
        await t.pump();
      }
      await t.tap(find.byKey(const Key('lesson_check')));
      break;
    case ExerciseType.type:
      await t.enterText(find.byKey(const Key('lesson_type_input')), c['correct_chosen'] as String);
      await t.pump();
      await t.tap(find.byKey(const Key('lesson_check')));
      break;
    case ExerciseType.match:
      for (final p in ex.pairs) {
        await t.ensureVisible(find.byKey(Key('lesson_match_en_${p.key}')));
        await t.tap(find.byKey(Key('lesson_match_en_${p.key}')));
        await t.pump();
        await t.ensureVisible(find.byKey(Key('lesson_match_tr_${p.value}')));
        await t.tap(find.byKey(Key('lesson_match_tr_${p.value}')));
        await t.pump();
      }
      break;
  }
  await t.pumpAndSettle();
}

Future<void> pumpLesson(WidgetTester t, FakeServer s, {ResultSender? sender}) async {
  t.view.devicePixelRatio = 2.0;
  t.view.physicalSize = const Size(412, 915) * 2.0;
  addTearDown(t.view.resetPhysicalSize);
  addTearDown(t.view.resetDevicePixelRatio);
  await t.pumpWidget(MaterialApp(
    theme: AppTheme.lightTheme,
    home: LessonScreen(
      kind: 'topic',
      id: fx['node_id'] as String,
      random: Random(1),
      loader: (k, i) async => PathResponse(200, (fx['bundle'] as Map).cast<String, dynamic>(), null),
      sender: sender ?? ({required nodeId, required correct, required total}) async => throw 'çevrimdışı yol kullanılmamalı',
      server: s.api(),
    ),
  ));
  await t.pumpAndSettle();
}

void main() {
  setUp(() => SpeechService.debugOverride = (text, {required bool slow}) async => true);
  tearDown(() => SpeechService.debugOverride = null);

  group('Sunucu alıştırma biçimi', () {
    test('Fikstür bütün alıştırma türlerini içerir ve cevap sızdırmaz', () {
      expect(publicEx.map((e) => e['type']).toSet(),
          {'choice', 'listen', 'match', 'order', 'quiz', 'type', 'dialogue'});
      for (final e in publicEx) {
        expect(e.containsKey('answer'), isFalse);
        expect(e.containsKey('full'), isFalse);
      }
    });

    test('Boşluk doldurma: şık kimlikleri okunur, doğru şık sunucu yanıtıyla açılır', () {
      final pub = publicEx.firstWhere((e) => e['type'] == 'quiz');
      final ex = Exercise.fromServer(pub);
      expect(ex.display, pub['q']);
      expect(ex.optionIds.length, ex.options.length);
      expect(ex.answer, '');
      final c = cases[ex.key]!;
      final shown = ex.revealed(correctText: c['graded_correct']['correct_text'] as String);
      expect(shown.answer, ex.options[ex.optionIds.indexOf((c['correct_chosen'] as num).toInt())]);
      expect(shown.answerText, c['graded_correct']['correct_text']);
    });

    test('Konuşmayı tamamla: doğru cevap ve Türkçesi ayrılır', () {
      final pub = publicEx.firstWhere((e) => e['type'] == 'dialogue');
      final ex = Exercise.fromServer(pub);
      expect(ex.context, isNotEmpty);
      final shown = ex.revealed(correctText: cases[ex.key]!['graded_correct']['correct_text'] as String);
      expect(shown.answer, cases[ex.key]!['correct_chosen']);
      expect(shown.answerText, cases[ex.key]!['graded_correct']['correct_text']);
    });

    test('Yeniden karıştırma kelime ve şık kimliklerini yerinden koparmaz', () {
      for (final type in ['order', 'quiz']) {
        final ex = Exercise.fromServer(publicEx.firstWhere((e) => e['type'] == type));
        final again = ex.reshuffled(Random(5));
        final before = type == 'order'
            ? {for (var i = 0; i < ex.tokens.length; i++) ex.tokenIds[i]: ex.tokens[i]}
            : {for (var i = 0; i < ex.options.length; i++) ex.optionIds[i]: ex.options[i]};
        final after = type == 'order'
            ? {for (var i = 0; i < again.tokens.length; i++) again.tokenIds[i]: again.tokens[i]}
            : {for (var i = 0; i < again.options.length; i++) again.optionIds[i]: again.options[i]};
        expect(after, before, reason: type);
      }
    });
  });

  testWidgets('Ders sunucuda puanlanır: her cevap sunucuya gider, sonuç sunucudan gelir', (t) async {
    final s = FakeServer();
    await pumpLesson(t, s);
    expect(s.calls.first, 'start ${fx['node_id']}');
    await t.tap(find.byKey(const Key('lesson_start')));
    await t.pumpAndSettle();

    for (final pub in publicEx) {
      expect(find.text(pub['prompt'] as String), findsWidgets);
      await answerServerCorrectly(t, pub);
      expect(find.text('Doğru cevap:'), findsNothing, reason: '${pub['type']}');
      await t.tap(find.byKey(const Key('lesson_continue')));
      await t.pumpAndSettle();
    }
    expect(s.answers.length, publicEx.length);
    expect(s.calls.last, 'finish');
    expect(find.text('Kusursuz!'), findsOneWidget);
  });

  testWidgets('Atlanan alıştırma sunucuya yanlış bildirilir ve doğru cevap sunucudan açılır', (t) async {
    final s = FakeServer();
    await pumpLesson(t, s);
    await t.tap(find.byKey(const Key('lesson_start')));
    await t.pumpAndSettle();
    final first = publicEx.first;
    await t.tap(find.byKey(const Key('lesson_skip')));
    await t.pumpAndSettle();
    final key = (first['key'] as num).toInt();
    expect(s.answers[key], hasLength(1));
    expect(find.text('Doğru cevap:'), findsOneWidget);
    final reveal = Exercise.fromServer(first).revealed(
        correctText: cases[key]!['graded_wrong']['correct_text'] as String);
    expect(find.text(reveal.answerText), findsWidgets);
  });

  testWidgets('Cevap gönderilemezse alıştırma yerinde kalır', (t) async {
    final s = FakeServer()..answerOffline = true;
    await pumpLesson(t, s);
    await t.tap(find.byKey(const Key('lesson_start')));
    await t.pumpAndSettle();
    await t.tap(find.byKey(const Key('lesson_skip')));
    await t.pumpAndSettle();
    expect(find.text('Sunucuya bağlanılamadı.'), findsOneWidget);
    expect(find.byKey(const Key('lesson_continue')), findsNothing);
    expect(find.byKey(const Key('lesson_skip')), findsOneWidget);
  });

  testWidgets('Sunucuya ulaşılamazsa ders telefonda çalışır ve eski yolla kaydedilir', (t) async {
    final s = FakeServer()..startStatus = 0;
    Map<String, int>? sent;
    await pumpLesson(t, s, sender: ({required nodeId, required correct, required total}) async {
      sent = {'correct': correct, 'total': total};
      return const PathResponse(200, {'stars': 0, 'xp_gained': 0}, null);
    });
    await t.tap(find.byKey(const Key('lesson_start')));
    await t.pumpAndSettle();
    for (var i = 0; i < 5; i++) {
      await t.tap(find.byKey(const Key('lesson_skip')));
      await t.pumpAndSettle();
      await t.tap(find.byKey(const Key('lesson_continue')));
      await t.pumpAndSettle();
    }
    expect(s.calls.where((c) => c.startsWith('answer')), isEmpty);
    expect(find.text('Kalplerin bitti'), findsOneWidget);
    expect(sent, isNull); // kalpler bitince sonuç gönderilmez
  });
}
