import 'package:flutter/foundation.dart' show visibleForTesting;
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';

import '../app_version.dart';

/// Sunucu, kullanıcı kimliğini YALNIZCA `Authorization: Bearer <token>` başlığından alır;
/// istek gövdesindeki/sorgudaki `user_id` yok sayılır. Bu istemci, giriş sırasında
/// kaydedilen oturum token'ını her isteğe ekler.
class AuthHttp extends http.BaseClient {
  AuthHttp._([http.Client? inner]) : _inner = inner ?? http.Client();
  static final AuthHttp instance = AuthHttp._();

  /// Yalnizca testler icin: ic istemciyi degistirip eklenen basliklari olcmeye yarar.
  /// Uretim kodu her zaman `AuthHttp.instance` kullanir.
  @visibleForTesting
  factory AuthHttp.testIcin(http.Client inner) => AuthHttp._(inner);

  static const String tokenKey = 'auth_token';
  final http.Client _inner;

  static Future<void> saveToken(String? token) async {
    final prefs = await SharedPreferences.getInstance();
    if (token == null || token.isEmpty) {
      await prefs.remove(tokenKey);
    } else {
      await prefs.setString(tokenKey, token);
    }
  }

  static Future<String?> readToken() async {
    final prefs = await SharedPreferences.getInstance();
    return prefs.getString(tokenKey);
  }

  @override
  Future<http.StreamedResponse> send(http.BaseRequest request) async {
    try {
      final token = await readToken();
      if (token != null && token.isNotEmpty && !request.headers.containsKey('Authorization')) {
        request.headers['Authorization'] = 'Bearer $token';
      }
    } catch (_) {}
    // Sürüm kapısı: sunucu (backend/app.py `_anahtar_ayiklanmali`) bu başlığa bakarak
    // cevap anahtarını yanıttan düşürüp düşürmeyeceğine karar veriyor. Başlık GİTMEZSE
    // sunucu "eski mobil olabilir" deyip anahtarlı yanıt veriyor; yani başlığı eklemek
    // sunucunun sürümleri ayırt edebilmesinin TEK yolu.
    // Oturum olsun olmasın, her istekte gider (web'deki auth_fetch.js ile aynı kural).
    request.headers.putIfAbsent('X-Client', () => 'mobile');
    request.headers.putIfAbsent('X-Client-Version', () => kAppVersion);
    // Yetenek bildirimi: sunucu (backend/app.py `_istemci_sorgulayabilir`) arka plan yazma
    // degerlendirmesini YALNIZCA sonucu soracak istemciler icin baslatiyor. Yayindaki 2.3
    // surumu sormuyor; onun icin is baslatmak ucretli bir cagriyi cope atmak olurdu.
    // Bu baslik ancak api_service.dart gercekten durum sorgusu yaptigi surece dogru;
    // sorgulama kaldirilirsa bu satir da kaldirilmali.
    request.headers.putIfAbsent('X-Client-Features', () => 'writing-poll');
    return _inner.send(request);
  }
}
