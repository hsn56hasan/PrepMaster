import 'dart:async';

import 'package:flutter/material.dart';

import '../models/konusma_oturumu.dart';
import '../services/api_service.dart';
import '../services/dinleme_servisi.dart';
import '../services/speech_service.dart';
import '../theme/app_theme.dart';

/// KONUSAN YAPAY ZEKA: ogrenci mikrofona konusur, robot Ingilizce karsilik verir.
///
/// Dongu: DinlemeServisi sesi metne cevirir -> sunucu -> EVREN -> SpeechService robotun
/// yanitini seslendirir. SES KAYDI SUNUCUYA HIC GITMIYOR, yalnizca metin gider.
///
/// Telefonda tanima motoru yoksa ya da mikrofon izni verilmezse ekran KAPANMAZ: ogrenci
/// soyledigini yazarak gonderir, robot yine sesli yanit verir.
class KonusmaChatScreen extends StatefulWidget {
  /// 'exam' = sinav provasi (gercek gorevle), 'chat' = serbest sohbet.
  final String kip;
  final String? gorevId;
  final String seviye;
  final String? universiteId;

  const KonusmaChatScreen({
    super.key,
    required this.kip,
    this.gorevId,
    this.seviye = 'B2',
    this.universiteId,
  });

  @override
  State<KonusmaChatScreen> createState() => _KonusmaChatScreenState();
}

class _KonusmaChatScreenState extends State<KonusmaChatScreen> {
  static const Duration _sorguAraligi = Duration(milliseconds: 1500);
  static const int _azamiSorgu = 60; // ~90 saniye
  static const int _azamiBosSorgu = 5;

  final List<KonusmaTuru> _turlar = [];
  final TextEditingController _yaziController = TextEditingController();
  final ScrollController _kaydirma = ScrollController();

  KonusmaBaslangici? _baslangic;
  KonusmaPuani? _puan;
  String _puanlayici = '';
  bool _yukleniyor = true;
  bool _gonderiliyor = false;
  bool _puanlamaSuruyor = false;
  bool _bitti = false;
  bool _tanimaVar = false;
  bool _dinliyor = false;
  int _turSayisi = 0;
  int _azamiTur = 12;
  int _kelimeSayisi = 0;
  String? _not;
  bool _notUyari = false;
  Timer? _sorguTimer;
  int _sorguSayisi = 0;
  int _bosSorgu = 0;
  String? _oturumId;

  @override
  void initState() {
    super.initState();
    DinlemeServisi.instance.dinliyor.addListener(_dinlemeDegisti);
    _baslat();
  }

  @override
  void dispose() {
    _sorguTimer?.cancel();
    DinlemeServisi.instance.dinliyor.removeListener(_dinlemeDegisti);
    DinlemeServisi.instance.iptal();
    SpeechService.instance.stop();
    _yaziController.dispose();
    _kaydirma.dispose();
    super.dispose();
  }

  void _dinlemeDegisti() {
    if (!mounted) return;
    setState(() => _dinliyor = DinlemeServisi.instance.dinliyor.value);
  }

  void _notYaz(String metin, {bool uyari = false}) {
    if (!mounted) return;
    setState(() {
      _not = metin;
      _notUyari = uyari;
    });
  }

  Future<void> _baslat() async {
    setState(() => _yukleniyor = true);
    _tanimaVar = await DinlemeServisi.instance.hazirla();
    final b = await ApiService().konusmaBaslat(
      kip: widget.kip,
      gorevId: widget.gorevId,
      seviye: widget.seviye,
      universiteId: widget.universiteId,
    );
    if (!mounted) return;
    if (b == null || b.oturumId.isEmpty) {
      setState(() {
        _yukleniyor = false;
        _not = 'Konusma baslatilamadi. Baglantini kontrol edip tekrar dene.';
        _notUyari = true;
      });
      return;
    }
    setState(() {
      _baslangic = b;
      _oturumId = b.oturumId;
      _azamiTur = b.azamiTur;
      _turlar.add(KonusmaTuru(rol: 'robot', metin: b.robotMetni));
      _yukleniyor = false;
      if (!b.evrenBagli) {
        _not = 'Yapay zeka su an bagli degil; robot hazir cumlelerle devam eder.';
        _notUyari = true;
      } else if (!_tanimaVar) {
        _not = 'Telefonunda Ingilizce konusma tanima bulunamadi ya da mikrofon izni yok. '
            'Soyledigini yazarak gonderebilirsin; robot yine sesli yanit verir.';
        _notUyari = true;
      } else {
        _not = null;
      }
    });
    SpeechService.instance.speak(b.robotMetni);
  }

