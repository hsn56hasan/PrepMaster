/* ============================================================================
   SIVI CAM — kartların arkasını bulanıklaştırmak yerine büken cam
   ----------------------------------------------------------------------------
   Düz CSS bulanıklığı (backdrop-filter: blur) arkadaki deseni gri bir lekeye
   çevirir. Gerçek cam ise arkasını bükerek gösterir. Bunu bir SVG süzgeciyle
   yapıyoruz: bir yer değiştirme haritası (displacement map) arkadaki her
   pikseli haritadaki renge göre biraz kaydırıyor.

   Yalnızca Chromium tabanlı masaüstü tarayıcılarda açılır: backdrop-filter
   içinde url(#süzgeç) kullanımını şu an yalnız onlar destekliyor. Safari ve
   Firefox'ta ya da telefonda bildiğimiz buzlu cam (bulanıklık) kalır.

   Harita bir kez, sayfa açılırken tuvalde çiziliyor; her kart aynı haritayı
   kendi boyuna gerilmiş olarak kullanıyor.
   ============================================================================ */
(function () {
  'use strict';

  var kok = document.documentElement;

  function chromiumMu() {
    var ud = navigator.userAgentData;
    if (ud && Array.isArray(ud.brands)) {
      return ud.brands.some(function (b) { return /Chromium/i.test(b.brand); });
    }
    return !!window.chrome && /Chrome\//.test(navigator.userAgent);
  }

  function uygunMu() {
    if (!chromiumMu()) return false;
    if (!window.matchMedia) return false;
    if (!matchMedia('(min-width: 768px) and (pointer: fine)').matches) return false;
    if (matchMedia('(prefers-reduced-transparency: reduce)').matches) return false;
    return true;
  }

  /* Haritayı çiz: R kanalı yatay, G kanalı dikey kayma. 128 = kayma yok.
     İki bileşen var: kartın her yerine yayılan yumuşak dalgalar (sıvı görünüm)
     ve kenarlara yaklaştıkça artan dışa doğru kırılma (camın kalın kenarı). */
  function haritaCiz() {
    var B = 256;
    var tuval = document.createElement('canvas');
    tuval.width = B;
    tuval.height = B;
    var c = tuval.getContext('2d');
    var resim = c.createImageData(B, B);
    var v = resim.data;
    var TAU = Math.PI * 2;
    for (var y = 0; y < B; y++) {
      for (var x = 0; x < B; x++) {
        var u = x / (B - 1);
        var w = y / (B - 1);
        var dalgaX = Math.sin(TAU * (1.15 * u + 0.38 * Math.sin(TAU * 0.75 * w)));
        var dalgaY = Math.cos(TAU * (1.05 * w + 0.34 * Math.sin(TAU * 0.85 * u)));
        var ku = (u - 0.5) * 2;
        var kw = (w - 0.5) * 2;
        var kenarX = ku * ku * ku;
        var kenarY = kw * kw * kw;
        var dx = Math.max(-1, Math.min(1, 0.62 * dalgaX + 0.38 * kenarX));
        var dy = Math.max(-1, Math.min(1, 0.62 * dalgaY + 0.38 * kenarY));
        var i = (y * B + x) * 4;
        v[i] = Math.round(128 + 127 * dx);
        v[i + 1] = Math.round(128 + 127 * dy);
        v[i + 2] = 128;
        v[i + 3] = 255;
      }
    }
    c.putImageData(resim, 0, 0);
    return tuval.toDataURL('image/png');
  }

  /* Kırılma süzgeci her karede yeniden hesaplanıyor; güçlü bir makinede
     kaydırma yaklaşık 60 kare/sn'de kalıyor. Zayıf bir makinede bundan da
     yavaşsa ilk kaydırmalarda ölçüp buzlu cama dönüyoruz. */
  function hizBekcisi() {
    var sureler = [];
    var zincir = false;
    var bitti = false;
    var sonKaydirma = 0;
    /* Yalnız kaydırma sürerken geçen kareler sayılır; kaydırma durunca zincir
       kendiliğinden kopar, bir sonraki kaydırmada yeniden başlar. */
    function kareSay(onceki) {
      requestAnimationFrame(function (simdi) {
        if (bitti) return;
        if (simdi - sonKaydirma > 200) { zincir = false; return; }
        sureler.push(simdi - onceki);
        if (sureler.length >= 60) {
          bitti = true;
          window.removeEventListener('scroll', kaydi, true);
          sureler.sort(function (a, b) { return a - b; });
          if (sureler[30] > 26) kok.classList.remove('cam-sivi');
          return;
        }
        kareSay(simdi);
      });
    }
    function kaydi() {
      sonKaydirma = performance.now();
      if (zincir || bitti) return;
      zincir = true;
      requestAnimationFrame(function (t) { kareSay(t); });
    }
    window.addEventListener('scroll', kaydi, { capture: true, passive: true });
  }

  function kur() {
    if (!uygunMu()) return;
    var harita = document.getElementById('pk-sivi-harita');
    if (!harita) return;
    try {
      var adres = haritaCiz();
      harita.setAttribute('href', adres);
      harita.setAttributeNS('http://www.w3.org/1999/xlink', 'xlink:href', adres);
      kok.classList.add('cam-sivi');
      hizBekcisi();
    } catch (e) {
      /* Tuval çizilemezse buzlu cam kalır; sayfa etkilenmez. */
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', kur);
  } else {
    kur();
  }
})();
