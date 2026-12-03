import 'package:flutter/material.dart';
import 'package:webview_flutter/webview_flutter.dart';

/// 3B KONUSAN ROBOT (mobil).
///
/// Robotun kendisi weble AYNI kod: assets/robot/robot3d.js (kaynagi static/js/robot3d.js,
/// kopyasi scripts/sync_mobile_assets.py ile tazeleniyor). Flutter tarafinda yeniden
/// yazmak yerine WebView icinde calistiriliyor; boylece agiz eslemesi ve robotun gorunusu
/// iki platformda birebir ayni kaliyor ve tek yerde bakim goruyor.
///
/// INTERNET GEREKMEZ: three.js ve robot sayfasi uygulamanin icinden yukleniyor.
///
/// Kullanim:
///   final kontrol = Robot3dKontrol();
///   Robot3d(kontrol: kontrol)          // ekrana koy
///   kontrol.hal('konusuyor');          // durum degistir
///   kontrol.vizem('a');                // agiz sekli
class Robot3dKontrol {
  WebViewController? _controller;
  bool _hazir = false;

  /// Son istenen hal: WebView hazir olmadan once cagrilirsa hazir olunca uygulanir.
  String _bekleyenHal = 'bos';

  /// 3B gercekten calisiyor mu (WebGL var mi). Ekran buna gore yedek gosterebilir.
  final ValueNotifier<bool> calisiyor = ValueNotifier<bool>(false);

  void _bagla(WebViewController c) => _controller = c;

  void _hazirla() {
    _hazir = true;
    hal(_bekleyenHal);
  }

  void hal(String h) {
    _bekleyenHal = h;
    if (!_hazir) return;
    _calistir("window.pkHal && window.pkHal('${_kacir(h)}')");
  }

  void vizem(String v) {
    if (!_hazir) return;
    _calistir("window.pkVizem && window.pkVizem('${_kacir(v)}')");
  }

  /// Tek tirnak ve ters bolu kaciriliyor: vizem harfi disaridan gelen bir metinden
  /// turetiliyor, dogrudan JavaScript'e gomuluyor.
  String _kacir(String s) => s.replaceAll('\\', r'\\').replaceAll("'", r"\'");

  void _calistir(String js) {
    final c = _controller;
    if (c == null) return;
    // Hata yutuluyor: 3B gorsel bir suslemedir, konusma akisini durdurmamali.
    c.runJavaScript(js).catchError((_) {});
  }

  void dispose() {
    calisiyor.dispose();
  }
}

class Robot3d extends StatefulWidget {
  final Robot3dKontrol kontrol;
  final double yukseklik;

  const Robot3d({super.key, required this.kontrol, this.yukseklik = 170});

  @override
  State<Robot3d> createState() => _Robot3dState();
}

class _Robot3dState extends State<Robot3d> {
  WebViewController? _controller;
  bool _hata = false;

  @override
  void initState() {
    super.initState();
    _kur();
  }

  void _kur() {
    try {
      final c = WebViewController()
        ..setJavaScriptMode(JavaScriptMode.unrestricted)
        // Saydam zemin: robot ekranin kendi arka planinin uzerinde dursun.
        ..setBackgroundColor(const Color(0x00000000))
        ..addJavaScriptChannel('PKRobotKanal', onMessageReceived: (mesaj) {
          if (!mounted) return;
          final hazir = mesaj.message == 'hazir';
          widget.kontrol.calisiyor.value = hazir;
          if (hazir) widget.kontrol._hazirla();
        })
        ..loadFlutterAsset('assets/robot/robot.html');
      widget.kontrol._bagla(c);
      _controller = c;
    } catch (_) {
      // WebView kurulamadi (ornegin desteklenmeyen platform): ekran yedege duser.
      _hata = true;
    }
  }

  @override
  Widget build(BuildContext context) {
    if (_hata || _controller == null) return const SizedBox.shrink();
    return SizedBox(
      height: widget.yukseklik,
      child: IgnorePointer(
        // Robot dekoratif: dokunuslar altindaki ekrana gitsin, WebView yakalamasin.
        child: WebViewWidget(controller: _controller!),
      ),
    );
  }
}
