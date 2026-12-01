import 'dart:convert';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:prep_master/models/listening_track.dart';
import 'package:prep_master/screens/listening_screen.dart';
import 'package:prep_master/services/lecture_audio.dart';
import 'package:prep_master/services/speech_service.dart';

/// Mobilde dinleme parçaları gerçek MP3 ile çalınır (01.12.2026'ya kadar oynat düğmesi yalnızca
/// ilerleme çubuğunu kaydırıyordu, hiç ses yoktu). Gerçek oynatıcı Android MediaPlayer; burada sahtesi.
class FakeAudio implements LectureAudioBackend {
  final calls = <String>[];
  late void Function(int) onPrepared;
  late void Function() onCompleted;
  late void Function(String) onError;
  int position = 0;
  int duration = 90000;
  bool playing = false;

  @override
  void setListeners({
    required void Function(int durationMs) onPrepared,
    required void Function() onCompleted,
    required void Function(String error) onError,
  }) {
    this.onPrepared = onPrepared;
    this.onCompleted = onCompleted;
    this.onError = onError;
  }

  @override
  Future<void> load(String url) async => calls.add('load $url');

  @override
  Future<bool> play() async {
    calls.add('play');
    playing = true;
    return true;
  }

  @override
  Future<void> pause() async {
    calls.add('pause');
    playing = false;
  }

  @override
  Future<void> seek(int ms) async => calls.add('seek $ms');

  @override
  Future<void> setSpeed(double speed) async => calls.add('speed $speed');

  @override
  Future<LectureAudioState> state() async =>
      LectureAudioState(prepared: true, playing: playing, positionMs: position, durationMs: duration);

  @override
  Future<void> release() async => calls.add('release');
}

const kUrl = 'https://ses.prepkampus.com/listening/lis_itu_a1_01.9ffcb374.mp3';

ListeningTrack track({String audioUrl = kUrl}) => ListeningTrack.fromJson({
      'id': 'lis_test',
      'university_id': 'itu',
      'level': 'B1',
      'type': 'while_listening',
      'title': 'Deneme Dersi',
      'subtitle': 'Alt başlık',
      'lecture_duration_seconds': 90,
      'audio_script': 'Good morning everyone.',
      'questions': [],
      'audio_url': audioUrl,
    });

