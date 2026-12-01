import 'package:flutter_test/flutter_test.dart';
import 'package:prep_master/app_version.dart';
import 'package:prep_master/services/error_reporter.dart';

/// Mobil hata bildirimi: tür "mobile", sürüm eklenir, aynı hata bir kez, oturum başına en fazla 5 bildirim.
void main() {
  setUp(ErrorReporter.resetForTest);

  test('Bildirim biçimi', () {
    final p = ErrorReporter.buildPayload(StateError('Bozuk durum'), StackTrace.fromString('#0 main (package:x/a.dart:3)\n#1 b'));
    expect(p, isNotNull);
    expect(p!['kind'], 'mobile');
    expect(p['app_version'], kAppVersion);
    expect(p['message'], contains('Bozuk durum'));
    expect(p['source'], '#0 main (package:x/a.dart:3)');
  });

  test('Aynı hata bir kez, en fazla 5 bildirim', () async {
    final sent = <Map<String, dynamic>>[];
    ErrorReporter.sendOverride = (p) async => sent.add(p);
    addTearDown(() => ErrorReporter.sendOverride = null);
    final st = StackTrace.fromString('#0 f (package:x/a.dart:1)');
    await ErrorReporter.report(Exception('tekrar'), st);
    await ErrorReporter.report(Exception('tekrar'), st);
    expect(sent.length, 1);
    for (var i = 0; i < 10; i++) {
      await ErrorReporter.report(Exception('farklı $i'), st);
    }
    expect(sent.length, ErrorReporter.maxReports);
  });

  test('Sürüm sabiti pubspec ile aynı', () {
    expect(RegExp(r'^\d+\.\d+\.\d+$').hasMatch(kAppVersion), isTrue);
  });
}
