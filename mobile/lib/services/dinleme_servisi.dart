import 'package:flutter/foundation.dart';
import 'package:speech_to_text/speech_to_text.dart';

/// Ogrencinin konustugunu METNE cevirir (konusma alistirmasi icin).
///
/// SES KAYDI HICBIR YERE GONDERILMEZ ve saklanmaz: tanima telefonun kendi motorunda yapilir,
/// sunucuya yalnizca ortaya cikan METIN gider (web tarafinda da ayni kural).
///
/// Telefonda Ingilizce tanima motoru yoksa ya da mikrofon izni verilmezse [baslat] false doner;
/// ekran o zaman ogrenciye "soyledigini yaz" yolunu acar. Ozelligi tamamen kapatmak yerine bu
/// yol secildi, cunku konusma pratiginin asil degeri robotun soru sorup karsilik vermesi; sesi
/// metne cevirmek yalnizca kolaylik.
class DinlemeServisi {
  DinlemeServisi._();
  static final DinlemeServisi instance = DinlemeServisi._();

  /// Testler gercek motor yerine bunu kullanir. Mikrofon ve platform kanali olmadan
  /// ekranin butun akisi denenebilsin diye.
  @visibleForTesting
  static DinlemeSahtesi? debugSahte;

  final SpeechToText _motor = SpeechToText();
  bool _hazir = false;

  /// O anda dinliyor muyuz (dugmenin gorunumu buna bakiyor).
  final ValueNotifier<bool> dinliyor = ValueNotifier<bool>(false);

  /// Simdiye kadar taninan metin (kesin + gecici).
  final ValueNotifier<String> metin = ValueNotifier<String>('');

  /// Motor kullanilabilir mi. Izin istemek ICIN cagrilir, yani ilk cagri izin sorusunu acar.
  Future<bool> hazirla() async {
    final sahte = debugSahte;
    if (sahte != null) return sahte.hazirla();
    if (_hazir) return true;
    try {
      _hazir = await _motor.initialize(
        onError: (_) => dinliyor.value = false,
        onStatus: (durum) {
          // 'done' ve 'notListening': motor kendiliginden durdu. Ekranin dugmesi
          // "dinliyor" gorunumunde kalmasin.
          if (durum == 'done' || durum == 'notListening') dinliyor.value = false;
        },
      );
    } catch (_) {
      _hazir = false;
    }
    return _hazir;
  }

  /// Dinlemeye baslar. false donerse izin yok ya da motor bulunamadi.
  Future<bool> baslat() async {
    final sahte = debugSahte;
    if (sahte != null) {
      final ok = await sahte.baslat(metin, dinliyor);
      return ok;
    }
    if (!await hazirla()) return false;
    metin.value = '';
    try {
      await _motor.listen(
        onResult: (sonuc) => metin.value = sonuc.recognizedWords,
        // Butun ayarlar SpeechListenOptions icinde: ayni adli ust duzey parametreler
        // (localeId, listenFor, pauseFor) 7.x'te kullanimdan kalkti.
        listenOptions: SpeechListenOptions(
          localeId: 'en_US',
          partialResults: true,
          // Ogrenci sinav cevabi veriyor: cumle arasindaki sessizlikte kesilmemeli.
          cancelOnError: false,
          listenMode: ListenMode.dictation,
          // Bir turda en fazla iki dakika: gercek sinavda konusma suresi de bu civarda.
          listenFor: const Duration(minutes: 2),
          pauseFor: const Duration(seconds: 4),
        ),
      );
      dinliyor.value = true;
      return true;
    } catch (_) {
      dinliyor.value = false;
      return false;
    }
  }

  /// Dinlemeyi bitirir ve o turda taninan metni doner.
  Future<String> durdur() async {
    final sahte = debugSahte;
    if (sahte != null) {
      dinliyor.value = false;
      return sahte.durdur(metin);
    }
    try {
      await _motor.stop();
    } catch (_) {}
    dinliyor.value = false;
    return metin.value.trim();
  }

  Future<void> iptal() async {
    final sahte = debugSahte;
    if (sahte == null) {
      try {
        await _motor.cancel();
      } catch (_) {}
    }
    dinliyor.value = false;
    metin.value = '';
  }
}

/// Testlerde gercek mikrofonun yerine gecen arayuz.
@visibleForTesting
abstract class DinlemeSahtesi {
  Future<bool> hazirla();
  Future<bool> baslat(ValueNotifier<String> metin, ValueNotifier<bool> dinliyor);
  String durdur(ValueNotifier<String> metin);
}