  void _asagiKaydir() {
    if (!_kaydirma.hasClients) return;
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (_kaydirma.hasClients) {
        _kaydirma.animateTo(_kaydirma.position.maxScrollExtent,
            duration: const Duration(milliseconds: 250), curve: Curves.easeOut);
      }
    });
  }

  Future<void> _mikrofon() async {
    if (_bitti || _gonderiliyor || _oturumId == null) return;
    if (!_tanimaVar) {
      final metin = _yaziController.text.trim();
      _yaziController.clear();
      await _turGonder(metin);
      return;
    }
    if (_dinliyor) {
      final soz = await DinlemeServisi.instance.durdur();
      await _turGonder(soz);
    } else {
      // Robot konusuyorsa kesilsin: ustune konusmasinlar.
      await SpeechService.instance.stop();
      final ok = await DinlemeServisi.instance.baslat();
      if (!ok) {
        setState(() => _tanimaVar = false);
        _notYaz('Mikrofon baslatilamadi. Soyledigini yazarak gonderebilirsin.', uyari: true);
      }
    }
  }

  Future<void> _turGonder(String metin) async {
    final soz = metin.trim();
    if (soz.isEmpty) {
      _notYaz('Soyledigin anlasilamadi. Mikrofona biraz daha yakin ve net konusmayi dene.',
          uyari: true);
      return;
    }
    setState(() {
      _gonderiliyor = true;
      _not = null;
      _turlar.add(KonusmaTuru(rol: 'ogrenci', metin: soz));
    });
    _asagiKaydir();
    final y = await ApiService().konusmaTuru(_oturumId!, soz);
    if (!mounted) return;
    if (y == null) {
      setState(() => _gonderiliyor = false);
      _notYaz('Yanit alinamadi. Baglantini kontrol edip tekrar dene.', uyari: true);
      return;
    }
    setState(() {
      _gonderiliyor = false;
      _turSayisi = y.turSayisi;
      _azamiTur = y.azamiTur;
      _kelimeSayisi = y.kelimeSayisi;
      _turlar.add(KonusmaTuru(rol: 'robot', metin: y.robotMetni));
      if (y.yedek) {
        _not = 'Yapay zekaya ulasilamadi; robot hazir bir cumleyle devam etti.';
        _notUyari = true;
      } else if (y.sinirDoldu) {
        _not = 'Tur sinirina ulastin. Simdi konusmayi bitirip puanini alabilirsin.';
        _notUyari = false;
      }
    });
    _asagiKaydir();
    SpeechService.instance.speak(y.robotMetni);
  }

  Future<void> _bitir() async {
    if (_oturumId == null || _bitti) return;
    await DinlemeServisi.instance.iptal();
    await SpeechService.instance.stop();
    setState(() {
      _puanlamaSuruyor = true;
      _not = 'Konusman puanlaniyor...';
      _notUyari = false;
    });
    final d = await ApiService().konusmaBitir(_oturumId!);
    if (!mounted) return;
    if (d == null) {
      setState(() {
        _puanlamaSuruyor = false;
        _not = 'Puanlama icin biraz daha konusman gerekiyor. Birkac tur daha konusup tekrar dene.';
        _notUyari = true;
      });
      return;
    }
    if (d.puanlamaSuruyor) {
      _sorguSayisi = 0;
      _bosSorgu = 0;
      _sorguTimer?.cancel();
      _sorguTimer = Timer.periodic(_sorguAraligi, (_) => _sorgula());
    } else {
      _sonucuGoster(d);
    }
  }

  Future<void> _sorgula() async {
    if (!mounted || _oturumId == null) {
      _sorguTimer?.cancel();
      return;
    }
    _sorguSayisi++;
    final y = await ApiService().konusmaDurumu(_oturumId!);
    if (!mounted) return;
    final d = y.durum;
    if (d == null) {
      if (y.kalici) {
        _sorguTimer?.cancel();
        setState(() => _puanlamaSuruyor = false);
        _notYaz('Puanlama kaydina ulasilamadi.', uyari: true);
        return;
      }
      // Hiz siniri "bos deneme" SAYILMAZ: pencere en cok bir dakikada aciliyor ve bizim
      // toplam suremiz 90 saniye. Saymak odenmis puani kaybettirir.
      if (!y.hizSiniri) {
        _bosSorgu++;
        if (_bosSorgu >= _azamiBosSorgu) {
          _sorguTimer?.cancel();
          setState(() => _puanlamaSuruyor = false);
          _notYaz('Puanlama sonucu alinamadi. Biraz sonra tekrar dene.', uyari: true);
          return;
        }
      }
      if (_sorguSayisi >= _azamiSorgu) {
        _sorguTimer?.cancel();
        setState(() => _puanlamaSuruyor = false);
        _notYaz('Puanlama zamaninda gelmedi.', uyari: true);
      }
      return;
    }
    _bosSorgu = 0;
    if (!d.puanlamaSuruyor) {
      _sorguTimer?.cancel();
      _sonucuGoster(d);
      return;
    }
    if (_sorguSayisi >= _azamiSorgu) {
      _sorguTimer?.cancel();
      setState(() => _puanlamaSuruyor = false);
      _notYaz('Puanlama zamaninda gelmedi.', uyari: true);
    }
  }

  void _sonucuGoster(KonusmaDurumu d) {
    setState(() {
      _puanlamaSuruyor = false;
      _bitti = true;
      _puan = d.puan;
      _puanlayici = d.puanlayici;
      _not = null;
    });
    _asagiKaydir();
  }

  // ---------------- cizim ----------------

  @override
  Widget build(BuildContext context) {
    final kipAdi = widget.kip == 'exam' ? 'Sinav provasi' : 'Serbest sohbet';
    return Scaffold(
      backgroundColor: Colors.white,
      appBar: AppBar(
        title: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text('Konusan yapay zeka',
                style: TextStyle(fontSize: 15, fontWeight: FontWeight.w900)),
            Text('$kipAdi • $_turSayisi / $_azamiTur tur',
                style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w600)),
          ],
        ),
        backgroundColor: Colors.white,
        foregroundColor: Colors.black87,
        elevation: 0.5,
      ),
      body: _yukleniyor
          ? const Center(child: CircularProgressIndicator())
          : Column(
              children: [
                if (_not != null) _notKutusu(),
                Expanded(child: _dokum()),
                if (_dinliyor) _canliMetin(),
                if (!_bitti) _altCubuk(),
              ],
            ),
    );
  }

  Widget _notKutusu() {
    final zemin = _notUyari ? const Color(0xFFFFFBEB) : const Color(0xFFEEF5F1);
    final yazi = _notUyari ? const Color(0xFF92400E) : const Color(0xFF1E40AF);
    return Container(
      width: double.infinity,
      margin: const EdgeInsets.fromLTRB(12, 10, 12, 0),
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: zemin,
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: yazi.withValues(alpha: 0.25)),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          if (_puanlamaSuruyor)
            Padding(
              padding: const EdgeInsets.only(right: 10, top: 2),
              child: SizedBox(
                width: 14,
                height: 14,
                child: CircularProgressIndicator(strokeWidth: 2, color: yazi),
              ),
            ),
          Expanded(
            child: Text(_not!,
                style: TextStyle(fontSize: 11, fontWeight: FontWeight.w700, color: yazi)),
          ),
        ],
      ),
    );
  }

  Widget _dokum() {
    return ListView(
      controller: _kaydirma,
      padding: const EdgeInsets.all(12),
      children: [
        if (_baslangic?.gorevYonergesi != null) _gorevKutusu(),
        ..._turlar.map(_balon),
        if (_gonderiliyor)
          const Padding(
            padding: EdgeInsets.symmetric(vertical: 10),
            child: Row(children: [
              SizedBox(width: 14, height: 14, child: CircularProgressIndicator(strokeWidth: 2)),
              SizedBox(width: 8),
              Text('Yapay zeka yaniti hazirliyor...',
                  style: TextStyle(fontSize: 11, color: Colors.black54)),
            ]),
          ),
        if (_puan != null) _sonucKarti(_puan!),
        const SizedBox(height: 12),
      ],
    );
  }

  Widget _gorevKutusu() {
    return Container(
      margin: const EdgeInsets.only(bottom: 12),
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: const Color(0xFFEEF5F1),
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: const Color(0xFFDDE9E2)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(_baslangic?.gorevBasligi ?? 'Gorev',
              style: const TextStyle(
                  fontSize: 12, fontWeight: FontWeight.w900, color: Color(0xFF14221B))),
          const SizedBox(height: 6),
          Text(_baslangic!.gorevYonergesi!,
              style: const TextStyle(fontSize: 11, height: 1.5, color: Colors.black87)),
        ],
      ),
    );
  }

  Widget _balon(KonusmaTuru t) {
    final robot = t.robotMu;
    return Align(
      alignment: robot ? Alignment.centerLeft : Alignment.centerRight,
      child: Container(
        margin: const EdgeInsets.only(bottom: 10),
        padding: const EdgeInsets.all(12),
        constraints: BoxConstraints(maxWidth: MediaQuery.of(context).size.width * 0.82),
        decoration: BoxDecoration(
          color: robot ? const Color(0xFFEEF5F1) : const Color(0xFF1E293B),
          borderRadius: BorderRadius.circular(16),
          border: robot ? Border.all(color: const Color(0xFFDDE9E2)) : null,
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(robot ? 'YAPAY ZEKA' : 'SEN',
                style: TextStyle(
                    fontSize: 9,
                    fontWeight: FontWeight.w900,
                    letterSpacing: 0.5,
                    color: robot ? const Color(0xFF4A775F) : Colors.white70)),
            const SizedBox(height: 4),
            Text(t.metin,
                style: TextStyle(
                    fontSize: 12,
                    height: 1.5,
                    color: robot ? Colors.black87 : Colors.white)),
          ],
        ),
      ),
    );
  }

  Widget _canliMetin() {
    return ValueListenableBuilder<String>(
      valueListenable: DinlemeServisi.instance.metin,
      builder: (_, metin, _) => Container(
        width: double.infinity,
        margin: const EdgeInsets.fromLTRB(12, 0, 12, 8),
        padding: const EdgeInsets.all(12),
        decoration: BoxDecoration(
          color: Colors.grey.shade50,
          borderRadius: BorderRadius.circular(14),
          border: Border.all(color: AppTheme.borderSubtle),
        ),
        child: Text(metin.isEmpty ? 'Dinliyorum...' : metin,
            style: TextStyle(
                fontSize: 11,
                fontStyle: FontStyle.italic,
                color: metin.isEmpty ? Colors.black45 : Colors.black87)),
      ),
    );
  }

  Widget _altCubuk() {
    return SafeArea(
      top: false,
      child: Container(
        padding: const EdgeInsets.all(12),
        decoration: BoxDecoration(
          border: Border(top: BorderSide(color: AppTheme.borderSubtle)),
        ),
        child: Column(
          children: [
            if (!_tanimaVar)
              Padding(
                padding: const EdgeInsets.only(bottom: 10),
                child: TextField(
                  key: const Key('konusma_yazma_alani'),
                  controller: _yaziController,
                  maxLines: 3,
                  minLines: 1,
                  maxLength: 2000,
                  style: const TextStyle(fontSize: 12),
                  decoration: const InputDecoration(
                    hintText: 'I think public transport in Istanbul...',
                    isDense: true,
                    border: OutlineInputBorder(),
                    counterText: '',
                  ),
                ),
              ),
            Row(
              children: [
                Expanded(
                  child: ElevatedButton.icon(
                    key: const Key('konusma_mikrofon'),
                    onPressed: _gonderiliyor ? null : _mikrofon,
                    icon: Icon(_dinliyor ? Icons.stop : (_tanimaVar ? Icons.mic : Icons.send),
                        size: 18),
                    label: Text(_dinliyor
                        ? 'Bitirdim, gonder'
                        : (_tanimaVar ? 'Konusmaya basla' : 'Gonder')),
                    style: ElevatedButton.styleFrom(
                      backgroundColor: _dinliyor ? AppTheme.accentRose : AppTheme.brandBlue,
                      foregroundColor: Colors.white,
                      padding: const EdgeInsets.symmetric(vertical: 14),
                      textStyle: const TextStyle(fontSize: 12, fontWeight: FontWeight.w900),
                    ),
                  ),
                ),
                const SizedBox(width: 10),
                OutlinedButton.icon(
                  key: const Key('konusma_bitir'),
                  onPressed: _puanlamaSuruyor ? null : _bitir,
                  icon: const Icon(Icons.task_alt, size: 18),
                  label: const Text('Bitir'),
                  style: OutlinedButton.styleFrom(
                    padding: const EdgeInsets.symmetric(vertical: 14, horizontal: 12),
                    textStyle: const TextStyle(fontSize: 12, fontWeight: FontWeight.w900),
                  ),
                ),
              ],
            ),
            if (_kelimeSayisi > 0)
              Padding(
                padding: const EdgeInsets.only(top: 8),
                child: Text('$_kelimeSayisi kelime konustun',
                    style: const TextStyle(fontSize: 10, color: Colors.black45)),
              ),
          ],
        ),
      ),
    );
  }

  Widget _sonucKarti(KonusmaPuani p) {
    final evrenle = _puanlayici == 'evren';
    final olcutler = <List<Object>>[
      if (p.akicilik != null) ['Akicilik', p.akicilik!],
      if (p.telaffuz != null) ['Telaffuz', p.telaffuz!],
      if (p.kelime != null) ['Kelime', p.kelime!],
      if (p.dilbilgisi != null) ['Dilbilgisi', p.dilbilgisi!],
    ];
    return Column(
      key: const Key('konusma_sonuc'),
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const SizedBox(height: 6),
        Container(
          width: double.infinity,
          padding: const EdgeInsets.all(12),
          decoration: BoxDecoration(
            color: evrenle ? const Color(0xFFF1F5F9) : const Color(0xFFFFFBEB),
            borderRadius: BorderRadius.circular(14),
          ),
          child: Text(
            evrenle
                ? 'Bu puan EVREN dil modeli degerlendirmesidir.'
                : 'Yapay zeka degerlendirmesi alinamadi; asagidaki puan kural tabanli '
                    'puanlayicidan geldi.',
            style: TextStyle(
                fontSize: 11,
                fontWeight: FontWeight.w700,
                color: evrenle ? const Color(0xFF334155) : const Color(0xFF92400E)),
          ),
        ),
        const SizedBox(height: 10),
        Container(
          width: double.infinity,
          padding: const EdgeInsets.all(18),
          decoration: BoxDecoration(
            gradient: LinearGradient(
              colors: p.gecti
                  ? [const Color(0xFF065F46), const Color(0xFF047857)]
                  : [const Color(0xFF14221B), const Color(0xFF0F172A)],
              begin: Alignment.topLeft,
              end: Alignment.bottomRight,
            ),
            borderRadius: BorderRadius.circular(18),
          ),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(p.gecti ? '✓ Muafiyet Barajini Gecti' : 'Baraj altinda',
                  style: const TextStyle(
                      fontSize: 11, fontWeight: FontWeight.w900, color: Colors.white)),
              const SizedBox(height: 6),
              Text('Konusma Puani: ${p.genelPuan} / 100',
                  style: const TextStyle(
                      fontSize: 20, fontWeight: FontWeight.w900, color: Colors.white)),
              const SizedBox(height: 4),
              Text(
                  'Tahmini CEFR: ${p.cefr}'
                  '${p.kelimeSayisi > 0 ? ' • ${p.kelimeSayisi} kelime' : ''}'
                  '${p.konusmaHizi > 0 ? ' • ${p.konusmaHizi.toStringAsFixed(0)} kelime/dk' : ''}',
                  style: const TextStyle(fontSize: 10, color: Colors.white70)),
            ],
          ),
        ),
        if (olcutler.isNotEmpty) ...[
          const SizedBox(height: 10),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: olcutler
                .map((x) => Container(
                      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
                      decoration: BoxDecoration(
                        color: Colors.grey.shade50,
                        borderRadius: BorderRadius.circular(12),
                        border: Border.all(color: AppTheme.borderSubtle),
                      ),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(x[0] as String,
                              style: const TextStyle(
                                  fontSize: 9,
                                  fontWeight: FontWeight.w900,
                                  color: Colors.black45)),
                          Text('${x[1]} / 25',
                              style: const TextStyle(
                                  fontSize: 14, fontWeight: FontWeight.w900)),
                        ],
                      ),
                    ))
                .toList(),
          ),
        ],
        if (p.duzeltmeler.isNotEmpty) ...[
          const SizedBox(height: 12),
          Container(
            width: double.infinity,
            padding: const EdgeInsets.all(14),
            decoration: BoxDecoration(
              color: const Color(0xFFEEF5F1),
              borderRadius: BorderRadius.circular(16),
              border: Border.all(color: const Color(0xFFDDE9E2)),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text('Soyledigin → Daha iyisi',
                    style: TextStyle(
                        fontSize: 11, fontWeight: FontWeight.w900, color: Color(0xFF14221B))),
                const SizedBox(height: 8),
                ...p.duzeltmeler.map((d) => Padding(
                      padding: const EdgeInsets.only(bottom: 6),
                      child: RichText(
                        text: TextSpan(children: [
                          TextSpan(
                              text: d.soylenen,
                              style: const TextStyle(
                                  fontSize: 11,
                                  color: Colors.black45,
                                  decoration: TextDecoration.lineThrough)),
                          const TextSpan(
                              text: '  →  ', style: TextStyle(fontSize: 11, color: Colors.black45)),
                          TextSpan(
                              text: d.dahaIyisi,
                              style: const TextStyle(
                                  fontSize: 11,
                                  fontWeight: FontWeight.w900,
                                  color: Color(0xFF14221B))),
                        ]),
                      ),
                    )),
              ],
            ),
          ),
        ],
        const SizedBox(height: 12),
        _listeKutusu('Guclu yonlerin', p.gucluYonler, const Color(0xFFECFDF5),
            const Color(0xFF065F46)),
        const SizedBox(height: 10),
        _listeKutusu('Gelistirilecek noktalar', p.gelistirilecekler,
            const Color(0xFFFFFBEB), const Color(0xFF92400E)),
        const SizedBox(height: 14),
        Row(
          children: [
            Expanded(
              child: ElevatedButton(
                onPressed: () {
                  setState(() {
                    _turlar.clear();
                    _puan = null;
                    _bitti = false;
                    _turSayisi = 0;
                    _kelimeSayisi = 0;
                    _puanlayici = '';
                  });
                  _baslat();
                },
                style: ElevatedButton.styleFrom(
                  backgroundColor: AppTheme.brandBlue,
                  foregroundColor: Colors.white,
                  padding: const EdgeInsets.symmetric(vertical: 13),
                ),
                child: const Text('Yeni konusma',
                    style: TextStyle(fontSize: 12, fontWeight: FontWeight.w900)),
              ),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: OutlinedButton(
                onPressed: () => Navigator.of(context).maybePop(),
                style: OutlinedButton.styleFrom(
                    padding: const EdgeInsets.symmetric(vertical: 13)),
                child: const Text('Kapat',
                    style: TextStyle(fontSize: 12, fontWeight: FontWeight.w900)),
              ),
            ),
          ],
        ),
      ],
    );
  }

  Widget _listeKutusu(String baslik, List<String> satirlar, Color zemin, Color yazi) {
    if (satirlar.isEmpty) return const SizedBox.shrink();
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(color: zemin, borderRadius: BorderRadius.circular(16)),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(baslik,
              style: TextStyle(fontSize: 11, fontWeight: FontWeight.w900, color: yazi)),
          const SizedBox(height: 6),
          ...satirlar.map((s) => Padding(
                padding: const EdgeInsets.only(bottom: 4),
                child: Text('• $s',
                    style: TextStyle(fontSize: 11, height: 1.4, color: yazi)),
              )),
        ],
      ),
    );
  }
}