void main() {
  late FakeAudio fake;
  final spoken = <String>[];

  setUp(() {
    fake = FakeAudio();
    debugLectureAudioBackendFactory = () => fake;
    spoken.clear();
    SpeechService.debugOverride = (text, {required bool slow}) async {
      spoken.add(text);
      return true;
    };
  });

  tearDown(() {
    debugLectureAudioBackendFactory = null;
    SpeechService.debugOverride = null;
  });

  Future<void> open(WidgetTester t, ListeningTrack tr) async {
    await t.pumpWidget(MaterialApp(home: ListeningRunnerScreen(track: tr)));
    await t.pump();
  }

  group('Adres denetimi', () {
    test('Yalnızca ses.prepkampus.com/listening altındaki MP3 kabul edilir', () {
      expect(allowedAudioUrl(kUrl), kUrl);
      expect(allowedAudioUrl('  $kUrl  '), kUrl);
      expect(allowedAudioUrl('http://ses.prepkampus.com/listening/a.mp3'), isNull);
      expect(allowedAudioUrl('https://kotu.example.com/listening/a.mp3'), isNull);
      expect(allowedAudioUrl('https://ses.prepkampus.com/listening/../a.mp3'), isNull);
      expect(allowedAudioUrl(''), isNull);
      expect(allowedAudioUrl(null), isNull);
    });

    test('Süre biçimi', () {
      expect(formatAudioTime(0), '0:00');
      expect(formatAudioTime(65000), '1:05');
      expect(formatAudioTime(600000), '10:00');
    });

    test('Model audio_url alanını okur', () {
      expect(track().audioUrl, kUrl);
      expect(ListeningTrack.fromJson({'id': 'x'}).audioUrl, '');
    });

    test('Uygulamaya gömülü bütün dinleme parçalarının geçerli bir ses adresi var', () {
      final list = jsonDecode(File('assets/data/listening.json').readAsStringSync()) as List;
      expect(list, isNotEmpty);
      for (final item in list) {
        final t = ListeningTrack.fromJson(item as Map<String, dynamic>);
        expect(allowedAudioUrl(t.audioUrl), isNotNull, reason: t.id);
      }
    });
  });

  group('Dinleme ekranı', () {
    testWidgets('Kayıt yüklenir, hazır olunca seçili hızla çalınır', (t) async {
      await open(t, track());
      expect(fake.calls, ['load $kUrl']);
      expect(find.text('Ses kaydı yükleniyor...'), findsOneWidget);

      // Hazır olmadan dokunmak çalmaz, uyarı verir.
      await t.tap(find.byIcon(Icons.play_arrow));
      await t.pump();
      expect(fake.calls.contains('play'), isFalse);
      expect(find.textContaining('yükleniyor, birkaç saniye'), findsOneWidget);

      fake.onPrepared(90000);
      await t.pump();
      await t.tap(find.text('1.25x'));
      await t.pump();
      await t.tap(find.byIcon(Icons.play_arrow));
      await t.pump();
      expect(fake.calls, containsAllInOrder(['speed 1.25', 'play']));
      expect(find.byIcon(Icons.pause), findsOneWidget);

      // İlerleme gerçek oynatıcıdan okunur.
      fake.position = 30000;
      await t.pump(const Duration(milliseconds: 350));
      await t.pump();
      expect(find.text('0:30 / 1:30'), findsOneWidget);

      await t.tap(find.byIcon(Icons.pause));
      await t.pump();
      expect(fake.calls.last, 'pause');
    });

    testWidgets('Kayıt bitince "Dinleme Bitti" görünür, yeniden çalmak baştan başlatır', (t) async {
      await open(t, track());
      fake.onPrepared(90000);
      await t.pump();
      await t.tap(find.byIcon(Icons.play_arrow));
      await t.pump();
      fake.onCompleted();
      await t.pump();
      expect(find.text('✓ Dinleme Bitti'), findsOneWidget);
      expect(find.text('1:30 / 1:30'), findsOneWidget);

      await t.tap(find.byIcon(Icons.play_arrow));
      await t.pump();
      expect(fake.calls, containsAllInOrder(['seek 0', 'play']));
      await t.tap(find.byIcon(Icons.pause));
      await t.pump();
    });

    testWidgets('Kayıt yüklenemezse uyarı çıkar ve metin telefonun sesiyle okunur', (t) async {
      await open(t, track());
      fake.onError('1/-1004');
      await t.pump();
      expect(find.byKey(const Key('listening-audio-error')), findsOneWidget);

      await t.tap(find.byIcon(Icons.play_arrow));
      await t.pump();
      expect(spoken, ['Good morning everyone.']);
      expect(fake.calls.contains('play'), isFalse);
      await t.tap(find.byIcon(Icons.pause));
      await t.pump();
    });

    testWidgets('İzin verilmeyen adres çalınmaz, yedek okuma kullanılır', (t) async {
      await open(t, track(audioUrl: 'https://kotu.example.com/listening/x.mp3'));
      expect(fake.calls, isEmpty);
      expect(find.textContaining('ses kaydı yok'), findsOneWidget);
      await t.tap(find.byIcon(Icons.play_arrow));
      await t.pump();
      expect(spoken, hasLength(1));
      await t.tap(find.byIcon(Icons.pause));
      await t.pump();
    });

    testWidgets('Ekran kapanınca oynatıcı serbest bırakılır', (t) async {
      await open(t, track());
      await t.pumpWidget(const MaterialApp(home: SizedBox()));
      expect(fake.calls.last, 'release');
    });
  });
}
