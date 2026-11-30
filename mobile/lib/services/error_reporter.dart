import 'dart:convert';

import 'package:flutter/foundation.dart';

import 'api_service.dart';
import 'auth_http.dart';

/// Uygulama sürümü: pubspec.yaml'daki `version` ile aynı tutulmalı (hata kayıtlarında görünür).
const String kAppVersion = '2.3.3';

/// Mobil uygulamada yakalanmayan hataları sunucuya bildirir (/api/client-errors, tür "mobile").
/// Oturum başına en fazla [maxReports] bildirim, aynı hata bir kez. Bildirim başarısız olursa sessizce geçer.
class ErrorReporter {
  ErrorReporter._();

  static const int maxReports = 5;
  static final Set<String> _seen = <String>{};
  static int _sent = 0;

  /// Testlerde gerçek ağ isteği yerine kullanılır.
  @visibleForTesting
  static Future<void> Function(Map<String, dynamic> payload)? sendOverride;

  @visibleForTesting
  static void resetForTest() {
    _seen.clear();
    _sent = 0;
  }

  static Map<String, dynamic>? buildPayload(Object error, StackTrace? stack) {
    final message = error.toString();
    final stackText = (stack ?? StackTrace.empty).toString();
    final firstFrame = stackText.split('\n').firstWhere((l) => l.trim().isNotEmpty, orElse: () => '');
    final key = '$message|$firstFrame';
    if (_sent >= maxReports || _seen.contains(key)) return null;
    _seen.add(key);
    _sent += 1;
    return {
      'kind': 'mobile',
      'message': message.length > 1000 ? message.substring(0, 1000) : message,
      'source': firstFrame.length > 500 ? firstFrame.substring(0, 500) : firstFrame,
      'stack': stackText.length > 8000 ? stackText.substring(0, 8000) : stackText,
      'app_version': kAppVersion,
    };
  }

  static Future<void> report(Object error, StackTrace? stack) async {
    final payload = buildPayload(error, stack);
    if (payload == null) return;
    try {
      if (sendOverride != null) {
        await sendOverride!(payload);
        return;
      }
      await AuthHttp.instance
          .post(
            Uri.parse('${ApiService().baseUrl}/api/client-errors'),
            headers: {'Content-Type': 'application/json'},
            body: json.encode(payload),
          )
          .timeout(const Duration(seconds: 6));
    } catch (_) {
      // Bildirim gönderilemezse uygulama etkilenmez.
    }
  }

  /// main() içinde runApp'ten önce çağrılır.
  static void install() {
    final previous = FlutterError.onError;
    FlutterError.onError = (FlutterErrorDetails details) {
      previous?.call(details);
      if (kReleaseMode) report(details.exception, details.stack);
    };
    PlatformDispatcher.instance.onError = (Object error, StackTrace stack) {
      if (kReleaseMode) report(error, stack);
      return false; // varsayılan işleyici de çalışsın (log)
    };
  }
}

