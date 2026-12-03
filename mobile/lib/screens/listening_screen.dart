import 'dart:async';

import 'package:flutter/material.dart';

import '../models/listening_track.dart';
import '../services/api_service.dart';
import '../services/lecture_audio.dart';
import '../services/speech_service.dart';
import '../theme/app_theme.dart';
import '../widgets/level_selector.dart';
import '../theme/cam.dart';

class ListeningScreen extends StatefulWidget {
  final String currentLevel;
  const ListeningScreen({super.key, this.currentLevel = 'B2'});

  @override
  State<ListeningScreen> createState() => _ListeningScreenState();
}

class _ListeningScreenState extends State<ListeningScreen> {
  List<ListeningTrack> _tracks = [];
  bool _isLoading = true;
  late String _selectedLevel;

  @override
  void initState() {
    super.initState();
    _selectedLevel = widget.currentLevel;
    _loadTracks();
  }

  Future<void> _loadTracks({String? level}) async {
    setState(() => _isLoading = true);
    final targetLvl = level ?? _selectedLevel;
    final tracks = await ApiService().getListeningTracks(level: targetLvl);
    if (mounted) {
      setState(() {
        _tracks = tracks;
        _isLoading = false;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      // Zemini CamZemin boyuyor; sayfa onun üstünde saydam durur.
      backgroundColor: Colors.transparent,
      appBar: AppBar(title: const Text('Dinleme (Listening) & Not Alma')),
      body: _isLoading
          ? const Center(child: CircularProgressIndicator())
          : RefreshIndicator(
              onRefresh: () => _loadTracks(),
              child: ListView(
                padding: const EdgeInsets.all(16),
                children: [
                  // Hero Header
                  Container(
                    padding: const EdgeInsets.all(22),
                    decoration: BoxDecoration(
                      gradient: const LinearGradient(
                        colors: [Color(0xFF064E3B), Color(0xFF0F172A)],
                        begin: Alignment.topLeft,
                        end: Alignment.bottomRight,
                      ),
                      borderRadius: BorderRadius.circular(24),
                      boxShadow: [
                        BoxShadow(
                          color: AppTheme.brandNavy.withValues(alpha: 0.3),
                          blurRadius: 16,
                          offset: const Offset(0, 8),
                        ),
                      ],
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          children: [
                            Container(
                              padding: const EdgeInsets.symmetric(
                                horizontal: 10,
                                vertical: 4,
                              ),
                              decoration: BoxDecoration(
                                color: AppTheme.brandSwatch.withValues(alpha: 0.3),
                                borderRadius: BorderRadius.circular(8),
                                border: Border.all(
                                  color: AppTheme.brandSwatch.withValues(
                                    alpha: 0.4,
                                  ),
                                ),
                              ),
                              child: const Row(
                                children: [
                                  Icon(
                                    Icons.headphones,
                                    size: 14,
                                    color: Colors.white,
                                  ),
                                  SizedBox(width: 4),
                                  Text(
                                    'Sesli Akademik Simülasyon',
                                    style: TextStyle(
                                      fontSize: 11,
                                      fontWeight: FontWeight.w800,
                                      color: Colors.white,
                                    ),
                                  ),
                                ],
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 12),
                        const Text(
                          'Listening & Note-Taking Sınavları',
                          style: TextStyle(
                            fontSize: 20,
                            fontWeight: FontWeight.w900,
                            color: Colors.white,
                          ),
                        ),
                        const SizedBox(height: 6),
                        const Text(
                          'Boğaziçi BUEPT, İTÜ ve ODTÜ EPE sınav formatlarına uygun sesli dersleri dinleyin; notlarınızı alarak soruları yanıtlayın.',
                          style: TextStyle(
                            fontSize: 12,
                            color: Colors.white70,
                            height: 1.4,
                          ),
                        ),
                      ],
                    ),
                  ),

                  const SizedBox(height: 16),

                  // CEFR Level Filter Chips
                  LevelSelector(
                    selected: _selectedLevel,
                    highlight: widget.currentLevel,
                    padding: EdgeInsets.zero,
                    onSelected: (lvl) {
                      setState(() => _selectedLevel = lvl);
                      _loadTracks(level: lvl);
                    },
                  ),

                  const SizedBox(height: 16),
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      const Text(
                        'Mevcut Dinleme Sınavları',
                        style: TextStyle(
                          fontSize: 14,
                          fontWeight: FontWeight.w800,
                          color: AppTheme.brandNavy,
                        ),
                      ),
                      Container(
                        padding: const EdgeInsets.symmetric(
                          horizontal: 8,
                          vertical: 2,
                        ),
                        decoration: BoxDecoration(
                          color: AppTheme.brandLightBlue,
                          borderRadius: BorderRadius.circular(8),
                        ),
                        child: Text(
                          '${_tracks.length} Parça',
                          style: const TextStyle(
                            fontSize: 11,
                            fontWeight: FontWeight.bold,
                            color: AppTheme.brandBlue,
                          ),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 12),

                  if (_tracks.isEmpty)
                    Container(
                      padding: const EdgeInsets.all(24),
                      decoration: BoxDecoration(
                        color: Cam.icerik,
                        borderRadius: BorderRadius.circular(20),
                        border: Border.all(color: AppTheme.borderSubtle),
                      ),
                      child: Center(
                        child: Column(
                          children: [
                            const Text(
                              'Bu seviyede dinleme parçası bulunamadı.',
                              style: TextStyle(
                                fontSize: 13,
                                fontWeight: FontWeight.w600,
                                color: AppTheme.textMuted,
                              ),
                            ),
                            const SizedBox(height: 8),
                            TextButton(
                              onPressed: () {
                                setState(() => _selectedLevel = 'all');
                                _loadTracks(level: 'all');
                              },
                              child: const Text(
                                'Tüm Dinleme Sınavlarını Göster',
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),

                  ..._tracks.map((track) {
                    final isNoteTaking = track.type == 'note_taking';
                    return Container(
                      margin: const EdgeInsets.only(bottom: 14),
                      padding: const EdgeInsets.all(18),
                      decoration: BoxDecoration(
                        color: Cam.icerik,
                        borderRadius: BorderRadius.circular(20),
                        border: Border.all(color: AppTheme.borderSubtle),
                        boxShadow: [
                          BoxShadow(
                            color: Colors.black.withValues(alpha: 0.03),
                            blurRadius: 10,
                            offset: const Offset(0, 4),
                          ),
                        ],
                      ),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Row(
                            mainAxisAlignment: MainAxisAlignment.spaceBetween,
                            children: [
                              Container(
                                padding: const EdgeInsets.symmetric(
                                  horizontal: 10,
                                  vertical: 4,
                                ),
                                decoration: BoxDecoration(
                                  color: isNoteTaking
                                      ? Colors.amber.shade50
                                      : AppTheme.brandSwatch.shade50,
                                  borderRadius: BorderRadius.circular(8),
                                  border: Border.all(
                                    color: isNoteTaking
                                        ? Colors.amber.shade300
                                        : AppTheme.brandSwatch.shade200,
                                  ),
                                ),
                                child: Text(
                                  isNoteTaking
                                      ? '📝 Note-Taking'
                                      : '🎧 While-Listening',
                                  style: TextStyle(
                                    fontSize: 11,
                                    fontWeight: FontWeight.w800,
                                    color: isNoteTaking
                                        ? Colors.amber.shade900
                                        : AppTheme.brandBlue,
                                  ),
                                ),
                              ),
                              Container(
                                padding: const EdgeInsets.symmetric(
                                  horizontal: 8,
                                  vertical: 2,
                                ),
                                decoration: BoxDecoration(
                                  color: Colors.grey.shade100,
                                  borderRadius: BorderRadius.circular(6),
                                ),
                                child: Text(
                                  track.level,
                                  style: const TextStyle(
                                    fontSize: 11,
                                    fontWeight: FontWeight.w800,
                                    color: AppTheme.textMuted,
                                  ),
                                ),
                              ),
                            ],
                          ),
                          const SizedBox(height: 10),
                          Text(
                            track.title,
                            style: const TextStyle(
                              fontSize: 15,
                              fontWeight: FontWeight.w800,
                              color: AppTheme.brandNavy,
                            ),
                          ),
                          const SizedBox(height: 2),
                          Text(
                            track.subtitle,
                            style: const TextStyle(
                              fontSize: 12,
                              fontWeight: FontWeight.w700,
                              color: AppTheme.brandBlue,
                            ),
                          ),
                          const SizedBox(height: 8),
                          Text(
                            track.instructionsTr,
                            style: const TextStyle(
                              fontSize: 12,
                              color: AppTheme.textMuted,
                              height: 1.3,
                            ),
                          ),
                          const SizedBox(height: 14),
                          Row(
                            mainAxisAlignment: MainAxisAlignment.spaceBetween,
                            children: [
                              Expanded(
                                child: Text(
                                  '${track.questions.length} Soru • ${track.targetUniversity}',
                                  style: const TextStyle(
                                    fontSize: 11,
                                    fontWeight: FontWeight.w600,
                                    color: AppTheme.textMuted,
                                  ),
                                ),
                              ),
                              const SizedBox(width: 8),
                              ElevatedButton.icon(
                                onPressed: () {
                                  Navigator.push(
                                    context,
                                    MaterialPageRoute(
                                      builder: (context) =>
                                          ListeningRunnerScreen(track: track),
                                    ),
                                  );
                                },
                                icon: const Icon(Icons.play_arrow, size: 16),
                                label: const Text('Başlat'),
                                style: ElevatedButton.styleFrom(
                                  padding: const EdgeInsets.symmetric(
                                    horizontal: 16,
                                    vertical: 8,
                                  ),
                                  textStyle: const TextStyle(
                                    fontSize: 12,
                                    fontWeight: FontWeight.w800,
                                  ),
                                ),
                              ),
                            ],
                          ),
                        ],
                      ),
                    );
                  }),
                ],
              ),
            ),
    );
  }
}

class ListeningRunnerScreen extends StatefulWidget {
  final ListeningTrack track;
  const ListeningRunnerScreen({super.key, required this.track});

  @override
  State<ListeningRunnerScreen> createState() => _ListeningRunnerScreenState();
}

class _ListeningRunnerScreenState extends State<ListeningRunnerScreen> {
  final TextEditingController _notesController = TextEditingController();
  final Map<String, String> _answers = {};
  bool _questionsRevealed = false;
  bool _isPlaying = false;
  double _playbackProgress = 0.0;
  double _playbackRate = 1.0;
  Timer? _audioTimer;
  bool _isSubmitted = false;
  int _score = 0;

  // Gerçek MP3 oynatıcı (yoksa ya da yüklenemezse metin telefonun sesiyle okunur).
  LectureAudioBackend? _audio;
  bool _audioReady = false;
  bool _audioLoading = false;
  String? _audioError;
  int _durationMs = 0;
  int _positionMs = 0;
  bool _seeking = false;

  bool get _realAudio => _audio != null && _audioError == null;

  @override
  void initState() {
    super.initState();
    _questionsRevealed = widget.track.type != 'note_taking';
    final url = allowedAudioUrl(widget.track.audioUrl);
    if (url != null) {
      final audio = createLectureAudioBackend();
      _audio = audio;
      _audioLoading = true;
      audio.setListeners(
        onPrepared: (durationMs) {
          if (!mounted) return;
          setState(() {
            _audioReady = true;
            _audioLoading = false;
            _durationMs = durationMs;
          });
        },
        onCompleted: _onAudioCompleted,
        onError: (_) => _onAudioFailed(),
      );
      audio.load(url).catchError((Object _) => _onAudioFailed());
    }
  }

  @override
  void dispose() {
    _audioTimer?.cancel();
    _audio?.release();
    if (!_realAudio) SpeechService.instance.stop();
    _notesController.dispose();
    super.dispose();
  }

  void _onAudioFailed() {
    if (!mounted) return;
    _audioTimer?.cancel();
    setState(() {
      _audioError = 'Ses kaydı yüklenemedi (internet bağlantını kontrol et). Metin şimdilik telefonun sesiyle okunacak.';
      _audioLoading = false;
      _isPlaying = false;
    });
  }

  void _onAudioCompleted() {
    if (!mounted) return;
    _audioTimer?.cancel();
    setState(() {
      _isPlaying = false;
      _playbackProgress = 1.0;
      _positionMs = _durationMs;
    });
  }

  Future<void> _pollAudio() async {
    final audio = _audio;
    if (audio == null) return;
    try {
      final st = await audio.state();
      if (!mounted || _seeking) return;
      setState(() {
        _positionMs = st.positionMs;
        if (st.durationMs > 0) _durationMs = st.durationMs;
        if (_durationMs > 0) _playbackProgress = (_positionMs / _durationMs).clamp(0.0, 1.0);
      });
    } catch (_) {}
  }

  void _toggleAudio() {
    if (_isPlaying) {
      _pauseAudio();
    } else {
      _startAudio();
    }
  }

  Future<void> _startAudio() async {
    final audio = _audio;
    if (_realAudio && audio != null) {
      if (!_audioReady) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Ses kaydı yükleniyor, birkaç saniye sonra tekrar dokunun.')),
        );
        return;
      }
      if (_playbackProgress >= 1.0) await audio.seek(0);
      await audio.setSpeed(_playbackRate);
      final started = await audio.play();
      if (!started || !mounted) return;
      setState(() => _isPlaying = true);
      _audioTimer?.cancel();
      _audioTimer = Timer.periodic(const Duration(milliseconds: 300), (_) => _pollAudio());
      return;
    }

    // Yedek: kayıt yok ya da yüklenemedi; metin telefonun konuşma motoruyla okunur.
    if (_playbackProgress >= 1.0) _playbackProgress = 0.0;
    SpeechService.instance.speak(widget.track.audioScript, slow: _playbackRate < 1.0);
    setState(() => _isPlaying = true);
    _audioTimer?.cancel();
    _audioTimer = Timer.periodic(const Duration(milliseconds: 500), (timer) {
      if (!mounted) return;
      setState(() {
        final step = 0.5 * _playbackRate / widget.track.lectureDurationSeconds;
        _playbackProgress += step;
        if (_playbackProgress >= 1.0) {
          _playbackProgress = 1.0;
          _isPlaying = false;
          _audioTimer?.cancel();
        }
      });
    });
  }

  void _pauseAudio() {
    _audioTimer?.cancel();
    if (_realAudio) {
      _audio?.pause();
    } else if (_isPlaying) {
      SpeechService.instance.stop();
    }
    setState(() => _isPlaying = false);
  }

  void _revealQuestions() {
    _pauseAudio();
    setState(() {
      _questionsRevealed = true;
    });
  }

  /// Soru kimliği -> doğru cevap. Puanlama ve sonrasındaki "doğru cevap" gösterimi
  /// BURADAN okunur, `q.correctAnswer`'dan değil: sunucu sürüm kapısında (2.4.0) o
  /// alanı yanıttan düşürüyor ve parça API'den geldiyse boş kalıyor.
  final Map<String, String> _cevapAnahtari = {};

  /// Çevrimdışıydı ve en az bir sorunun anahtarı telefonda yoktu: puan ÜRETİLMEDİ,
  /// deneme giden kutusunda; bağlantı gelince sunucu puanlar.
  bool _sonucBekliyor = false;

  Future<void> _submitExam() async {
    final cevaplar = <String, String>{
      for (final q in widget.track.questions)
        if (_answers[q.id] != null) q.id: _answers[q.id]!,
    };

    // Önce SUNUCU puanlasın: sonucu kaydeder, yanlışları Hata Kasası'na yazar ve
    // doğru cevapları geri verir. Telefonun ayrıca hesap yapmasına gerek kalmaz.
    final sunucu = await ApiService().submitListening(
      trackId: widget.track.id,
      answers: cevaplar,
    );

    int correctCount;
    if (sunucu != null) {
      _cevapAnahtari.clear();
      for (final r in (sunucu['per_question'] as List<dynamic>? ?? const [])) {
        final id = r['question_id']?.toString();
        final d = r['correct_answer']?.toString();
        if (id != null && d != null) _cevapAnahtari[id] = d;
      }
      correctCount = (sunucu['correct_count'] as num?)?.toInt() ??
          widget.track.questions.where((q) => _answers[q.id] == _cevapAnahtari[q.id]).length;
    } else {
      // Çevrimdışı: anahtar PAKETTEKİ dosyadan gelir, API yanıtından değil.
      // Pakette YALNIZCA genel içerik var (656 parçanın 32'si); ücretli üniversite
      // parçasının anahtarı burada bulunmaz. O zaman puan uydurulmaz, deneme
      // kuyruğa alınır ve öğrenciye sonucun bağlantı gelince hesaplanacağı söylenir.
      final anahtar = await ApiService().cevrimdisiDinlemeAnahtari(
        trackId: widget.track.id,
        sorular: widget.track.questions,
        answers: cevaplar,
        paket: await ApiService().dinlemeCevapAnahtari(),
      );
      if (anahtar == null) {
        if (!mounted) return;
        setState(() {
          _isSubmitted = true;
          _sonucBekliyor = true;
        });
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text('Cevapların kaydedildi. Sonucun bağlantı gelince hesaplanacak.'),
          ),
        );
        return;
      }
      _cevapAnahtari
        ..clear()
        ..addAll(anahtar);
      correctCount = 0;
      for (final q in widget.track.questions) {
        final dogru = anahtar[q.id]!;
        final chosen = _answers[q.id];
        if (chosen != null && chosen == dogru) {
          correctCount++;
        } else if (chosen != null) {
          ApiService().recordMistake(
            questionId: q.id,
            universityId: widget.track.universityId,
            level: widget.track.level,
            category: 'Listening',
            wrongAnswer: chosen,
          );
        }
      }
    }

    if (!mounted) return;
    final payda = widget.track.questions.length.clamp(1, 1 << 30);
    setState(() {
      _isSubmitted = true;
      _score = ((correctCount / payda) * 100).round();
    });

    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(
          'Dinleme Sınavı Tamamlandı! Skor: $_score% ($correctCount / ${widget.track.questions.length})',
        ),
        backgroundColor: _score >= 65
            ? AppTheme.accentEmerald
            : AppTheme.accentRose,
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final t = widget.track;
    final isNoteTaking = t.type == 'note_taking';

    return Scaffold(
      // Zemini CamZemin boyuyor; sayfa onun üstünde saydam durur.
      backgroundColor: Colors.transparent,
      appBar: AppBar(title: Text(t.title)),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          // Audio Player Card
          Container(
            padding: const EdgeInsets.all(18),
            decoration: BoxDecoration(
              gradient: const LinearGradient(
                colors: [Color(0xFF0F172A), Color(0xFF022C22)],
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
              ),
              borderRadius: BorderRadius.circular(22),
              boxShadow: [
                BoxShadow(
                  color: Colors.black.withValues(alpha: 0.2),
                  blurRadius: 12,
                  offset: const Offset(0, 6),
                ),
              ],
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    InkWell(
                      onTap: _toggleAudio,
                      borderRadius: BorderRadius.circular(16),
                      child: Container(
                        width: 52,
                        height: 52,
                        decoration: BoxDecoration(
                          color: _isPlaying
                              ? AppTheme.accentAmber
                              : AppTheme.brandBlue,
                          borderRadius: BorderRadius.circular(16),
                        ),
                        child: Icon(
                          _isPlaying ? Icons.pause : Icons.play_arrow,
                          color: Colors.white,
                          size: 28,
                        ),
                      ),
                    ),
                    const SizedBox(width: 14),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Text(
                            'Akademik Dinleme Kaydı',
                            style: TextStyle(
                              fontSize: 10,
                              fontWeight: FontWeight.w800,
                              color: AppTheme.brandSwatch,
                            ),
                          ),
                          const SizedBox(height: 2),
                          Text(
                            t.subtitle,
                            style: const TextStyle(
                              fontSize: 13,
                              fontWeight: FontWeight.w800,
                              color: Colors.white,
                            ),
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                          ),
                          const SizedBox(height: 2),
                          Text(
                            _isPlaying
                                ? '▶ Dinleniyor... Notlarınızı alın'
                                : (_playbackProgress >= 1.0
                                      ? '✓ Dinleme Bitti'
                                      : (_audioLoading
                                            ? 'Ses kaydı yükleniyor...'
                                            : 'Oynatmak için dokunun')),
                            style: TextStyle(
                              fontSize: 11,
                              color: _isPlaying
                                  ? Colors.amberAccent
                                  : Colors.white60,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 14),

                // Progress Seek Bar Slider
                SliderTheme(
                  data: SliderTheme.of(context).copyWith(
                    thumbShape: const RoundSliderThumbShape(
                      enabledThumbRadius: 6,
                    ),
                    trackHeight: 4,
                    activeTrackColor: _isPlaying
                        ? AppTheme.accentAmber
                        : AppTheme.brandBlue,
                    inactiveTrackColor: Colors.white12,
                    thumbColor: Colors.white,
                  ),
                  child: Slider(
                    value: _playbackProgress.clamp(0.0, 1.0),
                    onChanged: (val) {
                      setState(() {
                        _seeking = true;
                        _playbackProgress = val;
                        if (_realAudio) _positionMs = (val * _durationMs).round();
                      });
                    },
                    onChangeEnd: (val) {
                      _seeking = false;
                      if (_realAudio && _audioReady) _audio?.seek((val * _durationMs).round());
                    },
                  ),
                ),

                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    Text(
                      _realAudio && _durationMs > 0
                          ? '${formatAudioTime(_positionMs)} / ${formatAudioTime(_durationMs)}'
                          : '${(t.lectureDurationSeconds * _playbackProgress).round()}s / ${t.lectureDurationSeconds}s',
                      style: const TextStyle(
                        fontSize: 11,
                        color: Colors.white60,
                      ),
                    ),
                    Row(
                      children: [
                        const Text(
                          'Hız: ',
                          style: TextStyle(fontSize: 11, color: Colors.white60),
                        ),
                        _speedChip(0.75),
                        const SizedBox(width: 4),
                        _speedChip(1.0),
                        const SizedBox(width: 4),
                        _speedChip(1.25),
                      ],
                    ),
                  ],
                ),
                if (_audioError != null) ...[
                  const SizedBox(height: 8),
                  Text(
                    _audioError!,
                    key: const Key('listening-audio-error'),
                    style: const TextStyle(fontSize: 11, color: Colors.amberAccent),
                  ),
                ] else if (_audio == null) ...[
                  const SizedBox(height: 8),
                  const Text(
                    'Bu parçanın ses kaydı yok; metin telefonun sesiyle okunur.',
                    style: TextStyle(fontSize: 11, color: Colors.white60),
                  ),
                ],
              ],
            ),
          ),

          const SizedBox(height: 16),

          // Note Taking Sheet
          if (isNoteTaking) ...[
            Container(
              padding: const EdgeInsets.all(16),
              decoration: BoxDecoration(
                color: Colors.amber.shade50.withValues(alpha: 0.5),
                borderRadius: BorderRadius.circular(20),
                border: Border.all(color: Colors.amber.shade200),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Wrap(
                    alignment: WrapAlignment.spaceBetween,
                    crossAxisAlignment: WrapCrossAlignment.center,
                    spacing: 8,
                    runSpacing: 4,
                    children: [
                      Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Icon(
                            Icons.edit_note,
                            size: 18,
                            color: Colors.amber.shade900,
                          ),
                          const SizedBox(width: 6),
                          Text(
                            'Dijital Not Defteriniz',
                            style: TextStyle(
                              fontSize: 13,
                              fontWeight: FontWeight.w800,
                              color: Colors.amber.shade900,
                            ),
                          ),
                        ],
                      ),
                      const Text(
                        '💡 Kısaltmalar kullanın',
                        style: TextStyle(
                          fontSize: 10,
                          fontWeight: FontWeight.w700,
                          color: AppTheme.textMuted,
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 8),
                  TextField(
                    controller: _notesController,
                    maxLines: 5,
                    style: const TextStyle(fontSize: 12, height: 1.4),
                    decoration: InputDecoration(
                      hintText: 'Örn:\n- Confirmation bias: Peter Wason 1960\n- Framing effect: Kahneman & Tversky (%90 survival vs %10 mortality)...',
                      hintStyle: TextStyle(
                        fontSize: 11,
                        color: Colors.grey.shade400,
                      ),
                      filled: true,
                      fillColor: Colors.white,
                      border: OutlineInputBorder(
                        borderRadius: BorderRadius.circular(12),
                        borderSide: BorderSide(color: Colors.amber.shade200),
                      ),
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 14),

            if (!_questionsRevealed)
              Container(
                padding: const EdgeInsets.all(18),
                decoration: BoxDecoration(
                  color: Cam.icerik,
                  borderRadius: BorderRadius.circular(20),
                  border: Border.all(color: Colors.amber.shade300, width: 1.5),
                ),
                child: Column(
                  children: [
                    const Icon(Icons.lock, size: 32, color: Colors.amber),
                    const SizedBox(height: 8),
                    const Text(
                      'Sorular Şu Anda Gizli',
                      style: TextStyle(
                        fontSize: 14,
                        fontWeight: FontWeight.w800,
                        color: AppTheme.brandNavy,
                      ),
                    ),
                    const SizedBox(height: 4),
                    const Text(
                      'Boğaziçi ve ODTÜ sınavlarında dinleme bitene kadar sorular verilmez. Notlarınızı aldıktan sonra soruları açın.',
                      textAlign: TextAlign.center,
                      style: TextStyle(fontSize: 11, color: AppTheme.textMuted),
                    ),
                    const SizedBox(height: 14),
                    ElevatedButton.icon(
                      onPressed: _revealQuestions,
                      icon: const Icon(Icons.lock_open, size: 16),
                      label: const Text('Dinlemeyi Bitir ve Soruları Aç'),
                      style: ElevatedButton.styleFrom(
                        backgroundColor: Colors.amber.shade800,
                        foregroundColor: Colors.white,
                        padding: const EdgeInsets.symmetric(
                          horizontal: 20,
                          vertical: 10,
                        ),
                      ),
                    ),
                  ],
                ),
              ),
          ],

          // Questions List
          if (_questionsRevealed) ...[
            const SizedBox(height: 10),
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Text(
                  'Sorular (${t.questions.length})',
                  style: const TextStyle(
                    fontSize: 14,
                    fontWeight: FontWeight.w800,
                    color: AppTheme.brandNavy,
                  ),
                ),
                if (_isSubmitted && _sonucBekliyor)
                  const Text(
                    'Sonuç bekliyor',
                    key: ValueKey('dinleme_sonuc_bekliyor'),
                    style: TextStyle(
                      fontSize: 13,
                      fontWeight: FontWeight.w900,
                      color: AppTheme.brandBlue,
                    ),
                  )
                else if (_isSubmitted)
                  Text(
                    'Skor: $_score%',
                    style: TextStyle(
                      fontSize: 13,
                      fontWeight: FontWeight.w900,
                      color: _score >= 65
                          ? AppTheme.accentEmerald
                          : AppTheme.accentRose,
                    ),
                  ),
              ],
            ),
            const SizedBox(height: 10),

            if (_isSubmitted && _sonucBekliyor)
              Container(
                margin: const EdgeInsets.only(bottom: 14),
                padding: const EdgeInsets.all(14),
                decoration: BoxDecoration(
                  color: AppTheme.brandLightBlue,
                  borderRadius: BorderRadius.circular(14),
                ),
                child: const Text(
                  'Sonucun bağlantı gelince hesaplanacak. Bu parçanın cevap anahtarı telefonda '
                  'bulunmuyor; cevapların kaydedildi ve internete bağlandığında sunucu puanlayacak.',
                  style: TextStyle(fontSize: 12, height: 1.4, color: AppTheme.brandNavy),
                ),
              ),

            ...t.questions.asMap().entries.map((entry) {
              final idx = entry.key;
              final q = entry.value;
              final chosen = _answers[q.id];

              return Container(
                margin: const EdgeInsets.only(bottom: 14),
                padding: const EdgeInsets.all(16),
                decoration: BoxDecoration(
                  color: Cam.icerik,
                  borderRadius: BorderRadius.circular(18),
                  border: Border.all(color: AppTheme.borderSubtle),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Container(
                          width: 22,
                          height: 22,
                          decoration: BoxDecoration(
                            color: AppTheme.brandBlue,
                            borderRadius: BorderRadius.circular(6),
                          ),
                          child: Center(
                            child: Text(
                              '${idx + 1}',
                              style: const TextStyle(
                                color: Colors.white,
                                fontSize: 11,
                                fontWeight: FontWeight.w800,
                              ),
                            ),
                          ),
                        ),
                        const SizedBox(width: 8),
                        Expanded(
                          child: Text(
                            q.question,
                            style: const TextStyle(
                              fontSize: 13,
                              fontWeight: FontWeight.w700,
                              color: AppTheme.brandNavy,
                            ),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 10),

                    ...q.options.map((opt) {
                      final isSelected = chosen == opt.key;
                      Color bg = Colors.grey.shade50;
                      Color border = AppTheme.borderSubtle;
                      Color textCol = AppTheme.brandNavy;

                      // Doğru cevap _cevapAnahtari'ndan: 2.4.0'da API `correct_answer`
                      // göndermiyor, bu harita sunucu yanıtından ya da paketten doluyor.
                      final dogruCevap = _cevapAnahtari[q.id] ?? q.correctAnswer;
                      if (_isSubmitted && !_sonucBekliyor) {
                        if (opt.key == dogruCevap) {
                          bg = Colors.green.shade50;
                          border = AppTheme.accentEmerald;
                          textCol = Colors.green.shade900;
                        } else if (isSelected && opt.key != dogruCevap) {
                          bg = Colors.red.shade50;
                          border = AppTheme.accentRose;
                          textCol = Colors.red.shade900;
                        }
                      } else if (isSelected) {
                        bg = AppTheme.brandLightBlue;
                        border = AppTheme.brandBlue;
                        textCol = AppTheme.brandBlue;
                      }

                      return Padding(
                        padding: const EdgeInsets.only(bottom: 6),
                        child: InkWell(
                          onTap: _isSubmitted
                              ? null
                              : () {
                                  setState(() {
                                    _answers[q.id] = opt.key;
                                  });
                                },
                          borderRadius: BorderRadius.circular(10),
                          child: Container(
                            padding: const EdgeInsets.symmetric(
                              horizontal: 12,
                              vertical: 8,
                            ),
                            decoration: BoxDecoration(
                              color: bg,
                              borderRadius: BorderRadius.circular(10),
                              border: Border.all(
                                color: border,
                                width: isSelected ? 1.5 : 1,
                              ),
                            ),
                            child: Row(
                              children: [
                                Text(
                                  '${opt.key}) ',
                                  style: const TextStyle(
                                    fontWeight: FontWeight.w800,
                                    fontSize: 12,
                                  ),
                                ),
                                Expanded(
                                  child: Text(
                                    opt.text,
                                    style: TextStyle(
                                      fontSize: 12,
                                      color: textCol,
                                    ),
                                  ),
                                ),
                              ],
                            ),
                          ),
                        ),
                      );
                    }),

                    if (_isSubmitted && !_sonucBekliyor) ...[
                      const SizedBox(height: 8),
                      Container(
                        padding: const EdgeInsets.all(10),
                        decoration: BoxDecoration(
                          color: AppTheme.brandLightBlue,
                          borderRadius: BorderRadius.circular(10),
                        ),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              '✓ Doğru Cevap: ${_cevapAnahtari[q.id] ?? q.correctAnswer}',
                              style: const TextStyle(
                                fontSize: 11,
                                fontWeight: FontWeight.w800,
                                color: AppTheme.accentEmerald,
                              ),
                            ),
                            const SizedBox(height: 2),
                            Text(
                              q.explanationTr,
                              style: const TextStyle(
                                fontSize: 11,
                                color: AppTheme.brandNavy,
                                height: 1.3,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ],
                ),
              );
            }),

            if (!_isSubmitted)
              Padding(
                padding: const EdgeInsets.symmetric(vertical: 8),
                child: ElevatedButton.icon(
                  onPressed: _submitExam,
                  icon: const Icon(Icons.check_circle, size: 18),
                  label: const Text('Cevapları Gönder & Puanla'),
                  style: ElevatedButton.styleFrom(
                    backgroundColor: AppTheme.accentEmerald,
                    padding: const EdgeInsets.symmetric(vertical: 14),
                  ),
                ),
              ),
          ],
        ],
      ),
    );
  }

  Widget _speedChip(double rate) {
    final isSel = _playbackRate == rate;
    return InkWell(
      onTap: () {
        setState(() => _playbackRate = rate);
        if (_realAudio) _audio?.setSpeed(rate);
      },
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
        decoration: BoxDecoration(
          color: isSel ? AppTheme.brandBlue : Colors.white12,
          borderRadius: BorderRadius.circular(6),
        ),
        child: Text(
          '${rate}x',
          style: TextStyle(
            fontSize: 10,
            fontWeight: FontWeight.w800,
            color: isSel ? Colors.white : Colors.white70,
          ),
        ),
      ),
    );
  }
}
