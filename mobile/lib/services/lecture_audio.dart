import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';

/// Dinleme parçasının gerçek MP3'ü (Cloudflare R2: ses.prepkampus.com).
/// Web'deki static/js/listening.js içindeki AUDIO_IZINLI_URL ile AYNI kalıp: yalnızca bu
/// adresten ses çalınır, veriye başka bir adres karışsa bile çalınmaz.
final RegExp kAllowedAudioUrl = RegExp(r'^https://ses\.prepkampus\.com/listening/[A-Za-z0-9._-]+\.mp3$');

String? allowedAudioUrl(String? url) {
  final u = (url ?? '').trim();
  return kAllowedAudioUrl.hasMatch(u) ? u : null;
}

/// Oynatıcının anlık durumu.
class LectureAudioState {
  final bool prepared;
  final bool playing;
  final int positionMs;
  final int durationMs;

  const LectureAudioState({
    this.prepared = false,
    this.playing = false,
    this.positionMs = 0,
    this.durationMs = 0,
  });
}

/// Ses çalan katman. Uygulamada Android MediaPlayer (MainActivity.kt), testlerde sahtesi kullanılır.
abstract class LectureAudioBackend {
  /// Olaylar: hazır (süre ms), bitti, hata (açıklama).
  void setListeners({
    required void Function(int durationMs) onPrepared,
    required void Function() onCompleted,
    required void Function(String error) onError,
  });
  Future<void> load(String url);
  Future<bool> play();
  Future<void> pause();
  Future<void> seek(int ms);
  Future<void> setSpeed(double speed);
  Future<LectureAudioState> state();
  Future<void> release();
}

class ChannelLectureAudioBackend implements LectureAudioBackend {
  static const MethodChannel _channel = MethodChannel('prepkampus/audio');

  @override
  void setListeners({
    required void Function(int durationMs) onPrepared,
    required void Function() onCompleted,
    required void Function(String error) onError,
  }) {
    _channel.setMethodCallHandler((call) async {
      switch (call.method) {
        case 'prepared':
          final args = (call.arguments as Map?) ?? const {};
          onPrepared((args['duration'] as num?)?.toInt() ?? 0);
          break;
        case 'completed':
          onCompleted();
          break;
        case 'error':
          onError('${call.arguments}');
          break;
      }
    });
  }

  /// Yükleme hatası çağırana iletilir (ekran yedek okumaya geçer). Diğer çağrılardaki
  /// hatalar yutulur: oynatıcı yoksa ya da kapanmışsa uygulama çökmemeli.
  @override
  Future<void> load(String url) => _channel.invokeMethod('load', {'url': url});

  Future<T?> _safe<T>(String method, [Object? args]) async {
    try {
      return await _channel.invokeMethod<T>(method, args);
    } catch (_) {
      return null;
    }
  }

  @override
  Future<bool> play() async => (await _safe<bool>('play')) ?? false;

  @override
  Future<void> pause() => _safe('pause');

  @override
  Future<void> seek(int ms) => _safe('seek', {'ms': ms});

  @override
  Future<void> setSpeed(double speed) => _safe('speed', {'speed': speed});

  @override
  Future<LectureAudioState> state() async {
    final m = (await _safe<Map>('state')) ?? const {};
    return LectureAudioState(
      prepared: m['prepared'] == true,
      playing: m['playing'] == true,
      positionMs: (m['position'] as num?)?.toInt() ?? 0,
      durationMs: (m['duration'] as num?)?.toInt() ?? 0,
    );
  }

  @override
  Future<void> release() async {
    _channel.setMethodCallHandler(null);
    await _safe('release');
  }
}

/// Testler gerçek oynatıcı yerine bunu verir.
@visibleForTesting
LectureAudioBackend Function()? debugLectureAudioBackendFactory;

LectureAudioBackend createLectureAudioBackend() =>
    debugLectureAudioBackendFactory?.call() ?? ChannelLectureAudioBackend();

/// "1:05" biçiminde süre.
String formatAudioTime(int ms) {
  final total = (ms / 1000).round();
  final m = total ~/ 60;
  final s = total % 60;
  return '$m:${s.toString().padLeft(2, '0')}';
}
