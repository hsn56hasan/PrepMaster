// PrepKampüs — 3B KONUŞAN ROBOT (three.js) v7.0
//
// TEK uygulama, iki platform: webde konuşma panelinde doğrudan bir <canvas>, mobilde aynı
// dosya bir WebView içinde (mobile/assets/robot/). Robotu iki kez yazmamak için ortak.
//
// TASARIM: ÇİZGİ FİLM KARAKTERİ ama İNSAN KAFATASI (v7). Tamamen soyut bir yüz
// (v5) oyuncak gibi duruyordu; tamamen gerçekçi yüz (v3) ise tedirgin ediciydi.
// v6'da küreye tümsekler ekleniyordu ve kafa yine yuvarlak kalıyordu; v7'de kafanın
// KENDİ geometrisi insan kafatası biçimine deforme ediliyor (bk. kafaBicimi).
// Yüz hatlarının yeri de elle değil, o yüzeyden hesaplanıyor (yuzeyNoktasi) ve
// insan oranlarına oturuyor: göz kafa boyunun %50'sinde, kaş %57, ağız %23.
// Çizgi film karakterlerinin yaptığı şey abartıdır:
//   - Kafa gövdeye göre büyük, kafatası geniş, çene küçük.
//   - Gözler ÇOK büyük (yüzün üçte biri) ve iki parıltılı; ifadenin tamamı gözde ve kaşta.
//   - Burun küçücük bir tümsek; ağız tek bir koyu şekil, konuşurken biçim değiştiriyor,
//     dudaklar ten tonunda ince bir kenar. Sade şekil gerçekçi parçalardan okunaklı.
//   - Yanaklarda hafif sıcak bir ton: plastik hissini kıran şey.
//
// HAREKET: yapaylığın asıl kaynağı biçim değil hareket; sabit hızlı sinüs robot gibi
// görünür. Buradaki hareketlerin hepsi yaylarla (spring) sürülüyor; hızlanma, yavaşlama
// ve hedefi hafif aşma var. Animasyonun temel ilkeleri:
//   - İkincil hareket: gövde kafayı gecikmeyle takip ediyor, kulaklar kafa dönünce sallanıyor.
//   - Sakkat (saccade): gerçek göz kaymaz, SIÇRAR ve bekler.
//   - Vurgu: konuşurken ağız hızla açıldığında kafa hafif baş sallıyor.
//   - Mimik: kaşlar dinlerken kalkıyor, düşünürken çatılıyor; ağız köşeleri gülümsüyor.
//   - Nefes: gövde ve omuzlar yavaşça inip kalkıyor; robot hiçbir zaman tamamen donmuyor.
// Zamanlamalarda Math.random YOK: birbirine bölünmeyen frekanslı sinüslerden gürültü
// üretiliyor, böylece düzensiz görünüyor ama her açılışta aynı.
//
// Hepsi kodla kuruluyor: dışarıdan model dosyası YOK, APK büyümüyor, internet gerekmiyor.
//
// AĞIZ: tek koyu şekil + alt kenar; ölçüsü her 70 ms'de söylenen kelimenin ünlüsüne göre
// değişiyor (viseme eşlemesi speaking_chat.js ve mobil tarafta aynı tabloyu kullanıyor).
// speechSynthesis / flutter_tts ses dalgasını dışa vermediği için gerçek genlikle sürmek
// mümkün değil; kelime sınırı + ünlü eşlemesi elimizdeki en yakın şey.
//
// KULLANIM:
//   const robot = PKRobot.kur(canvasElementi);   // tek kez
//   robot.hal("konusuyor" | "dinliyor" | "dusunuyor" | "bos");
//   robot.vizem("a");                             // ağız şekli
//   robot.olcuAyarla(genislik, yukseklik);        // kap boyu değişince
//   robot.dur();                                  // ekran kapanınca (animasyon döngüsünü bırakır)

