// PrepKampüs hamur rehberi: kolsuz bacaksız hamur topağı bölümden bölüme zıplayıp anlatır.
// Turların hedefleri ve metinleri dosyanın sonunda.
(function () {
  const TAU = Math.PI * 2;
  const S = 140, R = 36; // tuval boyu ve hamur yarıçapı
  const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;

  function baslat(turlar) {
    let tur = null, adimlar = [], durdu = false, gizli = true, disarida = 0, soru = false, sakla = 0;
    const sustu = () => { try { return !!sessionStorage.getItem('pk_hamur_sus'); } catch { return false; } };
    const goruldu = (ad) => { try { return !!localStorage.getItem('pk_hamur_' + ad); } catch { return true; } };
    const gorulduYap = (ad) => { try { localStorage.setItem('pk_hamur_' + ad, '1'); } catch {} };
    const gorunen = (sec) => [...document.querySelectorAll(sec)].find((el) => el.getClientRects().length);
    const style = document.createElement('style');
    style.textContent = `
      .hr-hamur{position:fixed;left:0;top:0;width:${S}px;height:${S}px;z-index:2147483000;pointer-events:none}
      .hr-tut{position:fixed;left:0;top:0;width:76px;height:64px;border:0;background:none;border-radius:50%;cursor:pointer;z-index:2147483001}
      .hr-tut:focus-visible{outline:3px solid #2ec4b6}
      .hr-balon{position:fixed;left:0;top:0;width:min(300px,calc(100vw - 24px));z-index:2147483002;background:#fffdf9;color:#3d2c2e;
        border-radius:26px;padding:16px 18px 14px;font:500 15px/22px inherit;font-family:inherit;
        box-shadow:0 14px 30px -6px rgba(61,44,46,.28),inset 0 -4px 8px rgba(61,44,46,.08);
        transition:opacity .2s,transform .25s cubic-bezier(.3,1.8,.5,1);transform-origin:50% 100%}
      .hr-balon.gizli{opacity:0;transform:scale(.6);visibility:hidden}
      .hr-balon h4{margin:0 0 4px;font-weight:700;font-size:17px;line-height:23px;color:#1f7a44}
      .hr-balon p{margin:0;color:#3d2c2e;min-height:44px}
      .hr-alt{display:flex;align-items:center;gap:8px;margin-top:12px}
      .hr-alt[hidden]{display:none}
      .hr-yardim{justify-content:flex-end}
      .hr-alt span{margin-right:auto;font-size:12px;color:#7a6466}
      .hr-alt button{border:0;border-radius:999px;padding:7px 14px;font-family:inherit;font-weight:700;font-size:13px;cursor:pointer;background:#ffead2;color:#3d2c2e}
      .hr-alt .ana{background:#1f7a44;color:#fff}
      .hr-isaret{outline:4px solid #4cc26b!important;outline-offset:4px}
      .dark .hr-balon{background:#1e293b;color:#e2e8f0}
      .dark .hr-balon p{color:#e2e8f0}
      .dark .hr-balon h4{color:#86e0a0}
      .dark .hr-alt span{color:#94a3b8}
      .dark .hr-alt button:not(.ana){background:#334155;color:#e2e8f0}
      @media print{.hr-hamur,.hr-tut,.hr-balon{display:none!important}}`;
    document.head.append(style);

    const canvas = document.createElement('canvas');
    canvas.className = 'hr-hamur';
    canvas.setAttribute('aria-hidden', 'true');
    const tut = document.createElement('button');
    tut.className = 'hr-tut';
    tut.setAttribute('aria-label', 'Hamur rehber: yardım al');
    const balon = document.createElement('div');
    balon.className = 'hr-balon gizli';
    balon.setAttribute('role', 'dialog');
    balon.setAttribute('aria-label', 'Site rehberi');
    balon.innerHTML = `<h4></h4><p aria-live="polite"></p><div class="hr-alt"><span></span>
      <button data-k="kapat">Kapat</button><button data-k="geri">Geri</button><button class="ana" data-k="ileri">İleri</button></div>
      <div class="hr-alt hr-yardim" hidden>
      <button data-k="hayir">Hayır</button><button data-k="destek">Destek</button><button class="ana" data-k="tur">Turu göster</button></div>`;
    document.body.append(canvas, tut, balon);

    const ctx = canvas.getContext('2d');
    const dpr = Math.min(devicePixelRatio || 1, 2);
    canvas.width = canvas.height = S * dpr;
    ctx.scale(dpr, dpr);

    const h4 = balon.querySelector('h4'), p = balon.querySelector('p'), say = balon.querySelector('span');
    // Köşedeki bekleme yeri; çerez bandı ve alt menü varsa üstlerinde durur.
    const home = () => {
      const engel = ['#cookie-notice', '#mobile-bottom-nav'].map(gorunen).filter(Boolean)
        .map((el) => el.getBoundingClientRect().top);
      return { x: innerWidth - 56, y: Math.min(innerHeight, ...engel) - 54 };
    };
    const pos = home();
    let index = -1, hedef = null, hop = null, t = 0;
    let squash = 0, squashV = 0, wobble = 0, konus = 0, yazilan = 0, bekle = 0, hover = false;
    let blink = 0, nextBlink = 2;
    const bak = { x: 0, y: 0 }, mouse = { x: 0, y: 0 };

    // Hamurun oturacağı nokta: hedefin sol üst köşesi, ekran içinde tutulur.
    function yer() {
      if (!hedef) return home();
      const r = hedef.getBoundingClientRect();
      // Üst menüdeki küçük düğmelerin altında, diğer kutuların köşesinde durur.
      const altta = r.top < 110 && r.height < 120;
      return {
        x: Math.max(50, Math.min(innerWidth - 50, r.left + Math.min(56, r.width / 2))),
        y: Math.max(90, Math.min(innerHeight - 60, altta ? r.bottom + 18 : r.top - 28)),
      };
    }

    // Tur dışında sağ altta durup yardım teklif eder.
    function satir(yardim) {
      const [turSatiri, yardimSatiri] = balon.querySelectorAll('.hr-alt');
      turSatiri.hidden = yardim;
      yardimSatiri.hidden = !yardim;
    }

    function sor() {
      if (index >= 0) return;
      soru = true;
      // Dar ekranda içeriği kapatmasın diye bir süre sonra kendisi toplanır.
      sakla = innerWidth < 600 ? 10 : 0;
      satir(true);
      h4.textContent = 'Merhaba!';
      p.textContent = 'Yardıma ihtiyacın var mı?';
      p.setAttribute('aria-label', p.textContent);
      if (!gizli) balon.classList.remove('gizli');
    }

    function sus() {
      soru = false;
      balon.classList.add('gizli');
    }

    function git(i) {
      soru = false;
      satir(false);
      hedef?.classList.remove('hr-isaret');
      // Sayfada bulunmayan ya da gizli adımlar atlanır.
      const yon = i >= index ? 1 : -1;
      let el = null;
      while (i >= 0 && i < adimlar.length) {
        el = gorunen(adimlar[i].sec);
        if (el) break;
        i += yon;
      }
      if (i < 0 || i >= adimlar.length) return bitir();
      index = i;
      hedef = el;
      balon.classList.add('gizli');
      const r = el.getBoundingClientRect();
      const blok = r.height > innerHeight * 0.6 ? 'start' : 'center';
      el.style.scrollMarginTop = '110px';
      el.scrollIntoView({ behavior: calm ? 'auto' : 'smooth', block: blok, inline: 'center' });
      yola(anlat);
    }

    // Zıplaya zıplaya yol alır: her sıçrama öncesi ezilir, havada uzar.
    function yola(sonra) {
      const b = yer();
      const mesafe = Math.hypot(b.x - pos.x, b.y - pos.y);
      if (calm || mesafe < 4) { Object.assign(pos, b); hop = null; return sonra?.(); }
      const n = Math.max(1, Math.min(4, Math.round(mesafe / 190)));
      hop = { x: pos.x, y: pos.y, n, k: 0, u: -0.16, sonra };
      squashV += 3.5;
    }

    function anlat() {
      const a = adimlar[index];
      hedef.classList.add('hr-isaret');
      h4.textContent = a.baslik;
      p.textContent = '';
      p.setAttribute('aria-label', a.metin);
      say.textContent = `${index + 1} / ${adimlar.length}`;
      balon.querySelector('[data-k=ileri]').textContent = index === adimlar.length - 1 ? 'Bitir' : 'İleri';
      yazilan = calm ? a.metin.length : 0;
      bekle = 3.5 + a.metin.length * 0.045;
      balon.classList.remove('gizli');
    }

    function bitir() {
      hedef?.classList.remove('hr-isaret');
      hedef = null;
      index = -1;
      balon.classList.add('gizli');
      yola(() => { if (!sustu()) sor(); });
      if (tur) gorulduYap(tur.ad);
    }

    balon.addEventListener('click', (e) => {
      const k = e.target.dataset.k;
      if (k === 'kapat') bitir();
      if (k === 'hayir') { sus(); try { sessionStorage.setItem('pk_hamur_sus', '1'); } catch {} }
      if (k === 'destek') { sus(); window.openSupportKvkkModal?.('support'); }
      if (k === 'tur') { durdu = false; git(0); }
      if (k === 'ileri') { durdu = false; git(index + 1); }
      if (k === 'geri') { durdu = false; git(Math.max(0, index - 1)); }
    });
    balon.addEventListener('pointerenter', () => { hover = true; });
    balon.addEventListener('pointerleave', () => { hover = false; });
    tut.addEventListener('click', () => { squashV += 4; wobble = 1; if (index < 0) { if (soru) sus(); else sor(); } });
    addEventListener('keydown', (e) => { if (e.key !== 'Escape') return; if (index >= 0) bitir(); else if (soru) sus(); });
    addEventListener('pointermove', (e) => { mouse.x = e.clientX; mouse.y = e.clientY; });
    ['wheel', 'touchmove'].forEach((ad) => addEventListener(ad, () => { durdu = true; }, { passive: true }));

    function step(dt) {
      t += dt;
      let yuk = 0, vx = 0;
      if (hop) {
        const b = yer(); // sayfa kayarken hedef de kayar
        hop.u += dt / 0.42;
        if (hop.u >= 0) {
          const q = Math.min(1, (hop.k + Math.min(1, hop.u)) / hop.n);
          const nx = hop.x + (b.x - hop.x) * q;
          vx = (nx - pos.x) / dt;
          pos.x = nx;
          pos.y = hop.y + (b.y - hop.y) * q;
          yuk = Math.sin(Math.min(1, hop.u) * Math.PI) * 70;
          squash += (-yuk / 260 - squash) * Math.min(1, dt * 14);
        }
        if (hop.u >= 1) {
          squashV += 4.2; wobble = 1; hop.k++; hop.u = -0.12;
          if (hop.k >= hop.n) { const son = hop.sonra; hop = null; son?.(); }
        }
      } else {
        const b = yer();
        pos.x += (b.x - pos.x) * Math.min(1, dt * 9);
        pos.y += (b.y - pos.y) * Math.min(1, dt * 9);
      }

      squashV += (-squash * 210 - squashV * 10) * dt;
      squash = Math.max(-0.35, Math.min(0.45, squash + squashV * dt));
      wobble *= Math.exp(-dt * 3);

      // Anlattığı yer ekrandan çıktıysa ziyaretçi başka yere bakıyordur: tur biter.
      if (index >= 0 && !hop && !balon.classList.contains('gizli')) {
        const r = hedef.getBoundingClientRect();
        disarida = r.bottom < 0 || r.top > innerHeight ? disarida + dt : 0;
        if (disarida > 0.8) { disarida = 0; bitir(); }
      }

      if (soru && sakla > 0 && !gizli && !hover) { sakla -= dt; if (sakla <= 0) sus(); }

      konus = 0;
      if (index >= 0 && !hop && !balon.classList.contains('gizli')) {
        const tam = adimlar[index].metin;
        if (yazilan < tam.length) {
          yazilan = Math.min(tam.length, yazilan + dt * 45);
          konus = 1;
        } else if (!durdu && !hover && !balon.contains(document.activeElement)) {
          bekle -= dt;
          if (bekle <= 0) git(index + 1);
        }
        if (index >= 0) {
          const parca = tam.slice(0, Math.floor(yazilan));
          if (p.textContent !== parca) p.textContent = parca;
        }
      }

      let lx = mouse.x - pos.x, ly = mouse.y - (pos.y - yuk);
      if (hop) { lx = vx; ly = 0; }
      else if (hedef) { const r = hedef.getBoundingClientRect(); lx = r.left + r.width / 2 - pos.x; ly = r.top + r.height / 2 - pos.y; }
      const d = Math.hypot(lx, ly) || 1;
      bak.x += (lx / d - bak.x) * Math.min(1, dt * 8);
      bak.y += (ly / d - bak.y) * Math.min(1, dt * 8);

      nextBlink -= dt;
      if (nextBlink <= 0) { blink = 0.13; nextBlink = 1.5 + Math.random() * 3; }
      blink = Math.max(0, blink - dt);
      return { yuk, egim: Math.max(-0.22, Math.min(0.22, vx / 3000)) };
    }

    function draw({ yuk, egim }) {
      ctx.clearRect(0, 0, S, S);
      const taban = S - 22;
      const nefes = calm ? 0 : Math.sin(t * 2.4) * 0.025;
      const sx = 1 + squash + nefes, sy = 1 / sx;

      ctx.fillStyle = `rgba(120,60,30,${0.22 - yuk / 600})`;
      ctx.beginPath();
      ctx.ellipse(S / 2, taban + 6, R * (1.05 - yuk / 220) * sx, 6, 0, 0, TAU);
      ctx.fill();

      ctx.save();
      ctx.translate(S / 2, taban);
      ctx.rotate(egim);
      ctx.scale(sx, sy);
      ctx.beginPath();
      for (let i = 0; i <= 40; i++) {
        const a = (i / 40) * TAU;
        const k = 1 + 0.03 * Math.sin(a * 3 + 1) + (calm ? 0 : wobble * 0.09 * Math.sin(a * 4 + t * 18) + 0.012 * Math.sin(a * 2 + t * 3));
        const x = Math.cos(a) * R * k * (Math.sin(a) > 0 ? 1.14 : 0.98);
        let y = Math.sin(a) * R * k - R * 0.78;
        if (y > -R * 0.08) y = -R * 0.08 + (y + R * 0.08) * 0.3; // altı yayvan
        i ? ctx.lineTo(x, y) : ctx.moveTo(x, y);
      }
      const g = ctx.createRadialGradient(-R * 0.4, -R * 1.35, 3, 0, -R * 0.7, R * 1.5);
      g.addColorStop(0, '#a8ecb4');
      g.addColorStop(0.5, '#4cc26b');
      g.addColorStop(1, '#27864a');
      ctx.fillStyle = g;
      ctx.fill();

      ctx.fillStyle = 'rgba(255,255,255,.42)';
      ctx.beginPath();
      ctx.ellipse(-R * 0.45, -R * 1.42, R * 0.2, R * 0.1, -0.6, 0, TAU);
      ctx.fill();

      const fy = -R * 0.98;
      [-1, 1].forEach((d) => {
        const ex = d * R * 0.34 + bak.x * 3;
        ctx.fillStyle = '#fffaf2';
        ctx.beginPath();
        ctx.ellipse(ex, fy, 8, blink > 0 ? 1.2 : 9, 0, 0, TAU);
        ctx.fill();
        if (blink > 0) return;
        ctx.fillStyle = '#2b1b17';
        ctx.beginPath(); ctx.arc(ex + bak.x * 3, fy + bak.y * 3, 4.4, 0, TAU); ctx.fill();
        ctx.fillStyle = '#fff';
        ctx.beginPath(); ctx.arc(ex + bak.x * 3 - 1.4, fy + bak.y * 3 - 1.6, 1.5, 0, TAU); ctx.fill();
      });

      const mx = bak.x * 3, my = fy + R * 0.42;
      ctx.fillStyle = ctx.strokeStyle = '#3a1d18';
      ctx.lineWidth = 2.4;
      ctx.lineCap = 'round';
      ctx.beginPath();
      if (konus) { ctx.ellipse(mx, my, 6, 2 + Math.abs(Math.sin(t * 14)) * 5, 0, 0, TAU); ctx.fill(); }
      else { ctx.arc(mx, my - 5, 7, 0.2 * Math.PI, 0.8 * Math.PI); ctx.stroke(); }
      ctx.restore();

      const x = pos.x - S / 2, y = pos.y - yuk - S / 2;
      canvas.style.transform = `translate(${x}px,${y}px)`;
      tut.style.transform = `translate(${pos.x - 38}px,${pos.y - yuk - 16}px)`;

      // Balon anlattığı kutuyu kapatmasın: önce kutunun altı, sonra hamurun üstü.
      const bw = balon.offsetWidth, bh = balon.offsetHeight;
      const bx = Math.max(12, Math.min(innerWidth - bw - 12, pos.x - 40));
      const r = hedef?.getBoundingClientRect();
      let by = r ? Math.max(r.bottom + 16, pos.y + 58) : pos.y + 58;
      if (by + bh > innerHeight - 8) by = pos.y - bh - 40;
      if (by < 8) by = Math.min(innerHeight - bh - 8, pos.y + 58);
      balon.style.left = `${bx}px`;
      balon.style.top = `${by}px`;
    }

    // Hangi ekran açıksa onun turu; giriş paneli ya da bir pencere açıkken rehber saklanır.
    function ekran() {
      const pencere = [...document.querySelectorAll('[id$="-modal"]:not(#auth-modal)')].some((el) => el.getClientRects().length);
      const yeni = pencere ? null : turlar.find((x) => x.gorunur()) || null;
      gizli = !yeni;
      [canvas, tut].forEach((el) => { el.style.display = gizli ? 'none' : ''; });
      if (gizli) balon.classList.add('gizli');
      if (yeni === tur) {
        if (!gizli && !hop && (index >= 0 || soru) && balon.classList.contains('gizli')) balon.classList.remove('gizli');
        return;
      }
      if (!yeni) return;
      hedef?.classList.remove('hr-isaret');
      tur = yeni; adimlar = tur.adimlar; index = -1; hedef = null; hop = null; durdu = false; soru = false;
      balon.classList.add('gizli');
      Object.assign(pos, home());
      const acilan = tur;
      // İlk gelişte gezdirir; turu daha önce görmüş olana yalnızca yardım sorar.
      const ilk = !goruldu(tur.ad);
      setTimeout(() => {
        if (tur !== acilan || index >= 0 || soru) return;
        if (ilk) { if (!gizli) git(0); } else if (!sustu()) sor();
      }, ilk ? 1200 : 4000);
    }
    ekran();
    setInterval(ekran, 250);

    let last = performance.now();
    requestAnimationFrame(function frame(now) {
      const dt = Math.max(0.001, Math.min((now - last) / 1000, 0.033));
      last = now;
      if (!gizli) draw(step(dt));
      requestAnimationFrame(frame);
    });

    return { git, bitir, durum: () => ({ tur: tur?.ad, gizli, index, soru, x: Math.round(pos.x), y: Math.round(pos.y) }) };
  }

  const acik = (sec) => { const el = document.querySelector(sec); return !!el && el.getClientRects().length > 0; };

  const turlar = [
    {
      ad: 'tanitim',
      gorunur: () => acik('#pk-landing') && !document.getElementById('auth-modal').classList.contains('sheet-open'),
      adimlar: [
        { sec: '#auth-gate-brand-header .pk-display', baslik: 'Selam, ben Hamur!', metin: 'PrepKampüs, okulunun hazırlık muafiyet sınavına çalışman için. Gel, hızlıca gezdireyim.' },
        { sec: '#pk-yontem .pk-section-head', baslik: 'Yöntem', metin: 'Bugün ne çalışacağını düşünme: seviyeni ölç, günlük görevini bitir, sıradaki adım önüne gelsin.' },
        { sec: '.pk-t-path', baslik: 'Konu Yolu', metin: 'Kısa anlatım, örnek konuşma ve alıştırmalarla A1’den C2’ye ders ders ilerlersin.' },
        { sec: '.pk-t-exam', baslik: 'Okul denemesi', metin: 'Kendi okulunun bölümleri, soru sayısı ve süresiyle sınavın provasını yaparsın.' },
        { sec: '.pk-t-skill', baslik: 'Dinleme, konuşma, yazma', metin: 'Üç beceriyi de burada çalışır, otomatik geri bildirim alırsın.' },
        { sec: '.pk-t-vault', baslik: 'Hata Kasası', metin: 'Yanlış yaptığın sorular burada birikir, en zayıf konun görev olarak geri döner.' },
        { sec: '#pk-okulun .pk-school-card', baslik: 'Okulunu seç', metin: 'Okuluna tıkla; sınavının soru sayısını, süresini ve geçme puanını gör.' },
        { sec: '#pk-fiyat .pk-pricing', baslik: 'Fiyat', metin: 'Öğrenci belgenle kendi okulun ücretsiz. Başka bir okul eklemek tek seferlik ödeme.' },
        { sec: '.pk-final', baslik: 'Hadi başla!', metin: 'Ücretsiz hesabını aç. Ben sağ altta olacağım.' },
      ],
    },
    {
      ad: 'panel',
      gorunur: () => acik('#main-content-area') && !acik('#auth-modal'),
      adimlar: [
        { sec: '#top-nav [data-nav-tab="dashboard"], #mobile-bottom-nav [data-nav-tab="dashboard"]', baslik: 'Panel', metin: 'Ana ekranın: bugünkü görevlerin ve ilerlemen burada.' },
        { sec: '#top-nav [data-nav-tab="path"], #mobile-bottom-nav [data-nav-tab="path"]', baslik: 'Konu Yolu', metin: 'Dersleri sırayla bitir; yıldız ve XP topladıkça yeni konu açılır.' },
        { sec: '#top-nav [data-nav-group="exams mistakes"], #mobile-bottom-nav [data-nav-tab="exams"]', baslik: 'Sınavlar', metin: 'Okul denemeleri, Hata Kasası ve seviye tespiti burada.' },
        { sec: '#top-nav [data-nav-group="listening speaking writing"], #mobile-bottom-nav [data-nav-tab="listening"]', baslik: 'Beceriler', metin: 'Dinleme, konuşma, yazma ve okuma görevlerini buradan açarsın.' },
        { sec: '#top-nav [data-nav-tab="konusma"], #mobile-bottom-nav [data-nav-tab="konusma"]', baslik: 'Konuşma Pratiği', metin: 'Yapay zekâ ile karşılıklı İngilizce konuşursun.' },
        { sec: '#top-nav [data-nav-group="flashcards practice"], #mobile-bottom-nav [data-nav-tab="flashcards"]', baslik: 'Kelime', metin: 'Kelime kartlarıyla tekrar yapar, soru pratiği çözersin.' },
        { sec: '#top-nav [data-nav-tab="analytics"], #mobile-bottom-nav [data-nav-tab="analytics"]', baslik: 'Analiz', metin: 'Sınav geçmişini ve gelişimini buradan takip edersin.' },
        { sec: '#level-selector-pills', baslik: 'Çalışma kuru', metin: 'Hangi kurda çalışacağını buradan değiştirirsin.' },
      ],
    },
  ];

  window.pkHamur = baslat(turlar);
})();