(function (global) {
  "use strict";

  // [genişlik, yükseklik] çarpanları. speaking_chat.js'teki KC_VIZEM ile AYNI tablo:
  // biri değişirse diğeri de değişmeli, yoksa web ve mobil farklı ağız yapar.
  // (backend/test_quick_fixes.py bu üç tablonun ayrışmasını tutuyor.)
  const VIZEM = {
    a: [1.00, 1.00], e: [0.95, 0.72], i: [1.00, 0.34], "ı": [1.00, 0.34],
    o: [0.62, 0.95], u: [0.55, 0.85], "ö": [0.62, 0.80], "ü": [0.55, 0.70],
    _: [0.80, 0.10],
  };

  const RENK = {
    kabuk: 0xF5F3EF,      // hafif sıcak beyaz
    kabukGolge: 0xE0DDD7,
    mekanik: 0x2A313B,
    metal: 0x9AA3B0,
    isik: 0x3BBDF5,       // göğüs ve kulak ışığı
    iris: 0x1E6FA8,       // koyu mavi iris: içinde parlak halka var
    irisIc: 0x53C8F7,
    agiz: 0x1C0C11,       // ağız boşluğu
    yanak: 0xF0C8BC,      // yanaktaki sıcak ton
    zeminUst: 0x2C6FB8,
    zeminAlt: 0x12294E,
  };

  /// Düzensiz ama tekrar eden gürültü: birbirine bölünmeyen frekanslı üç sinüs.
  /// Math.random yerine bu kullanılıyor, böylece hareket her açılışta aynı.
  function gurultu(t, tohum) {
    return 0.5 * Math.sin(t * 0.73 + tohum * 1.7)
      + 0.3 * Math.sin(t * 1.31 + tohum * 4.1)
      + 0.2 * Math.sin(t * 2.17 + tohum * 7.3);
  }

  /// Tek boyutlu yay: hedefe hızlanarak gidiyor, hafif aşıp yerine oturuyor.
  function Yay(baslangic, sertlik, sonum) {
    this.d = baslangic;
    this.h = 0;
    this.sertlik = sertlik;
    this.sonum = sonum;
  }
  Yay.prototype.sur = function (hedef, dt) {
    // Küçük adımlara bölünüyor: büyük dt'de yay patlıyor (sayısal kararlılık).
    let kalan = dt;
    while (kalan > 0) {
      const adim = Math.min(kalan, 1 / 120);
      this.h += ((hedef - this.d) * this.sertlik - this.h * this.sonum) * adim;
      this.d += this.h * adim;
      kalan -= adim;
    }
    return this.d;
  };
  Yay.prototype.it = function (miktar) { this.h += miktar; };

  /// Kod içinde üretilen çevre haritası: dosya indirmeden kabuğa yansıma kazandırıyor.
  function cevreHaritasi(THREE, olusturucu) {
    const g = 64, y = 32;
    const veri = new Uint8Array(g * y * 4);
    for (let j = 0; j < y; j++) {
      const v = j / (y - 1);
      for (let i = 0; i < g; i++) {
        const u = i / (g - 1);
        const ust = Math.max(0, 1 - v * 1.7);
        let r = 52 + 150 * ust, ye = 64 + 160 * ust, m = 88 + 178 * ust;
        let d = Math.abs(u - 0.25);
        d = Math.min(d, 1 - d);
        const leke = Math.exp(-(d * d) / 0.008) * Math.exp(-((v - 0.32) * (v - 0.32)) / 0.04);
        r += 200 * leke; ye += 198 * leke; m += 190 * leke;
        const k = (j * g + i) * 4;
        veri[k] = Math.min(255, r);
        veri[k + 1] = Math.min(255, ye);
        veri[k + 2] = Math.min(255, m);
        veri[k + 3] = 255;
      }
    }
    try {
      const dok = new THREE.DataTexture(veri, g, y, THREE.RGBAFormat);
      dok.mapping = THREE.EquirectangularReflectionMapping;
      if (THREE.sRGBEncoding !== undefined) dok.encoding = THREE.sRGBEncoding;
      dok.needsUpdate = true;
      const pmrem = new THREE.PMREMGenerator(olusturucu);
      const hedef = pmrem.fromEquirectangular(dok);
      pmrem.dispose();
      dok.dispose();
      return hedef.texture;
    } catch (_) {
      return null;  // PMREM yoksa sahne yalnız ışıklarla çalışır, çökmez
    }
  }

  // ---------------------------------------------------------------------------
  // İNSAN KAFASI BİÇİMİ
  //
  // Küreye tümsek eklemek kafayı insan kafasına benzetmiyor: Eklenen parça
  // yüzeyde dikiş izi gibi duruyor, kafa da hala top kalıyor. Bu yüzden kafanın
  // KENDİ geometrisi şekillendiriliyor: Birim kürenin her köşesi, yönüne bakan
  // bir biçim işlevinden geçiyor. Çene aşağı doğru daralıyor, yüzün önü yassı bir
  // düzlem oluyor, göz çukurları gerçekten oyuluyor; kaş kemeri, elmacık ve çene
  // ucu yüzeyin kendi hacmi oluyor. Ekleme parça yok, dolayısıyla dikiş izi de yok.
  //
  // Aynı işlev yüz hatlarını yerleştirmek için de kullanılıyor (yuzeyNoktasi):
  // Göz, kaş, burun, ağız ve kulaklar deforme yüzeyin ÜSTÜNDE duruyor. Daha önce
  // kaybolan parçaların hepsi kafanın içinde kalmıştı; artık yer hesapla geliyor.
  // ---------------------------------------------------------------------------

  // Yumuşak tümsek: Merkezde 1, r'de 0, iki uçta da eğimi sıfır. Kosinüs yerine
  // düz bir düşüş kullanılsa tümseğin kenarında halka biçiminde bir kırık çıkardı.
  function tepe(d, r) {
    if (d >= r) return 0;
    return 0.5 * (1 + Math.cos(Math.PI * (d / r)));
  }

  // En/boy oranı: İnsanda ~0.65, burada 0.79 (çizgi filmde kafa biraz geniş olur).
  // Küre olduğu gibi bırakılınca bu oran 0.93'e çıkıyor ve kafa top gibi duruyor.
  const KAFA_OLCEK = [0.80, 1.0, 0.90];

  function kafaBicimi(x, y, z) {
    let nx = x, ny = y, nz = z;
    const on = Math.max(0, z);            // yalnız yüz tarafına uygulanan etkiler

    // 1) En (yandan yana) ve derinlik (ön-arka) AYRI profiller: İnsan çenesi
    //    kafatasından çok daha sığ ama neredeyse onun kadar geniş. Tek profille
    //    daraltılınca kafa yumurtaya, yüz de koniye dönüyor.
    nx *= ny >= 0 ? 1 - 0.11 * ny * ny : 1 - 0.26 * Math.pow(-ny, 2.2);
    nz *= ny >= 0 ? 1 - 0.07 * ny * ny : 1 - 0.34 * Math.pow(-ny, 2.0);

    // 2) Yüzün önü yassı bir düzlem, yanlar geriye kıvrılıyor; arka kafa geriye çıkıyor.
    if (nz > 0) nz *= 0.94 - 0.20 * x * x;
    else nz *= 1.06;

    // 3) Alın: Kaşın üstünde dikeye yakın yükseliyor, kubbe gibi öne taşmıyor.
    nz -= 0.085 * tepe(Math.hypot(x * 0.8, y - 0.59), 0.55) * on;

    // 4) Göz çukurları: Gerçek oyuk. Gözler yüzeye yapıştırılmış top değil,
    //    çukurun içinde duran küre oluyor; bakışın derinliği buradan geliyor.
    nz -= 0.160 * tepe(Math.hypot((Math.abs(x) - 0.40) * 0.95, (y + 0.02) * 1.05), 0.42) * on;

    // 5) Kaş kemeri: Çukurun üst kenarı.
    nz += 0.065 * tepe(Math.hypot((Math.abs(x) - 0.36) * 0.9, (y - 0.12) * 1.5), 0.42) * on;

    // 6) Elmacık kemiği: Öne ve yana.
    const elmacik = tepe(Math.hypot((Math.abs(x) - 0.50) * 0.9, (y + 0.38) * 1.25), 0.45) * on;
    nz += 0.060 * elmacik;
    nx += Math.sign(x) * 0.050 * elmacik;

    // 7) Çene ucu: Öne ve aşağı; yüzün alt hattı yuvarlak toptan çıkıyor.
    const cene = tepe(Math.hypot(x * 1.2, (y + 0.80) * 0.9), 0.55);
    nz += 0.120 * cene * on;
    ny -= 0.090 * cene;

    // 7b) Çene ucunun eni: İnsanda çene sivri bir uç değil, parmak genişliğinde
    //     düz bir taban. Kürenin alt kutbu olduğu gibi bırakılırsa koni ucu çıkıyor.
    nx += Math.sign(x) * 0.06 *
      tepe(Math.hypot(Math.abs(x) - 0.22, (y + 0.82) * 0.75), 0.42) * Math.max(0, z + 0.3);
    // 7c) Çene altı düzleşiyor: Kürenin sivri alt ucu yukarı alınıyor.
    ny += 0.08 * tepe(Math.hypot(x * 1.3, (z + 0.1) * 0.9), 0.95) * Math.max(0, -y - 0.55);

    // 8) Çene köşesi (gonion): Kulak altında genişleme; yumurta hattını kırıyor.
    nx += Math.sign(x) * 0.055 *
      tepe(Math.hypot(Math.abs(x) - 0.58, (y + 0.42) * 1.15), 0.38);

    // 9) Şakak: Kaşın yanında hafif içeri; kafatasının kendi daralması.
    nx -= Math.sign(x) * 0.050 *
      tepe(Math.hypot((Math.abs(x) - 0.88) * 0.9, (y - 0.33) * 1.1), 0.40);

    return [nx * KAFA_OLCEK[0], ny * KAFA_OLCEK[1], nz * KAFA_OLCEK[2]];
  }

  // Kafa ağı: Yüksek çözünürlüklü küre, her köşesi kafaBicimi'nden geçiyor.
  // Normaller yeniden hesaplanıyor; yoksa ışık eski kürenin biçiminden kırılıyor.
  function kafaGeometrisi(THREE, kalinlik, thetaStart, thetaLength) {
    const g = new THREE.SphereGeometry(1, 96, 72, 0, Math.PI * 2,
      thetaStart || 0, thetaLength === undefined ? Math.PI : thetaLength);
    const p = g.attributes.position;
    const k = kalinlik || 1;
    for (let i = 0; i < p.count; i++) {
      const b = kafaBicimi(p.getX(i), p.getY(i), p.getZ(i));
      p.setXYZ(i, b[0] * k, b[1] * k, b[2] * k);
    }
    p.needsUpdate = true;
    g.computeVertexNormals();
    return g;
  }

  // Verilen yöndeki yüzey noktası: Yüz hatları elle değil hesapla yerleşiyor.
  function yuzeyNoktasi(THREE, x, y, z) {
    const u = Math.sqrt(x * x + y * y + z * z) || 1;
    const b = kafaBicimi(x / u, y / u, z / u);
    return new THREE.Vector3(b[0], b[1], b[2]);
  }

  function kur(canvas, secenekler) {
    if (!global.THREE) {
      return null; // three.js yüklenmedi: çağıran 2B yedeğe düşer
    }
    const THREE = global.THREE;
    const ayar = secenekler || {};
    const zeminVar = ayar.zemin !== false;

    const sahne = new THREE.Scene();
    const kamera = new THREE.PerspectiveCamera(32, 1, 0.1, 100);
    kamera.position.set(0, 0.15, 5.8);
    kamera.lookAt(0, 0.3, 0);

    let olusturucu;
    try {
      olusturucu = new THREE.WebGLRenderer({
        canvas: canvas, antialias: true, alpha: true,
      });
    } catch (_) {
      return null; // WebGL yok (eski cihaz, kapalı donanım hızlandırma)
    }
    olusturucu.setPixelRatio(Math.min(global.devicePixelRatio || 1, 2));
    if (THREE.sRGBEncoding !== undefined) olusturucu.outputEncoding = THREE.sRGBEncoding;
    if (THREE.ACESFilmicToneMapping !== undefined) {
      olusturucu.toneMapping = THREE.ACESFilmicToneMapping;
      olusturucu.toneMappingExposure = 1.0;
    }
    olusturucu.shadowMap.enabled = true;
    olusturucu.shadowMap.type = THREE.PCFSoftShadowMap;

    sahne.environment = cevreHaritasi(THREE, olusturucu);

    // --- ışıklar: çizgi film aydınlatması (yumuşak anahtar + sıcak sekme + mavi kenar) ---
    sahne.add(new THREE.AmbientLight(0xffffff, 0.3));
    const anaIsik = new THREE.DirectionalLight(0xFFF6EC, 1.3);
    anaIsik.position.set(2.2, 3.4, 4.2);
    anaIsik.castShadow = true;
    // Telefonda bedava değil: küçük tuvalde gölge haritası da küçük olsun.
    const golgeOlcu = (ayar.genislik || canvas.clientWidth || 400) < 520 ? 512 : 1024;
    anaIsik.shadow.mapSize.set(golgeOlcu, golgeOlcu);
    anaIsik.shadow.camera.left = -3;
    anaIsik.shadow.camera.right = 3;
    anaIsik.shadow.camera.top = 3;
    anaIsik.shadow.camera.bottom = -3;
    anaIsik.shadow.camera.near = 0.5;
    anaIsik.shadow.camera.far = 14;
    anaIsik.shadow.bias = -0.0012;
    anaIsik.shadow.normalBias = 0.02;
    anaIsik.shadow.radius = 4;
    sahne.add(anaIsik);
    const dolgu = new THREE.DirectionalLight(0xCBDFF7, 0.45);
    dolgu.position.set(-3.6, 0.6, 2.4);
    sahne.add(dolgu);
    const sekme = new THREE.DirectionalLight(0xFFD9B0, 0.28);
    sekme.position.set(0.4, -2.4, 2.2);
    sahne.add(sekme);
    const kenar = new THREE.DirectionalLight(0x7FCBFF, 1.0);
    kenar.position.set(-1.6, 2.0, -3.4);
    sahne.add(kenar);

    // --- malzemeler ---
    const kabukMlz = new THREE.MeshPhysicalMaterial({
      color: RENK.kabuk, roughness: 0.42, metalness: 0.02,
      clearcoat: 0.35, clearcoatRoughness: 0.32, envMapIntensity: 0.5,
    });
    const kabukGolgeMlz = new THREE.MeshPhysicalMaterial({
      color: RENK.kabukGolge, roughness: 0.46, metalness: 0.03,
      clearcoat: 0.25, envMapIntensity: 0.45,
    });
    const mekanikMlz = new THREE.MeshStandardMaterial({
      color: RENK.mekanik, roughness: 0.42, metalness: 0.7, envMapIntensity: 0.9,
    });
    const metalMlz = new THREE.MeshStandardMaterial({
      color: RENK.metal, roughness: 0.3, metalness: 0.9, envMapIntensity: 1.0,
    });
    const isikMlz = new THREE.MeshStandardMaterial({
      color: RENK.isik, emissive: RENK.isik, emissiveIntensity: 1.2, roughness: 0.25,
    });
    const agizMlz = new THREE.MeshStandardMaterial({
      color: RENK.agiz, roughness: 0.9, metalness: 0.05,
    });
    const gozAkiMlz = new THREE.MeshPhysicalMaterial({
      color: 0xFBFCFE, roughness: 0.1, metalness: 0.0, clearcoat: 1.0, clearcoatRoughness: 0.04,
    });
    const irisMlz = new THREE.MeshStandardMaterial({
      color: RENK.iris, roughness: 0.18, metalness: 0.3, envMapIntensity: 0.8,
    });
    const irisIcMlz = new THREE.MeshStandardMaterial({
      color: RENK.irisIc, emissive: RENK.irisIc, emissiveIntensity: 0.4, roughness: 0.2,
    });
    const bebekMlz = new THREE.MeshStandardMaterial({ color: 0x05090F, roughness: 0.1 });
    // Dudak tene çok yakın: belirgin bir renk verilince iki açık çubuk gibi
    // duruyor ve ağız takım dişe benziyor. Görünen şey ağızın kendi biçimi olmalı.
    const dudakMlz = new THREE.MeshPhysicalMaterial({
      color: 0xEBD2CA, roughness: 0.72, metalness: 0.0, clearcoat: 0.08,
    });
    const pariltiMlz = new THREE.MeshBasicMaterial({ color: 0xffffff });
    const kasMlz = new THREE.MeshStandardMaterial({
      color: 0x8C98A8, roughness: 0.5, metalness: 0.25,
    });
    // Yanak tonu: saydam ve yumuşak, plastik hissini kıran ayrıntı.
    const yanakMlz = new THREE.MeshBasicMaterial({
      color: RENK.yanak, transparent: true, opacity: 0.4, depthWrite: false,
    });

    // --- arka plan: dikey degrade + köşe karartması ---
    let zemin = null;
    if (zeminVar) {
      const g = new THREE.PlaneGeometry(1, 1, 12, 12);
      const konum = g.attributes.position;
      const renkler = new Float32Array(konum.count * 3);
      const ust = new THREE.Color(RENK.zeminUst);
      const alt = new THREE.Color(RENK.zeminAlt);
      const gecici = new THREE.Color();
      for (let i = 0; i < konum.count; i++) {
        const x = konum.getX(i);
        const yy = konum.getY(i);
        gecici.copy(alt).lerp(ust, 0.5 + yy * 0.9);
        const uzaklik = Math.min(1, Math.sqrt(x * x + yy * yy) / 0.72);
        gecici.multiplyScalar(1 - 0.45 * uzaklik * uzaklik);
        renkler[i * 3] = gecici.r;
        renkler[i * 3 + 1] = gecici.g;
        renkler[i * 3 + 2] = gecici.b;
      }
      g.setAttribute("color", new THREE.BufferAttribute(renkler, 3));
      zemin = new THREE.Mesh(g, new THREE.MeshBasicMaterial({
        vertexColors: true, depthWrite: false, toneMapped: false,
      }));
      zemin.position.set(0, 0.3, -4.5);
      sahne.add(zemin);
    }

    const kok = new THREE.Group();       // gövde: kafayı gecikmeyle takip ediyor
    sahne.add(kok);
    const kafa = new THREE.Group();
    kafa.position.y = 0.62;
    kafa.scale.setScalar(1.18);          // ABARTI: kafa gövdeye göre büyük
    kok.add(kafa);

    // --- kafa: Tek parça, insan kafatası biçimine deforme geometri ---
    // Biçimin kendisi kafaBicimi()'nde; buraya yalnız asılması kalıyor. Eskiden
    // küre vardı, üstüne de tümsekler ekleniyordu: Tümsekler yüzeyde daire izi
    // bırakıyordu ve kafa yine yuvarlak kalıyordu.
    const kafatasi = new THREE.Mesh(kafaGeometrisi(THREE), kabukMlz);
    kafa.add(kafatasi);
    // Tepede ayrı bir kabuk katmanı YOK: İki katman arasındaki kenar, ışığa göre
    // kafanın etrafında bir çizgi gibi okunuyordu.

    // --- GÖZLER: yüzün üçte biri. İfadenin tamamı burada. ---
    const GOZ_R = 0.20;
    // Göz, çukurun DİBİNE oturuyor: Yeri kafa yüzeyinden hesaplanıyor, elle
    // yazılmıyor. Daha önce elle yazılan z değerleri kafanın içinde kalıyordu ve
    // gözler görünmüyordu; çukur oyulduğu için artık hesaplamak zorunlu.
    const gozYon = new THREE.Vector3(0.40, -0.02, 0.92).normalize();
    const gozYer = yuzeyNoktasi(THREE, gozYon.x, gozYon.y, gozYon.z)
      .addScaledVector(gozYon, -GOZ_R * 0.55);
    const gozler = [];
    for (const yon of [-1, 1]) {
      const gozKok = new THREE.Group();
      gozKok.position.set(yon * gozYer.x, gozYer.y, gozYer.z);
      kafa.add(gozKok);

      const kure = new THREE.Mesh(new THREE.SphereGeometry(GOZ_R, 44, 32), gozAkiMlz);
      gozKok.add(kure);

      const bakis = new THREE.Group();
      gozKok.add(bakis);
      // İki katlı iris: koyu dış, parlak iç halka. Tek renk iris düz duruyor.
      const iris = new THREE.Mesh(
        new THREE.SphereGeometry(GOZ_R * 1.004, 36, 24, 0, Math.PI * 2, 0, 0.68), irisMlz);
      iris.rotation.x = Math.PI / 2;
      bakis.add(iris);
      const irisIc = new THREE.Mesh(
        new THREE.SphereGeometry(GOZ_R * 1.008, 32, 22, 0, Math.PI * 2, 0, 0.5), irisIcMlz);
      irisIc.rotation.x = Math.PI / 2;
      bakis.add(irisIc);
      const bebek = new THREE.Mesh(
        new THREE.SphereGeometry(GOZ_R * 1.012, 28, 18, 0, Math.PI * 2, 0, 0.3), bebekMlz);
      bebek.rotation.x = Math.PI / 2;
      bakis.add(bebek);
      // İki parıltı: çizgi film gözünün imzası.
      const buyukParilti = new THREE.Group();
      buyukParilti.rotation.set(-0.5, 0.52, 0);
      const bp = new THREE.Mesh(
        new THREE.SphereGeometry(GOZ_R * 1.016, 18, 14, 0, Math.PI * 2, 0, 0.17), pariltiMlz);
      bp.rotation.x = Math.PI / 2;
      buyukParilti.add(bp);
      bakis.add(buyukParilti);
      const kucukParilti = new THREE.Group();
      kucukParilti.rotation.set(0.55, -0.6, 0);
      const kp = new THREE.Mesh(
        new THREE.SphereGeometry(GOZ_R * 1.016, 14, 10, 0, Math.PI * 2, 0, 0.1), pariltiMlz);
      kp.rotation.x = Math.PI / 2;
      kucukParilti.add(kp);
      bakis.add(kucukParilti);

      const ustKapak = new THREE.Mesh(
        new THREE.SphereGeometry(GOZ_R * 1.06, 36, 24, 0, Math.PI * 2, 0, Math.PI * 0.5), kabukMlz);
      ustKapak.rotation.x = -1.08;
      gozKok.add(ustKapak);
      const altKapak = new THREE.Mesh(
        new THREE.SphereGeometry(GOZ_R * 1.06, 36, 24, 0, Math.PI * 2, Math.PI * 0.66, Math.PI * 0.34),
        kabukMlz);
      altKapak.rotation.x = 0.80;
      gozKok.add(altKapak);

      // Kapak kıvrımı: üst kapağın üstündeki ince hat, göze insan ifadesi veriyor.
      const kivrim = new THREE.Mesh(
        new THREE.TorusGeometry(GOZ_R * 0.95, 0.012, 8, 28, Math.PI * 0.8), kabukGolgeMlz);
      kivrim.rotation.z = Math.PI * 0.1;
      kivrim.position.z = GOZ_R * 0.42;
      gozKok.add(kivrim);

      gozler.push({ kok: gozKok, bakis: bakis, ustKapak: ustKapak, altKapak: altKapak });
    }

    // --- kaşlar: kalın ve okunaklı; ifade gözden sonra buradan geliyor ---
    // Kaş, düz bir çubuk değil, kafa yüzeyinin noktalarından geçen bir eğri:
    // Kafa artık küre olmadığı için düz çubuğun uçları yüzeyden ayrılıyor ve kaş
    // havada duruyormuş gibi görünüyordu.
    const kasYolu = [];
    for (let i = 0; i < 5; i++) {
      const t = i / 4;                                  // iç köşeden dış köşeye
      kasYolu.push(yuzeyNoktasi(THREE,
        0.18 + t * 0.34, 0.16 - t * 0.05, 0.96 - t * 0.38).multiplyScalar(1.006));
    }
    const kasMerkez = kasYolu[2];
    const kaslar = [];
    for (const x of [-1, 1]) {
      const kasKok = new THREE.Group();
      kasKok.position.set(x * kasMerkez.x, kasMerkez.y, kasMerkez.z);
      // Noktalardan geçen tek bir tüp: Ayrı ayrı küçük küreler tırtıl gibi
      // görünüyordu, düz bir çubuğun uçları da yüzeyden kalkıyordu.
      const egri = new THREE.CatmullRomCurve3(kasYolu.map((p) => new THREE.Vector3(
        x * (p.x - kasMerkez.x), p.y - kasMerkez.y, p.z - kasMerkez.z)));
      const kas = new THREE.Mesh(new THREE.TubeGeometry(egri, 28, 0.05, 12, false), kasMlz);
      kas.scale.set(1, 0.62, 0.6);
      kasKok.add(kas);
      kafa.add(kasKok);
      kaslar.push({ kok: kasKok, ic: x < 0 ? -1 : 1, tabanY: kasMerkez.y });
    }

    // --- burun: köprü + yuvarlak uç + kanatlar; küçük ve yumuşak, insan burnu gibi ---
    // Burun bir KÖK'e asılıyor, kök de yüz düzleminin üzerine: Yüz yassılaştığı
    // için elle yazılan z değerleri artık yüzeyin içinde kalırdı.
    const burunYer = yuzeyNoktasi(THREE, 0, -0.20, 1);
    const burunKok = new THREE.Group();
    burunKok.position.set(0, burunYer.y, burunYer.z - 0.03);
    kafa.add(burunKok);
    // Köprü büyük ölçüde yüzün İÇİNDE: Dışarıda bırakılınca bıçak gibi bir sırt
    // çıkıyor. Görünen kısım yalnızca yumuşak bir kabarma.
    const burunKopru = new THREE.Mesh(new THREE.CapsuleGeometry(0.052, 0.17, 8, 14), kabukMlz);
    burunKopru.position.set(0, 0.085, -0.028);
    burunKopru.rotation.x = -0.22;
    burunKok.add(burunKopru);
    const burunUcu = new THREE.Mesh(new THREE.SphereGeometry(0.088, 24, 18), kabukMlz);
    burunUcu.scale.set(1.0, 0.8, 0.86);
    burunUcu.position.set(0, -0.075, 0.016);
    burunKok.add(burunUcu);
    for (const x of [-1, 1]) {
      const kanat = new THREE.Mesh(new THREE.SphereGeometry(0.052, 18, 14), kabukMlz);
      kanat.scale.set(0.95, 0.75, 0.8);
      kanat.position.set(x * 0.074, -0.094, -0.034);
      burunKok.add(kanat);
      const delik = new THREE.Mesh(new THREE.SphereGeometry(0.013, 12, 10), bebekMlz);
      delik.scale.set(1, 0.6, 0.6);
      delik.position.set(x * 0.042, -0.122, 0.012);
      burunKok.add(delik);
    }

    // --- yanaklar: yumuşak sıcak ton ---
    for (const x of [-1, 1]) {
      // Leke yüzeye TEĞET duruyor (lookAt): yalnız y ekseninde döndürülünce
      // kenarı kafanın içine giriyor ve yanakta çizik gibi bir hilal çıkıyordu.
      const yanak = new THREE.Mesh(new THREE.CircleGeometry(0.17, 24), yanakMlz);
      const yy = yuzeyNoktasi(THREE, 0.56, -0.42, 0.76).multiplyScalar(1.015);
      yanak.position.set(x * yy.x, yy.y, yy.z);
      yanak.lookAt(yanak.position.clone().multiplyScalar(2));
      kafa.add(yanak);
    }

    // --- AĞIZ: koyu boşluk + iki dudak. Dudak rengi ten tonuna yakın: ruj gibi pembe
    // olunca yüz maskeye dönüyor, hiç dudak olmayınca da ağız bir delik gibi duruyor. ---
    const agizYer = yuzeyNoktasi(THREE, 0, -0.60, 1);
    const agizKok = new THREE.Group();
    agizKok.position.set(0, agizYer.y, agizYer.z + 0.01);
    kafa.add(agizKok);
    const agiz = new THREE.Mesh(new THREE.SphereGeometry(0.30, 32, 24), agizMlz);
    agiz.scale.set(1.0, 0.22, 0.35);
    // Koyu ağız boşluğu dudakların ARKASINDA kalmalı; önde kalınca kapalı ağız
    // bile açık bir yarık gibi görünüyordu.
    agiz.position.z = -0.105;
    agizKok.add(agiz);
    const ustDudak = new THREE.Mesh(new THREE.CapsuleGeometry(0.021, 0.306, 8, 14), dudakMlz);
    ustDudak.rotation.z = Math.PI / 2;
    ustDudak.position.set(0, 0.022, 0.014);
    agizKok.add(ustDudak);
    const altDudak = new THREE.Mesh(new THREE.CapsuleGeometry(0.025, 0.298, 8, 14), dudakMlz);
    altDudak.rotation.z = Math.PI / 2;
    altDudak.position.set(0, -0.026, 0.014);
    agizKok.add(altDudak);
    // Köşeler: gülümseme bunlarla oluyor.
    const koseler = [];
    for (const x of [-0.19, 0.19]) {
      const kose = new THREE.Mesh(new THREE.SphereGeometry(0.016, 16, 12), dudakMlz);
      kose.scale.set(0.8, 0.7, 0.6);
      kose.position.set(x, 0, 0.004);
      agizKok.add(kose);
      koseler.push(kose);
    }

    // --- KULAKLAR: kulaklık kapağı; kafa dönünce hafif sallanıyorlar ---
    const kulaklar = [];
    for (const x of [-1, 1]) {
      const kulak = new THREE.Group();
      const ky = yuzeyNoktasi(THREE, 1, -0.05, -0.02);
      kulak.position.set(x * (ky.x - 0.03), ky.y, ky.z);
      const kenarlik = new THREE.Mesh(new THREE.CylinderGeometry(0.23, 0.25, 0.12, 32), kabukMlz);
      kenarlik.rotation.z = Math.PI / 2;
      kulak.add(kenarlik);
      const ic = new THREE.Mesh(new THREE.CylinderGeometry(0.17, 0.185, 0.14, 32), mekanikMlz);
      ic.rotation.z = Math.PI / 2;
      ic.position.x = x * 0.06;
      kulak.add(ic);
      const halkaIsik = new THREE.Mesh(new THREE.TorusGeometry(0.163, 0.015, 10, 36), isikMlz);
      halkaIsik.rotation.y = Math.PI / 2;
      halkaIsik.position.x = x * 0.13;
      kulak.add(halkaIsik);
      const gobek = new THREE.Mesh(new THREE.SphereGeometry(0.072, 20, 14), metalMlz);
      gobek.position.x = x * 0.14;
      kulak.add(gobek);
      kafa.add(kulak);
      kulaklar.push(kulak);
    }

    // --- boyun: kısa; büyük kafanın altında uzun boyun tuhaf duruyor ---
    const boyun = new THREE.Mesh(new THREE.CylinderGeometry(0.26, 0.32, 0.3, 28), mekanikMlz);
    boyun.position.set(0, -0.62, 0);
    kok.add(boyun);
    const bilezik = new THREE.Mesh(new THREE.TorusGeometry(0.28, 0.025, 8, 28), metalMlz);
    bilezik.rotation.x = Math.PI / 2;
    bilezik.position.y = -0.6;
    kok.add(bilezik);

    // --- omuz ve göğüs: yuvarlak ve tombul ---
    const govde = new THREE.Mesh(new THREE.SphereGeometry(1, 48, 32,
      0, Math.PI * 2, 0, Math.PI * 0.5), kabukMlz);
    govde.scale.set(1.12, 0.78, 0.66);
    govde.position.y = -1.42;
    kok.add(govde);
    const yaka = new THREE.Mesh(new THREE.SphereGeometry(0.46, 32, 20,
      0, Math.PI * 2, 0, Math.PI * 0.5), mekanikMlz);
    yaka.scale.set(1.0, 0.5, 0.85);
    yaka.position.y = -0.88;
    kok.add(yaka);
    const gogusPlaka = new THREE.Mesh(new THREE.SphereGeometry(0.4, 32, 24), mekanikMlz);
    gogusPlaka.scale.set(0.85, 0.7, 0.36);
    gogusPlaka.position.set(0, -1.26, 0.46);
    kok.add(gogusPlaka);
    const omuzlar = [];
    for (const x of [-1, 1]) {
      const omuz = new THREE.Mesh(new THREE.SphereGeometry(0.5, 32, 24), kabukMlz);
      omuz.scale.set(1.0, 0.8, 0.9);
      omuz.position.set(x * 1.0, -1.44, 0);
      kok.add(omuz);
      omuzlar.push(omuz);
      const omuzKapak = new THREE.Mesh(new THREE.SphereGeometry(0.515, 32, 20,
        0, Math.PI * 2, 0, Math.PI * 0.4), kabukGolgeMlz);
      omuzKapak.scale.set(1.0, 0.8, 0.9);
      omuzKapak.position.set(x * 1.0, -1.44, 0);
      kok.add(omuzKapak);
      omuzlar.push(omuzKapak);
    }
    const gogusIsik = new THREE.Mesh(new THREE.SphereGeometry(0.13, 24, 18), isikMlz);
    gogusIsik.position.set(0, -1.26, 0.6);
    kok.add(gogusIsik);
    const gogusHalka = new THREE.Mesh(new THREE.TorusGeometry(0.21, 0.014, 10, 36), isikMlz);
    gogusHalka.position.set(0, -1.26, 0.57);
    kok.add(gogusHalka);
    const gogusLamba = new THREE.PointLight(RENK.isik, 0.5, 3.2);
    gogusLamba.position.set(0, -1.15, 1.0);
    kok.add(gogusLamba);

    const halka = new THREE.Mesh(
      new THREE.RingGeometry(1.5, 1.57, 64),
      new THREE.MeshBasicMaterial({
        color: RENK.isik, transparent: true, opacity: 0, side: THREE.DoubleSide,
      }));
    halka.position.set(0, 0.45, -1.2);
    kok.add(halka);

    kok.traverse(function (n) {
      if (!n.isMesh) return;
      if (n.material === isikMlz || n.material === halka.material
        || n.material === yanakMlz) return;
      n.castShadow = true;
      n.receiveShadow = true;
    });

    // ---------------- hareket ----------------
    const y = {
      kafaYaw: new Yay(0, 42, 9),
      kafaPitch: new Yay(0, 46, 9),
      kafaRoll: new Yay(0, 38, 8),
      govdeYaw: new Yay(0, 16, 7),
      bakisX: new Yay(0, 320, 26),      // sakkat: çok sert yay = sıçrama
      bakisY: new Yay(0, 320, 26),
      kapak: new Yay(-1.08, 150, 18),
      kasY: new Yay(0, 60, 11),
      kasAci: new Yay(0, 60, 11),
      agizAcik: new Yay(0.1, 120, 15),
      gulumse: new Yay(0.4, 25, 9),
    };

    const durum = {
      hal: "bos",
      hedefVizem: "_",
      suanVizem: [0.80, 0.10],
      oncekiAcik: 0.1,
      calisiyor: true,
      t: 0,
      bakisHedef: [0, 0],
      sonrakiBakis: 1.4,
      kirpmaBitis: -1,
      sonrakiKirpma: 2.2,
      ciftKirpma: false,
      sonrakiBasSallama: 3.0,
    };

    function vizem(v) {
      durum.hedefVizem = VIZEM[v] ? v : "_";
    }

    function hal(h) {
      const yeni = h || "bos";
      if (yeni !== durum.hal) {
        y.kafaPitch.it(yeni === "dinliyor" ? 0.9 : -0.6);
        durum.sonrakiBakis = 0.15;
        durum.sonrakiKirpma = Math.min(durum.sonrakiKirpma, 0.5);
      }
      durum.hal = yeni;
      if (durum.hal !== "konusuyor") vizem("_");
    }

    function olcuAyarla(g, yk) {
      const genislik = Math.max(1, g || canvas.clientWidth || 200);
      const yukseklik = Math.max(1, yk || canvas.clientHeight || 200);
      kamera.aspect = genislik / yukseklik;
      kamera.updateProjectionMatrix();
      olusturucu.setSize(genislik, yukseklik, false);
      if (zemin) {
        const uzaklik = kamera.position.z - zemin.position.z;
        const h = 2 * Math.tan((kamera.fov * Math.PI) / 360) * uzaklik;
        zemin.scale.set(h * kamera.aspect * 1.3, h * 1.3, 1);
      }
    }

    const saat = new THREE.Clock();

    function dongu() {
      if (!durum.calisiyor) return;
      const dt = Math.min(saat.getDelta(), 0.05);
      const t = (durum.t += dt);
      const hal_ = durum.hal;

      // ---- ağız ----
      const hedefV = VIZEM[durum.hedefVizem] || VIZEM._;
      durum.suanVizem[0] += (hedefV[0] - durum.suanVizem[0]) * Math.min(1, dt * 18);
      durum.suanVizem[1] += (hedefV[1] - durum.suanVizem[1]) * Math.min(1, dt * 18);
      const genisAgiz = durum.suanVizem[0];
      // Açıklık yayla gidiyor: ağzın ağırlığı varmış gibi, bant gibi değil.
      const acikAgiz = y.agizAcik.sur(durum.suanVizem[1], dt);
      // Dudaklar ağız boşluğuyla AYNI formülden büyüyor: Dar kalınca koyu boşluk
      // dudakların ucundan taşıyor ve ağız takma dişe benziyordu.
      agiz.scale.set(0.58 + genisAgiz * 0.36, 0.05 + acikAgiz * 0.52, 0.33);
      ustDudak.position.y = 0.024 + acikAgiz * 0.152;
      ustDudak.scale.set(1, 1 + genisAgiz * 0.706, 1);
      altDudak.position.y = -0.028 - acikAgiz * 0.152;
      altDudak.scale.set(1, 1 + genisAgiz * 0.706, 1);

      const gulumseHedef = hal_ === "dinliyor" ? 0.9
        : hal_ === "dusunuyor" ? 0.05
          : hal_ === "konusuyor" ? 0.35 + genisAgiz * 0.2 : 0.5;
      const gulumse = y.gulumse.sur(gulumseHedef, dt);
      for (let i = 0; i < koseler.length; i++) {
        koseler[i].position.y = gulumse * 0.045 - acikAgiz * 0.03;
        // Köşeler ağzın UCUNDA: İçinde kalınca karanlıkta parlayan iki nokta
        // gibi görünüyorlardı.
        koseler[i].position.x = (i === 0 ? -1 : 1) * 0.285 * (0.58 + genisAgiz * 0.36);
        koseler[i].scale.setScalar(0.7 + gulumse * 0.45);
      }

      // ---- vurgu: ağız hızla açılınca kafa hafif baş sallıyor ----
      const acilmaHizi = (acikAgiz - durum.oncekiAcik) / Math.max(dt, 0.001);
      durum.oncekiAcik = acikAgiz;
      if (hal_ === "konusuyor" && acilmaHizi > 2.2) y.kafaPitch.it(-0.5);

      // ---- bakış: sıçrayarak değişiyor (sakkat) ----
      durum.sonrakiBakis -= dt;
      if (durum.sonrakiBakis <= 0) {
        const g1 = gurultu(t, 1), g2 = gurultu(t, 2), g3 = gurultu(t, 3);
        if (hal_ === "dusunuyor") {
          durum.bakisHedef = [-0.3 + g1 * 0.1, 0.22 + g2 * 0.14];
          durum.sonrakiBakis = 1.1 + Math.abs(g3) * 1.4;
        } else if (hal_ === "dinliyor") {
          durum.bakisHedef = [g1 * 0.05, g2 * 0.07];
          durum.sonrakiBakis = 1.6 + Math.abs(g3) * 1.8;
        } else {
          const kacamak = g3 > 0.45;
          durum.bakisHedef = kacamak ? [g1 * 0.13, g2 * 0.25] : [g1 * 0.04, g2 * 0.05];
          durum.sonrakiBakis = (kacamak ? 0.7 : 1.5) + Math.abs(g1) * 1.6;
        }
        if (Math.abs(durum.bakisHedef[1]) > 0.18 && durum.kirpmaBitis < 0) {
          durum.sonrakiKirpma = Math.min(durum.sonrakiKirpma, 0.08);
        }
      }
      const bx = y.bakisX.sur(durum.bakisHedef[0], dt);
      const by = y.bakisY.sur(durum.bakisHedef[1], dt);
      for (const g of gozler) {
        g.bakis.rotation.x = bx;
        g.bakis.rotation.y = by;
      }

      // ---- kırpma ----
      durum.sonrakiKirpma -= dt;
      if (durum.sonrakiKirpma <= 0 && durum.kirpmaBitis < 0) {
        durum.kirpmaBitis = t + 0.14;
        durum.ciftKirpma = gurultu(t, 5) > 0.55;
        durum.sonrakiKirpma = 2.6 + Math.abs(gurultu(t, 4)) * 3.4;
      }
      let kapakHedef = hal_ === "dinliyor" ? -1.42
        : hal_ === "dusunuyor" ? -0.7 + Math.sin(t * 0.9) * 0.06 : -1.08;
      if (durum.kirpmaBitis > 0) {
        if (t < durum.kirpmaBitis) {
          kapakHedef = 0.9;
        } else if (durum.ciftKirpma) {
          durum.ciftKirpma = false;
          durum.kirpmaBitis = t + 0.26;
        } else {
          durum.kirpmaBitis = -1;
        }
      }
      const kapakAci = y.kapak.sur(kapakHedef, dt);
      for (const g of gozler) {
        g.ustKapak.rotation.x = kapakAci;
        g.altKapak.rotation.x = 0.80 - Math.max(0, kapakAci) * 0.8;
      }

      // ---- kaşlar ----
      const kasYHedef = hal_ === "dinliyor" ? 0.075 : hal_ === "dusunuyor" ? -0.045
        : hal_ === "konusuyor" ? 0.02 + acikAgiz * 0.035 : 0.006 + gurultu(t, 6) * 0.01;
      const kasAciHedef = hal_ === "dusunuyor" ? 0.3 : hal_ === "dinliyor" ? -0.14 : 0;
      const kasY = y.kasY.sur(kasYHedef, dt);
      const kasAci = y.kasAci.sur(kasAciHedef, dt);
      for (const k of kaslar) {
        k.kok.position.y = k.tabanY + kasY;
        k.kok.rotation.z = -k.ic * kasAci;
      }

      // ---- baş hareketi ----
      durum.sonrakiBasSallama -= dt;
      if (durum.sonrakiBasSallama <= 0) {
        if (hal_ === "dinliyor") y.kafaPitch.it(1.1);
        else if (hal_ === "bos") y.kafaYaw.it(gurultu(t, 7) * 0.5);
        durum.sonrakiBasSallama = (hal_ === "dinliyor" ? 2.2 : 4.5)
          + Math.abs(gurultu(t, 8)) * 2.5;
      }
      let yawHedef = gurultu(t * 0.35, 9) * 0.1;
      let pitchHedef = gurultu(t * 0.3, 10) * 0.045;
      let rollHedef = gurultu(t * 0.25, 11) * 0.04;
      if (hal_ === "dinliyor") {
        rollHedef += 0.15;
        pitchHedef += 0.04;
      } else if (hal_ === "dusunuyor") {
        rollHedef -= 0.12;
        pitchHedef -= 0.06;
        yawHedef += 0.1;
      } else if (hal_ === "konusuyor") {
        yawHedef += gurultu(t * 0.9, 12) * 0.06;
      }
      yawHedef += by * 0.35;
      pitchHedef += bx * 0.25;
      kafa.rotation.y = y.kafaYaw.sur(yawHedef, dt);
      kafa.rotation.x = y.kafaPitch.sur(pitchHedef, dt);
      kafa.rotation.z = y.kafaRoll.sur(rollHedef, dt);

      // İkincil hareket.
      kok.rotation.y = y.govdeYaw.sur(kafa.rotation.y * 0.45, dt);
      const kulakSalinim = (kafa.rotation.y - kok.rotation.y) * 0.6;
      for (let i = 0; i < kulaklar.length; i++) {
        kulaklar[i].rotation.x = -kulakSalinim * (i === 0 ? 1 : -1);
      }

      // Nefes.
      const nefes = Math.sin(t * 0.78);
      kok.position.y = nefes * 0.028;
      govde.scale.y = 0.78 + nefes * 0.012;
      for (const o of omuzlar) o.position.y = -1.44 + nefes * 0.018;

      // Göğüs ışığı.
      let parlaklik = 1.0 + nefes * 0.22;
      if (hal_ === "dusunuyor") parlaklik = 0.7 + Math.abs(Math.sin(t * 4.2)) * 1.3;
      else if (hal_ === "konusuyor") parlaklik = 0.9 + acikAgiz * 0.9;
      isikMlz.emissiveIntensity = parlaklik;
      gogusLamba.intensity = 0.3 + parlaklik * 0.25;

      // Dinleme halkası.
      if (hal_ === "dinliyor") {
        const evre = (t % 1.6) / 1.6;
        halka.scale.setScalar(0.78 + evre * 0.62);
        halka.material.opacity = 0.45 * (1 - evre);
      } else {
        halka.material.opacity = 0;
      }

      olusturucu.render(sahne, kamera);
      global.requestAnimationFrame(dongu);
    }

    olcuAyarla(ayar.genislik, ayar.yukseklik);
    global.requestAnimationFrame(dongu);

    return {
      hal: hal,
      vizem: vizem,
      olcuAyarla: olcuAyarla,
      dur: function () {
        durum.calisiyor = false;
        try { olusturucu.dispose(); } catch (_) {}
      },
    };
  }

  global.PKRobot = { kur: kur, VIZEM: VIZEM };
})(typeof window !== "undefined" ? window : this);
