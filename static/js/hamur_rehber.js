// PrepKampüs hamur rehberi: kolsuz bacaksız hamur topağı bölümden bölüme zıplayıp anlatır.
// Öğrenci panelinde hamuru sürükleyip herhangi bir sorunun veya kutunun üstüne bırakarak
// kısa ve anlaşılır çözüm ipucu alınabilir (data-hamur / data-hamur-tur + sabit sözlük).
(function () {
  const TAU = Math.PI * 2;
  const S = 140, R = 36; // tuval boyu ve hamur yarıçapı
  const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;

  const turAnahtar = (ad) => String(ad || '')
    .trim()
    .toLowerCase()
    .replace(/[_-]+/g, ' ')
    .replace(/\s+/g, ' ');

  // Sıfır gecikmeli sabit soru & araç açıklamaları (yalnızca öğrenci paneli sürükle-bırak yardımı).
  const SORU_YARDIM = {
    'grammar': {
      baslik: 'Dilbilgisi (Grammar)',
      metin: 'Önce zaman zarfına ve özne–fiil uyumuna bak. Şıkları zaman veya yapı farkına göre eleyerek doğru kalıbı bul.',
    },
    'vocabulary': {
      baslik: 'Kelime (Vocabulary)',
      metin: 'Boşluğun hemen önündeki ve sonrasındaki edatlara (collocation) dikkat et. Cümlenin olumlu mu olumsuz mu aktığına göre şık ele.',
    },
    'reading': {
      baslik: 'Okuma (Reading)',
      metin: 'Önce sorudaki anahtar kelimeyi bul, sonra parçada yalnızca o cümleyi tara. Parçada geçmeyen kesin ifadeli şıkları ele.',
    },
    'restatement': {
      baslik: 'Yakın Anlam (Restatement)',
      metin: 'Cümleye yeni bilgi ekleyen ya da zamanı/özneyi değiştiren şıkları ele. Bağlaçların (although, unless, despite) eş anlamlısını yakala.',
    },
    'cloze test': {
      baslik: 'Boşluklu Parça (Cloze Test)',
      metin: 'Boşluktan bir önceki ve bir sonraki cümleyi birlikte oku. Bağlaç ve referans kelimeleri (this, such, they) doğru şıkkı gösterir.',
    },
    'sentence completion': {
      baslik: 'Cümle Tamamlama',
      metin: 'Verilen kısımdaki bağlaca bak (zıtlık mı, sebep–sonuç mu?). Zaman uyumu ve zamir karşılığı (it, they, which) tutmayan şıkları ele.',
    },
    'paragraph completion': {
      baslik: 'Paragraf Tamamlama',
      metin: 'Boşluktan önceki cümleyle konu bağı kur; sonraki cümledeki "this / however / therefore" gibi köprü kelimeleri eşleştir.',
    },
    'dialogue': {
      baslik: 'Diyalog Tamamlama',
      metin: 'Boşluktan sonraki konuşmacının tepkisine odaklan. Bir sonraki cümle arada ne sorulduğunu ya da kabul/ret edildiğini ele verir.',
    },
    'use of english': {
      baslik: 'Dil Kullanımı',
      metin: 'Hem dilbilgisi yapısını hem kelime eşdizimini birlikte kontrol et. Cümleyi şıkla beraber içinden okuyup akışı test et.',
    },
    'irrelevant sentence': {
      baslik: 'Akışı Bozan Cümle',
      metin: 'Paragrafın ana konusunu ilk cümleden belirle. Konu aniden başka yöne kayıyor veya zamir bağlantısı kopuyorsa o cümle akışı bozar.',
    },
    'sentence insertion': {
      baslik: 'Cümle Yerleştirme',
      metin: 'Verilen cümledeki işaret zamirlerine (this, these, such) ve bağlaçlara (however, moreover) bak; gönderme yaptığı cümlenin arkasına koy.',
    },
    'error identification': {
      baslik: 'Hata Bulma',
      metin: 'Altı çizili kısımlarda sırayla özne–fiil uyumu, zaman uyumu, edat ve kelime türünü (sıfat/zarf) kontrol et.',
    },
    'word formation': {
      baslik: 'Kelime Türetme',
      metin: 'Boşluğun türüne karar ver: isim mi, fiil mi, sıfat mı, zarf mı? Olumsuz ön ek (un-, in-, dis-) gerekip gerekmediğine de bak.',
    },
    'translation': {
      baslik: 'Çeviri',
      metin: 'Önce ana fiili ve zamanı eşleştir, ardından bağlaç ve özneyi kontrol et. Ekstra bilgi ekleyen veya anlamı daraltan şıkları ele.',
    },
    'listening': {
      baslik: 'Dinleme Sorusu',
      metin: 'Kayıt akarken anahtar kelimelere odaklan. Sayılar, tarihler ve zıtlık bağlaçları (but, however) çoğu zaman cevabı haber verir.',
    },
    'listening while': {
      baslik: 'While-Listening',
      metin: 'Kayıt çalarken soruları eş zamanlı takip et. Zıtlık ifadeleri (however, actually) ve tekrarlanan kavramlar cevaba götürür.',
    },
    'listening note': {
      baslik: 'Note-Taking',
      metin: 'Her kelimeyi yazma; başlıkları, neden–sonuç oklarını (→) ve örnekleri kısaltmalarla not al. Sorular kayıt bitince açılır.',
    },
    'note taking': {
      baslik: 'Not Tutarak Dinleme',
      metin: 'Kayıt boyunca kavramları, tarihleri ve örnekleri kısa maddelerle not et. Cevaplarken notlarındaki ana fikre yaslan.',
    },
    'listening audio': {
      baslik: 'Dinleme Oynatıcı',
      metin: 'Oynat düğmesiyle kaydı başlat. Pratik modunda hızı 0.75x yapabilirsin; gerçek sınav modunda kayıt tek hızda bir kez çalınır.',
    },
    'reading task': {
      baslik: 'Okuma Görevi',
      metin: 'Parçayı baştan ezberlemek yerine önce sorudaki anahtar kelimeyi bul, sonra ilgili paragrafa dönüp kısa ve net yanıtla.',
    },
    'reading short': {
      baslik: 'Kısa Cevap',
      metin: 'Belirtilen kelime sınırını aşma (genelde 1–4 kelime). Cevabı kendi yorumunla değil, doğrudan parçadaki ifadeyle yaz.',
    },
    'reading matching': {
      baslik: 'Eşleştirme',
      metin: 'Her paragrafın ilk ve son cümlesindeki ana fikri yakala. Emin olduğun seçenekleri eşleştirdikçe kalanlar kolaylaşır.',
    },
    'speaking': {
      baslik: 'Konuşma Görevi',
      metin: '3 adımlı ilerle: fikrini net söyle, 1–2 gerekçe ver, kısa bir örnekle bitir. Önerilen akademik kelimelerden en az ikisini kullan.',
    },
    'speaking prompt': {
      baslik: 'Mülakat Sorusu',
      metin: 'Önce soruya doğrudan cevabını ver, sonra yönlendirici maddeleri sırayla aç. Önerilen AWL kelimelerini eklemek puanını yükseltir.',
    },
    'speaking prep': {
      baslik: 'Hazırlık Süresi',
      metin: 'Bu sürede tam cümle yazma; giriş fikrini ve 2 örneği anahtar kelimelerle aklında sırala. Hazırsan beklemeden kaydı başlatabilirsin.',
    },
    'speaking record': {
      baslik: 'Canlı Kayıt',
      metin: 'Acele etmeden, anlaşılır hızda konuş. Bitirdikten sonra aşağıdaki transkriptte yanlış algılanan kelime varsa düzeltip gönderebilirsin.',
    },
    'writing': {
      baslik: 'Yazma (Essay)',
      metin: 'Girişte net bir tez cümlesi kur, her gelişme paragrafında tek ana fikir + örnek ver, sonuçta fikrini farklı kelimelerle özetle.',
    },
    'writing essay': {
      baslik: 'Kompozisyon Editörü',
      metin: '250–350 kelime aralığını hedefle. Giriş (tez), iki gelişme paragrafı ve kısa bir sonuç paragrafı en güvenli sınav yapısıdır.',
    },
    'writing prompt': {
      baslik: 'Essay Konusu',
      metin: 'Sorunun senden ne istediğini netleştir: iki tarafı mı tartışacaksın, neden–sonuç mu yazacaksın, yoksa kendi görüşünü mü savunacaksın?',
    },
    'writing words': {
      baslik: 'Kelime Sayacı',
      metin: 'Çoğu hazırlık sınavında ideal aralık 250–350 kelimedir. Çok kısa metinler içerikten, gereksiz uzun metinler tekrardan puan kaybeder.',
    },
    'writing upload': {
      baslik: 'Kağıttan Yükle',
      metin: 'El yazısıyla yazdığın kompozisyonun net fotoğrafını veya PDF dosyasını yükleyebilirsin; sistem metne çevirip değerlendirir.',
    },
    'path choice': {
      baslik: 'Anlam Seçimi',
      metin: 'Kelimeyi sesli dinle, bildiğin yakın köklere bak ve kesin yanlış olan şıkları eleyerek ilerle.',
    },
    'path listen': {
      baslik: 'Dinleme Alıştırması',
      metin: 'Önce normal hızda dinle, tereddüt edersen salyangoz simgesiyle yavaş dinleyip benzer sesli şıkları ayırt et.',
    },
    'path match': {
      baslik: 'Eşleştirme Alıştırması',
      metin: 'Önce kesin bildiğin çiftleri eşleştir; kalan kartlar azaldıkça doğru eşleşmeyi görmek çok daha kolaylaşır.',
    },
    'path order': {
      baslik: 'Cümle Kurma',
      metin: 'İngilizce temel sırayı takip et: Özne + Fiil + Nesne + Yer/Zaman. Yanlış dokunduğun kelimeye tekrar basıp geri alabilirsin.',
    },
    'path quiz': {
      baslik: 'Boşluk Doldurma',
      metin: 'Boşluğun öncesi ve sonrasındaki yapıya bak; seçtiğin şıkla tam cümleyi okuyup anlam bütünlüğünü kontrol et.',
    },
    'path type': {
      baslik: 'Yazma Alıştırması',
      metin: 'Harf sırasına dikkat ederek kelimeyi sade biçimiyle yaz. Emin olduktan sonra "Kontrol et"e bas.',
    },
    'path dialogue': {
      baslik: 'Konuşmayı Tamamla',
      metin: 'Önceki konuşmacının sorusuna ve tonuna uygun, sohbeti doğal biçimde devam ettiren cevabı seç.',
    },
    'exam timer': {
      baslik: 'Kalan Süre',
      metin: 'Süre bitince sınav otomatik teslim edilir. Takıldığın soruyu "İşaretle" deyip geç, kalan sürede tekrar dön.',
    },
    'exam palette': {
      baslik: 'Soru Paleti',
      metin: 'Numaralara tıklayıp istediğin soruya geçebilirsin. Mavi = yanıtlandı, sarı çerçeve = işaretlendi, beyaz = boş.',
    },
    'exam flag': {
      baslik: 'Soruyu İşaretle',
      metin: 'Emin olmadığın soruları işaretle; sınavı bitirmeden önce sağdaki paletten sarı işaretlileri hızlıca gözden geçirirsin.',
    },
    'exam option': {
      baslik: 'Şık Seçimi',
      metin: 'Doğru bulduğun şıkka tıkla. Sınavı tamamlamadan önce istediğin zaman başka şıkka geçebilirsin.',
    },
    'exam passage': {
      baslik: 'Okuma Parçası',
      metin: 'Tüm parçayı ezberlemeye çalışma; önce soruyu oku, anahtar kelimeyi parçada bulup o cümlenin etrafına odaklan.',
    },
    'practice score': {
      baslik: 'Canlı Pratik Skoru',
      metin: 'Bu oturumdaki doğru/toplam oranını gösterir. İstediğin zaman "Sıfırla" diyerek temiz bir seri başlatabilirsin.',
    },
    'practice filter': {
      baslik: 'Soru Filtresi',
      metin: 'Zayıf olduğun soru tipini (ör. Grammar, Restatement) veya yalnızca kendi okulunun havuzunu seçerek odaklı çalışabilirsin.',
    },
    'practice card': {
      baslik: 'Pratik Sorusu',
      metin: 'Bir şık seçtiğinde doğru/yanlış sonucu ve Türkçe çözüm anında açılır. Yanlış yaptığın sorular Hata Defterine eklenir.',
    },
    'mistake card': {
      baslik: 'Hata Defteri Sorusu',
      metin: 'Kırmızı eski seçiminle yeşil doğru cevabı karşılaştır. Altındaki çözüm mantığını kavradıysan "Çözdüm" deyip listeden çıkar.',
    },
    'flashcard': {
      baslik: 'Kelime Kartı',
      metin: 'Önce kelimenin anlamını tahmin et, sonra karta tıklayıp Türkçe karşılığını ve örnek cümleyi kontrol et.',
    },
  };

  // HTML'de data-hamur olmayan temel öğrenci paneli alanları için yedek seçiciler (en özelden genele).
  const PANEL_YARDIM = [
    { sec: '#exam-timer-display', tur: 'exam timer' },
    { sec: '#fe-timer', tur: 'exam timer' },
    { sec: '#exam-question-palette', tur: 'exam palette' },
    { sec: '#exam-question-card', tur: 'use of english' },
    { sec: '#practice-score-counter', tur: 'practice score' },
    { sec: '#practice-category-bar', tur: 'practice filter' },
    { sec: '#practice-questions-list > div', tur: 'practice card' },
    { sec: '#mistake-vault-list > div', tur: 'mistake card' },
    { sec: '#listening-notes-input', tur: 'listening note' },
    { sec: '#listening-questions-container [id^="q-box-"]', tur: 'listening' },
    { sec: '#listening-questions-container', tur: 'listening' },
    { sec: '#reading-runner-content [id^="rt-card-"]', tur: 'reading task' },
    { sec: '#reading-runner-content', tur: 'reading task' },
    { sec: '#speaking-runner-prompt', tur: 'speaking prompt' },
    { sec: '#speaking-prep-box', tur: 'speaking prep' },
    { sec: '#speaking-record-box', tur: 'speaking record' },
    { sec: '#ai-essay-prompt-select, #ai-essay-prompt-text', tur: 'writing prompt' },
    { sec: '#essay-word-count-badge', tur: 'writing words' },
    { sec: '#essay-upload-box', tur: 'writing upload' },
    { sec: '#ai-writing-evaluator-section textarea, #fe-essay', tur: 'writing essay' },
    { sec: '#flashcard-container', tur: 'flashcard' },
    { sec: '#lesson-overlay .lesson-inner', tur: 'path quiz' },
    { sec: '#dashboard-daily', baslik: 'Günlük Görevler', metin: 'Bugün ne çalışacağını düşünmeden bu görevleri sırayla bitir; her görev hem XP hem seri kazandırır.' },
    { sec: '#dashboard-league', baslik: 'Haftalık Lig', metin: 'Çözdüğün ders ve alıştırmalardan XP toplayıp haftalık sıralamada yükselirsin.' },
    { sec: '#dashboard-exam-sections', baslik: 'Sınav Formatı', metin: 'Seçili üniversitenin gerçek sınavındaki bölümler, soru sayıları ve puan ağırlıkları burada görünür.' },
    { sec: '#dashboard-side-tabs, #dashboard-side-list', baslik: 'İlerleme Özeti', metin: 'Bölüm, kur ve hata istatistiklerini buradan karşılaştırıp en zayıf olduğun alana hemen geçebilirsin.' },
  ];

  function sozlukBul(turAdi) {
    const k = turAnahtar(turAdi);
    if (!k) return null;
    if (SORU_YARDIM[k]) return SORU_YARDIM[k];
    // Kısmi eşleşme (ör. "Reading Comprehension" -> "reading")
    for (const [key, val] of Object.entries(SORU_YARDIM)) {
      if (k.includes(key) || key.includes(k)) return val;
    }
    return null;
  }

  // ---- Soruya özel sıfır gecikmeli analizör (cevap sızdırmadan sorudaki ipuçlarını okur) ----
  const STOP_EN = new Set([
    'the','and','for','that','with','from','this','these','those','into','onto','about','above','below',
    'what','which','when','where','whose','whom','does','did','are','was','were','been','being','have',
    'has','had','will','would','could','should','may','might','must','can','not','only','also','very',
    'more','most','some','any','such','than','then','they','them','their','there','here','your','our',
    'his','her','its','who','why','how','all','each','every','both','after','before','between','through',
    'during','under','over','according','based','passage','following','sentence','best','option','choose',
    'completes','restates','given','read','paragraph','true','false','correct','form','word','capitals',
    'turkish','translation','accurate','error','underlined','part','contains','grammatical','irrelevant',
    'flow','place','potential','question','answer','text','author','study','research','vol','bulletin',
    'does','happened','happen','mention','mentioned','describe','describes','statement','supported','often','many','much',
  ]);

  function soruMetniCikar(el) {
    if (!el || !el.querySelectorAll) return { soru: '', siklar: [], acikCozum: '' };

    // Kartta zaten açılmış bir çözüm/analiz kutusu varsa (cevaplanmış pratik veya Hata Defteri)
    let acikCozum = '';
    const detay = el.querySelector('details[open] div');
    if (detay && detay.textContent) acikCozum = detay.textContent.trim();
    if (!acikCozum) {
      const hataNot = [...el.querySelectorAll('div')].find((d) =>
        d.textContent && d.textContent.includes('Çözüm Analizi') && d.getClientRects?.().length
      );
      if (hataNot) acikCozum = hataNot.textContent.replace(/Neden Yanıldınız\?\s*\(Çözüm Analizi\):?/i, '').trim();
    }
    if (!acikCozum) {
      const sonucKutu = el.querySelector('[id^="explanation-"]:not(.hidden), [id^="rt-sonuc-"]:not(.hidden)');
      if (sonucKutu && sonucKutu.textContent) acikCozum = sonucKutu.textContent.trim();
    }

    // Şık metinlerini topla
    const siklar = [];
    el.querySelectorAll('button, label, [onclick*="selectExamOption"], .opt').forEach((n) => {
      const txt = (n.textContent || '').replace(/\s+/g, ' ').trim();
      if (!txt || txt.length > 160) return;
      if (/^[A-E]\)\s*/.test(txt) || /^[A-E]\s+\S/.test(txt)) {
        siklar.push(txt.replace(/^[A-E]\)?\s*/, '').replace(/✓\s*Doğru|✗\s*Seçiminiz/g, '').trim());
      }
    });

    // Soru gövdesini bul (önce bilinen soru paragrafları, sonra genel paragraf)
    let soru = '';
    const adaylar = el.querySelectorAll('.q-text, p.font-semibold, div.text-base.font-semibold, p.text-sm, h2');
    for (const n of adaylar) {
      if (n.closest && n.closest('details, [id^="explanation-"], [id^="rt-sonuc-"], .passage, [data-hamur-tur="exam_passage"]')) continue;
      const t = (n.textContent || '').replace(/\s+/g, ' ').trim();
      if (t.length >= 12) { soru = t; break; }
    }
    if (!soru) {
      const kopya = (el.textContent || '').replace(/\s+/g, ' ').trim();
      soru = kopya.slice(0, 320);
    }
    // "[İTÜ Proficiency • B2 #1]" gibi ön etiketleri analiz için temizle
    soru = soru.replace(/^\[[^\]]+\]\s*/g, '').trim();
    return { soru, siklar, acikCozum };
  }

  function anahtarKelimeler(metin, adet = 3) {
    const parcalar = (metin || '')
      .replace(/[^A-Za-zÇĞİÖŞÜçğıöşü0-9'\s-]/g, ' ')
      .split(/\s+/)
      .filter((w) => w.length >= 4 && !STOP_EN.has(w.toLowerCase()) && !/^\d+$/.test(w));
    const benzersiz = [];
    for (const w of parcalar) {
      const k = w.toLowerCase();
      if (!benzersiz.some((x) => x.toLowerCase() === k)) benzersiz.push(w);
      if (benzersiz.length >= adet) break;
    }
    return benzersiz;
  }

  function kisaMetin(s, limit = 210) {
    const t = String(s || '').replace(/\s+/g, ' ').trim();
    if (t.length <= limit) return t;
    const kes = t.slice(0, limit);
    const son = Math.max(kes.lastIndexOf('.'), kes.lastIndexOf('!'), kes.lastIndexOf('?'));
    return (son > 90 ? kes.slice(0, son + 1) : kes.replace(/\s+\S*$/, '') + '…');
  }

  // ---- Soru gövdesi hazırlığı ----
  // "[YTÜ İYS • B2 #66]" etiketi ve "Which option best completes the sentence?" gibi talimatlar
  // analizi şaşırtmasın: yalnızca asıl cümle (boşluklu gövde) incelenir.
  function etiketAyikla(soru) {
    return String(soru || '').replace(/\s+/g, ' ').trim().replace(/^(\[[^\]]*\]\s*)+/, '').trim();
  }
  const TALIMAT = /^(which|choose|select|complete|find|read|pick|identify)\b[^?.:]{0,90}?\b(sentences?|option|words?|blank|restates?|completes?|meaning|closest)\b[^?.:]{0,60}?[?.:]\s*/i;
  function govdeAyikla(soru) {
    let s = etiketAyikla(soru);
    for (let i = 0; i < 2 && TALIMAT.test(s); i++) s = s.replace(TALIMAT, '');
    return s.replace(/^["“'‘]+/, '').replace(/["”'’]+$/, '').trim();
  }

  // Boşluğun bulunduğu yan cümle: zaman zarfı başka yan cümledeyse boşluğa dair ipucu sayılmaz.
  function bosBolumu(g) {
    const i = g.search(/_{2,}/);
    if (i < 0) return g;
    const sinir = /[,;:]|\b(because|and|but|so|although|though|while|whereas|when|if|unless|which|who|until|before|after|since|as soon as|once)\b/gi;
    let bas = 0, son = g.length, m;
    while ((m = sinir.exec(g))) {
      if (m.index < i) bas = m.index;
      else { son = m.index; break; }
    }
    return g.slice(bas, son).replace(/^[,;:]\s*/, '');
  }

  const GECMIS_FIIL = /\b(was|were|had|did|got|went|came|saw|made|took|left|found|began|became|knew|heard|told|said|gave|read|wrote|met|ran|sat|stood|brought|bought|thought|felt|kept|lost|won|paid|sent|spent|built|caught|taught|fell|drove|ate|drank|flew|grew|threw|broke|chose|forgot|understood|\w{3,}ed)\b/i;
  const GELECEK = /\b(will|'ll|won't|shall|tomorrow|next|soon)\b/i;
  const ZAMAN_YANCUMLE = /^(if|unless|when|as soon as|before|after|until|once|provided( that)?|as long as|in case)\b/i;
  const kelimeSay = (s) => s.split(/\s+/).filter(Boolean).length;
  const sikSay = (siklar, re) => siklar.filter((x) => re.test(x)).length;

  // Aynı kökten türemiş şıklar (bright / brightness / brightly): kelime türü sorusu.
  function ayniKok(siklar) {
    const tek = siklar.filter((x) => /^[a-z-]+$/i.test(x));
    if (tek.length < 3) return false;
    const kok = (w) => w.toLowerCase().slice(0, 5);
    const say = {};
    tek.forEach((w) => { say[kok(w)] = (say[kok(w)] || 0) + 1; });
    return Math.max(...Object.values(say)) >= 3;
  }

  function kelimeTuruIpucu(g) {
    const once = (g.match(/([A-Za-z']+)\s+_{2,}/) || [])[1]?.toLowerCase() || '';
    const sonra = (g.match(/_{2,}\s+([A-Za-z']+)/) || [])[1]?.toLowerCase() || '';
    if (['a', 'an', 'the', 'this', 'that', 'his', 'her', 'their', 'its', 'our', 'my', 'your', 'of', 'no', 'some', 'any', 'much', 'many'].includes(once)
      && (!sonra || /^(of|in|on|for|to|and|is|are|was|were|has|have)$/.test(sonra))) {
      return 'Boşluk bir belirleyiciden sonra ve isimden önce değil: buraya İSİM gelir (-ness, -ment, -tion, -ity ekleri).';
    }
    if (['a', 'an', 'the', 'very', 'more', 'most', 'quite', 'so', 'too', 'is', 'are', 'was', 'were', 'be', 'been', 'seems', 'seem', 'became', 'become', 'remains', 'remain', 'look', 'looks', 'feel', 'feels', "it's"].includes(once)) {
      return 'Boşluk bir isim öncesinde ya da "be / become / seem" fiilinden sonra: buraya SIFAT gelir (-ful, -ous, -able, -ive, -al ekleri).';
    }
    if (/^(be|been|being|have|has|had|\w{3,}ed)$/.test(sonra) && ['can', 'could', 'will', 'would', 'must', 'should', 'may', 'might', 'is', 'are', 'was', 'were', 'has', 'have', 'had', 'be', 'been'].includes(once)) {
      return 'Boşluk iki fiil parçasının arasında ("could ___ be", "has ___ grown"): buraya fiili niteleyen ZARF gelir (çoğu zaman -ly ile biter).';
    }
    if (['to', 'can', 'could', 'will', 'would', 'must', 'should', 'may', 'might', 'not'].includes(once)) {
      return 'Boşluktan önce "to" ya da bir kip (can, will, must) var: buraya YALIN FİİL gelir.';
    }
    return 'Şıklar aynı kökten türemiş. Boşluğun cümledeki görevine bak: isimden önce sıfat, fiili nitelerken zarf, "the / a"dan sonra isim gelir.';
  }

  // ---- Dilbilgisi (Grammar, Cloze, Use of English) ----
  // Şıkların son kelimeleri aynı kökten mi (replace / replaced / to replace / replacing)?
  function fiilBicimleri(siklar) {
    const bos = new Set(['that', 'than', 'with', 'from', 'them', 'they', 'this', 'what', 'when', 'which']);
    const son = siklar.map((x) => (x.toLowerCase().trim().split(/\s+/).pop() || '')).filter((w) => w.length >= 4 && !bos.has(w)).map((w) => w.slice(0, 4));
    const say = {};
    son.forEach((k) => { say[k] = (say[k] || 0) + 1; });
    return son.length >= 3 && Math.max(...Object.values(say)) >= 3;
  }

  function grammarAnaliz(soru, siklar, tamamlama = false) {
    const g = govdeAyikla(soru);
    const s = siklar.map((x) => x.toLowerCase().trim());
    const kisa = s.length >= 3 && s.every((x) => kelimeSay(x) <= 5);
    const bolum = bosBolumu(g);

    // 1. Devrik koşul ve devrik yapılar
    if (/^had\b(?!\s+(to|better)\b)[^,]{3,},/i.test(g)) {
      return { baslik: 'Devrik Koşul (Type 3)', metin: 'Cümle "Had ..." ile başlıyor: bu "If ... had + V3" yapısının devrik halidir. Ana cümlede geçmişe dönük sonuç (would / could / might have + V3) ara.' };
    }
    if (/^were\b[^,]{3,},/i.test(g)) {
      return { baslik: 'Devrik Koşul (Type 2)', metin: 'Cümle "Were ..." ile başlıyor: bu "If ... were" yapısının devrik halidir. Ana cümlede "would / could + V1" uyumuna bak.' };
    }
    if (/^should\b[^,]{3,},/i.test(g)) {
      return { baslik: 'Devrik Koşul (Type 1)', metin: 'Cümle başındaki "Should ..." = "If ... should" (olur da ... olursa). Ana cümlede will, emir kipi ya da geniş zaman ara.' };
    }
    if (/^_{2,}/.test(g) && sikSay(s, /^(had|were|should)\b/) >= 2) {
      return { baslik: 'Devrik Koşul', metin: 'Şıklar "Had / Were / Should" ile başlıyor: devrik koşul. Ana cümleye bak: "would have + V3" ise Had, "would + V1" ise Were, "will / emir" ise Should gelir.' };
    }
    if (sikSay(s, /^(no sooner|hardly|scarcely|barely|not until|only|seldom|rarely|never|little|under no|on no|not once)\b/) >= 2) {
      return { baslik: 'Olumsuz Zarf + Devrik Yapı', metin: 'Eşleri hatırla: "No sooner ... than", "Hardly / Scarcely ... when", "Not until ... (devrik ana cümle)". Cümledeki "than / when" kelimesi doğru zarfı gösterir.' };
    }
    if (/^(not until|only (after|when|if|by|then|once)|hardly|scarcely|no sooner|seldom|rarely|never|little|under no|on no|not once|so \w+|such)\b/i.test(g)
      || /\b(no sooner|hardly|scarcely)\b[^,]*_{2,}/i.test(g)) {
      return { baslik: 'Devrik Yapı (Inversion)', metin: 'Cümle olumsuz/vurgulu bir ifadeyle başlıyor; bu yüzden yardımcı fiil özneden ÖNCE gelir (soru sırası gibi). "yardımcı fiil + özne" sırasındaki şıkkı ara.' };
    }

    // 2. Kalıplar
    if (/\b(essential|vital|crucial|important|necessary|imperative) that\b|\b(insist(ed|s)?|recommend(ed|s)?|suggest(ed|s)?|demand(ed|s)?|require[ds]?|propose[ds]?|request(ed|s)?) that\b/i.test(g)) {
      return { baslik: 'Dilek Kipi (Subjunctive)', metin: '"It is essential that / recommend that" yapısından sonra fiil YALIN gelir (özne tekil olsa da -s almaz); edilgende "be + V3".' };
    }
    if (/\b(it'?s|it is) (high |about )?time\b/i.test(g)) {
      return { baslik: "It's (high) time", metin: '"It\'s (high) time + özne" kalıbından sonra geçmiş zaman (V2) gelir ama anlam şimdiki zamandır: "artık ... vakti geldi".' };
    }
    if (/\b(wish|if only|would rather|'d rather)\b/i.test(g)) {
      return { baslik: 'Dilek / Tercih Kalıbı', metin: '"wish / if only / would rather + özne": şimdiki durum için V2 (were), geçmiş pişmanlık için had + V3 kullanılır.' };
    }
    if (/\b(is|are|was|were) (said|thought|believed|known|reported|expected|considered|alleged|supposed|claimed)\s+_{2,}/i.test(g)) {
      return { baslik: 'Edilgen Haber Kalıbı', metin: '"is said / is thought + to ..." kalıbı: olay şimdiyle aynı zamandaysa "to + V1", daha önce olduysa "to have + V3" gelir. Cümledeki zaman ifadesine bak.' };
    }
    if (/\b(have|has|had|get|gets|got|having|getting)\s+(the|a|an|my|his|her|their|its|our|your|this|these|those|some|it|them|him|everything|something)\b[\w\s'-]{0,40}?\s+_{2,}/i.test(g)
      && !/\b(been|being|be|not|already|just|never|also|still|recently|always|ever)\s+_{2,}/i.test(g)
      && fiilBicimleri(siklar) && sikSay(s, /\b\w+(ed|en|wn|lt|ne|ut)$/) >= 1) {
      return { baslik: 'Ettirgen Yapı (Causative)', metin: '"have / get + nesne + ___": işi nesne kendisi yapmıyor, ona yaptırılıyor. Bu durumda boşluğa fiilin 3. hali (V3) gelir.' };
    }
    if (/\b(look(ing|ed)? forward to|(be|been|is|are|was|were|get|got|getting) used to|object to|accustomed to|in addition to|when it comes to)\s+_{2,}/i.test(g)) {
      return { baslik: 'to + V-ing', metin: 'Buradaki "to" bir edattır, mastar değildir ("look forward to, get used to"). Edattan sonra fiil -ing alır.' };
    }
    if (/\b(enjoy|avoid|finish|mind|consider|keep|deny|risk|admit|practi[cs]e|imagine|miss|postpone|can't help|cannot help)(s|es|ed|d|ing)?\s+_{2,}|\bsp[ae]n[dt]s?\s+\w+\s+\w+\s+_{2,}/i.test(g)
      && sikSay(s, /^\w+ing\b/) >= 1 && sikSay(s, /^(to\s+)?\w+\b/) >= 3 && fiilBicimleri(siklar)) {
      return { baslik: 'Fiil + V-ing', metin: '"enjoy, avoid, finish, keep, mind, spend time" gibi fiillerden sonra ikinci fiil -ing alır.' };
    }
    if (/(?<!\bto )\b(decide|want|hope|plan|agree|refuse|manage|afford|offer|promise|seem|tend|fail|learn|expect|would like|need|intend|attempt)(s|es|ed|d|ing)?\s+_{2,}/i.test(g)
      && sikSay(s, /^to\s+\w+$/) >= 1 && fiilBicimleri(siklar)) {
      return { baslik: 'Fiil + to V1', metin: '"decide, want, hope, plan, manage, refuse" gibi fiillerden sonra ikinci fiil "to + V1" ile gelir.' };
    }
    if (/\b(stop|stopped|remember|remembered|forget|forgot|try|tried|regret|regretted)\s+_{2,}/i.test(g) && sikSay(s, /^to\b/) >= 1 && sikSay(s, /ing\b/) >= 1) {
      return { baslik: 'Anlamı Değişen Fiil', metin: '"stop / remember / forget / try + -ing" ile "+ to V1" farklı anlam verir. "stop doing" = yapmayı bırakmak, "stop to do" = yapmak için durmak.' };
    }

    // 3. Koşul cümleleri
    if (ZAMAN_YANCUMLE.test(bolum) && /\bif\b/i.test(bolum)) {
      if (/\bwould (have|not have|n't have)\b|\bcould have\b|\bmight have\b/i.test(g)) {
        return { baslik: 'Koşul (Type 3)', metin: 'Ana cümlede "would have + V3" var: koşul kısmına "had + V3" (Past Perfect) gelir.' };
      }
      if (/\bwould\b|\bcould\b|\bmight\b/i.test(g)) {
        return { baslik: 'Koşul (Type 2)', metin: 'Ana cümlede "would + V1" var: koşul kısmı gerçek dışı şimdiyi anlatır, buraya V2 (be için "were") gelir.' };
      }
      return { baslik: 'Koşul (Type 1)', metin: 'Ana cümlede will / emir / geniş zaman var: "if" kısmına Present Simple gelir; if\'li kısımda "will" kullanılmaz.' };
    }
    const anaCumle = g.includes(',') ? g.slice(g.indexOf(',') + 1) : bolum;
    if (/^(but for|without)\b[^,]{3,},/i.test(g)) {
      return /\b(ago|yesterday|last|then|in (1[5-9]\d\d|20[0-2]\d))\b/i.test(anaCumle)
        ? { baslik: 'But for (Gerçek Dışı Geçmiş)', metin: '"But for / Without ..." = "If it hadn\'t been for ...". Ana cümlede geçmiş zaman ifadesi var: "would / could have + V3" gelir.' }
        : { baslik: 'But for (Gerçek Dışı)', metin: '"But for / Without ..." = "If it weren\'t for ...": gerçekte olmayan bir durum anlatılır. Şimdi için "would + V1", geçmiş için "would have + V3".' };
    }
    if (/\bif\b[^,]*\bhad(n't| not)?\s+(been|\w+(ed|en|wn|lt|ne|ght|ut|ung|uck))\b/i.test(g) && !/\bif\b/i.test(bolum) && /\b(today|now|still|currently|at the moment|any more|anymore)\b/i.test(anaCumle)) {
      return { baslik: 'Karma Koşul', metin: 'Şart geçmişte (had + V3) ama sonuç bugüne ait (today / now): ana cümleye "would / could + V1" gelir.' };
    }
    if (/\bif\b[^,]*\bhad(n't| not)?\s+(been|\w+(ed|en|wn|lt|ne|ght|ut|ung|uck))\b/i.test(g) && !/\bif\b/i.test(bolum)) {
      return { baslik: 'Koşul (Type 3)', metin: 'Koşul kısmında "had + V3" var: ana cümleye geçmişe dönük sonuç "would / could / might have + V3" gelir.' };
    }
    if (/\bif\b[^,]*\b(were|was|\w+ed)\b/i.test(g) && !/\bif\b/i.test(bolum)) {
      if (!/\bhad\b/i.test(g)) {
        return { baslik: 'Koşul (Type 2)', metin: 'Koşul kısmında V2 / were var (gerçek dışı şimdi): ana cümleye "would / could + V1" gelir.' };
      }
    }
    if (ZAMAN_YANCUMLE.test(bolum) && GELECEK.test(g)) {
      return { baslik: 'Zaman Yan Cümlesi', metin: '"when, as soon as, before, until, once" ile başlayan yan cümlede gelecek anlamı Present Simple ile verilir; burada "will" kullanılmaz.' };
    }

    // 4. Zaman ifadeleri
    if (/\bby the time\b/i.test(g)) {
      const zaman = (g.match(/by the time\b([^,]*)/i) || [])[1] || '';
      const gelecek = /\b(is|are|am|has|have|does|do)\b/i.test(zaman) || GELECEK.test(g) || (!GECMIS_FIIL.test(zaman) && /\b\w+s\b/.test(zaman));
      return gelecek
        ? { baslik: 'By the time + Gelecek', metin: '"By the time" gelecekteki bir ana işaret ediyor. O ana kadar bitmiş olacak eylem için Future Perfect (will have + V3 / will have been V-ing) yapısını seç.' }
        : { baslik: 'By the time + Geçmiş', metin: '"By the time" geçmiş zamanla (V2) kullanılmış. O andan DAHA ÖNCE tamamlanmış eylem için Past Perfect (had + V3) ara.' };
    }

    // 5. İkili bağlaçlar ve karşılaştırma
    if (/\bneither\b/i.test(g) && /\bnor\b/i.test(g)) {
      return { baslik: 'Neither ... nor Uyumu', metin: '"Neither ... nor" yapısında fiil, "nor" kelimesinden sonra gelen (yakındaki) özneye göre tekil ya da çoğul çekilir.' };
    }
    if (/\beither\b/i.test(g) && /\bor\b/i.test(g)) {
      return { baslik: 'Either ... or Uyumu', metin: '"Either ... or" yapısında fiil, "or" kelimesinden sonra gelen özneye göre çekilir.' };
    }
    if (/\bnot only\b/i.test(g) || sikSay(s, /^but (also|\w+ also)\b/) >= 1) {
      return { baslik: 'Not only ... but also', metin: '"Not only" cümle başındaysa ardından devrik yapı gelir; eşi "but (...) also" kalıbıdır. İki taraf dilbilgisi olarak paralel olmalı.' };
    }
    if (/^the\s+(more|less|fewer|\w+er)\b/i.test(g) && /,/.test(g)) {
      return { baslik: 'Çift Karşılaştırma', metin: '"The + -er / more ..., the + -er / more ..." (ne kadar ..., o kadar ...) kalıbı: virgülden sonra da "the + comparative" gelmeli.' };
    }
    if (sikSay(s, /\b(more|most|less|least|\w+er than|\w+est|as \w+ as)\b/) >= 2) {
      return { baslik: 'Karşılaştırma', metin: '"than" varsa comparative (-er / more), "the ... of / in" varsa superlative (-est / most), "as ... as" varsa sıfatın yalın hali gelir.' };
    }

    // 6. Şıklara bakarak yapı tespiti
    if (ayniKok(siklar)) return { baslik: 'Kelime Türü', metin: kelimeTuruIpucu(g) };
    if (sikSay(s, /^(however|therefore|consequently|nevertheless|nonetheless|whereas|conversely|moreover|furthermore|in addition|similarly|for (instance|example)|although|though|even though|even if|unless|despite|in spite of|because( of)?|due to|owing to|since|as|while|meanwhile|instead( of)?|thus|hence|so( that)?|in order to|in case|as if|as though|provided( that)?|as long as|otherwise|yet|but|and|or)$/) >= 2) {
      return { baslik: 'Bağlaç Seçimi', metin: 'Şıklar bağlaç. Önce iki kısım arasındaki ilişkiyi belirle: zıtlık mı (although, however), sebep–sonuç mu (because, therefore), ekleme mi (moreover)? Sonra arkasından cümle mi (although) isim mi (despite) geldiğine bak.' };
    }
    if (sikSay(s, /^((\w+ )?of )?(who|whom|which|whose|that|where|when|why)$/) >= 2) {
      const virgul = /,\s*_{2,}/.test(g);
      return { baslik: 'İlgi Zamiri (Relative Clause)', metin: `Boşluktan önceki isme bak: insan için who/whom, nesne/kavram için which, yer için where, sahiplik için whose.${virgul ? ' Boşluktan önce virgül var: "that" kullanılamaz.' : ''}` };
    }
    if (kisa && sikSay(s, /^(in|on|at|to|for|from|with|by|of|into|onto|over|under|between|among|about|against|through|during|within|without|towards?)$/) >= 2) {
      return { baslik: 'Edat (Preposition)', metin: 'Boşluktan önceki fiil/sıfatın hangi edatla kullanıldığını (eşdizim) hatırla. Zamanda: saatlerde "at", günlerde "on", ay/yılda "in".' };
    }
    if (sikSay(s, /\b(must|should|might|may|could|can't|cannot|couldn't|needn't|have to|had to|ought to|would)\s+(have|not have)\b/) >= 2) {
      return { baslik: 'Geçmişe Dair Kip', metin: 'Kesinlik derecesine bak: "must have V3" kesin çıkarım, "can\'t have V3" imkânsızlık, "might / could have V3" olasılık, "should have V3" yapılmamış bir şeye pişmanlık/eleştiri.' };
    }
    if (sikSay(s, /^(must|should|might|may|could|can|can't|cannot|needn't|need|have to|has to|had to|ought to|would|mustn't|don't have to)\b/) >= 2) {
      return { baslik: 'Kip (Modal) Seçimi', metin: 'Cümlenin anlamına bak: zorunluluk (must / have to), gereksizlik (don\'t have to / needn\'t), yasak (mustn\'t), tavsiye (should), olasılık (may / might / could).' };
    }
    if (kisa && sikSay(s, /^(it|its|it's|them|they|their|theirs|him|he|his|her|hers|she|us|we|our|ours|me|i|my|mine|you|your|yours|themselves|itself|himself|herself|ourselves|myself|yourself)$/) >= 2) {
      return { baslik: 'Zamir Seçimi', metin: 'Zamirin yerini tuttuğu ismi bul: tekil mi çoğul mu, insan mı nesne mi? Boşluk fiilden önce özne (they), fiilden sonra nesne (them), isimden önce iyelik (their) ister.' };
    }
    if (kisa && sikSay(s, /^(this|that|these|those|much|many|few|a few|little|a little|some|any|each|every|several|most|all|both|either|neither|no|none|another|other|others)$/) >= 2) {
      return { baslik: 'Belirleyici / Miktar', metin: 'Boşluktan sonraki isme bak: tekil mi çoğul mu, sayılabilir mi sayılamaz mı? (many / few: sayılabilir, much / little: sayılamaz).' };
    }
    if (sikSay(s, /^(to\s+(have\s+)?\w+|\w+ing|having\s+\w+)$/) >= 2) {
      return { baslik: 'Gerund / Infinitive', metin: 'Boşluktan önceki kelimeye bak: edatlardan (in, of, for, without) sonra V-ing, amaç bildirirken ve sıfatlardan sonra "to + V1" gelir.' };
    }
    const pasifSay = sikSay(s, /\b(is|are|was|were|be|been|being)\s+\w+(ed|en|wn|lt|ne|ut)\b/);
    if (kisa && pasifSay >= 1 && pasifSay < s.length) {
      return { baslik: 'Etken mi Edilgen mi?', metin: 'Şıklarda etken ve edilgen (be + V3) yapılar karışık. Özne işi yapıyor mu, yoksa iş özneye mi yapılıyor? Boşluktan sonra nesne yoksa edilgen ağır basar.' };
    }

    // 7. Boşluğun bulunduğu yan cümledeki zaman ifadeleri (cümle tamamlamada boşluk zaten
    //    ayrı bir yan cümledir; oradaki zarflar boşluğun zamanını göstermez)
    if (tamamlama) return null;
    if (/\balready\b/i.test(bolum) && /\b(when|before|by)\b/i.test(g)) {
      return { baslik: 'Öncelik Sırası (already)', metin: 'Geçmişteki bir olay olduğunda diğeri "already" (çoktan) bitmişti: önce olan eylem için Past Perfect (had + V3) ara.' };
    }
    if (/\b(for\s+(over\s+|more than\s+|almost\s+|nearly\s+|about\s+)?(\d+|two|three|four|five|six|ten|several|many|a few|the (past|last))\s+\w+|since\s+(\d{4}|last|then|childhood|january|february|march|april|may|june|july|august|september|october|november|december|monday|the (age|start|beginning))|so far|up to now|until now|recently|lately|ever since)\b/i.test(bolum)) {
      return { baslik: 'Süreç İpucu (for / since)', metin: 'Boşluğun bulunduğu cümlede "for + süre / since + başlangıç" var: bir ana kadar süren durum için Perfect zaman (have / has / had + V3 ya da been + V-ing) ara. Olay geçmişte tamamen bitmişse Simple Past da olabilir; diğer cümlelere bak.' };
    }
    if (/\b(yesterday|ago|last\s+(week|month|year|night|summer|winter|semester|term)|in\s+(1[5-9]\d\d|20[0-2]\d))\b/i.test(bolum)) {
      return { baslik: 'Geçmiş Zaman (Simple Past)', metin: 'Boşluğun bulunduğu cümlede bitmiş, belirli bir geçmiş zaman ifadesi var ("ago, yesterday, last ..."). Present Perfect yerine Simple Past (V2) kullanılır.' };
    }
    if (/\b(tomorrow|next\s+\w+|in the coming|over the next|in (two|three|a few|\d+) (days|weeks|months|years))\b/i.test(bolum.replace(/\bnext (to|door)\b/gi, ''))) {
      return { baslik: 'Gelecek Zaman', metin: 'Boşluğun bulunduğu cümlede gelecek zaman ifadesi var. Geçmiş zaman şıklarını ele; will / be going to ya da planlanmışsa Present Continuous ara.' };
    }
    if (/\b(every\s+(day|week|month|year|morning|evening|night|summer|semester|\w+day)|always|usually|often|normally|generally|regularly|rarely|never|sometimes|each\s+(year|day|week|semester))\b/i.test(bolum)) {
      return { baslik: 'Geniş Zaman (Simple Present)', metin: 'Boşluğun bulunduğu cümlede alışkanlık/tekrar zarfı var ("every, always, usually"). Geniş zaman kullan; özne tekilse fiilde "-s" takısını kontrol et.' };
    }
    if (/\b(now|right now|at the moment|currently|at present|look!|listen!)\b/i.test(bolum) && sikSay(s, /\w+ing\b/) >= 1 && fiilBicimleri(siklar)) {
      return { baslik: 'Şimdiki Zaman', metin: 'Boşluğun bulunduğu cümlede "now / at the moment" var: şu anda süren eylem için Present Continuous (am / is / are + V-ing) ara.' };
    }
    if (/\b(although|even though|though|whereas)\b/i.test(g)) {
      return { baslik: 'Zıtlık Bağlacı', metin: 'Cümlede zıtlık bağlacı var; iki yargı anlamca birbirine karşıt olmalı. Zıtlığı bozan ya da aynı yönde devam eden şıkları ele.' };
    }
    if (/\b(despite|in spite of)\b/i.test(g)) {
      return { baslik: 'Despite / In spite of', metin: '"Despite / In spite of" arkasından tam cümle değil, isim öbeği ya da V-ing gelir (ya da "the fact that + cümle").' };
    }
    return null;
  }

  // ---- Cümle Tamamlama ----
  function tamamlamaAnaliz(soru, siklar) {
    const g = govdeAyikla(soru);
    const basta = /^_{2,}/.test(g);
    if (/^(although|even though|though|despite|in spite of|while|whereas|much as|however \w+|no matter)\b|^\w+ as \w+ (is|was|are|were|seems?|seemed|may|might)\b/i.test(g)) {
      return { baslik: 'Tamamlama · Zıtlık', metin: 'Verilen kısım zıtlık bildiriyor: boşluğa beklenenin TERSİNİ söyleyen ana cümle gelir. İlk kısımla aynı yönde devam eden ya da "so / because" ile bağlanan şıkları ele.' };
    }
    if (/^(because|since|as|due to|owing to|given (that)?|now that|seeing that)\b/i.test(g)) {
      return { baslik: 'Tamamlama · Sebep–Sonuç', metin: 'Verilen kısım bir sebep bildiriyor: boşluğa bu sebebin mantıklı SONUCU gelir. Sebeple çelişen ya da konuyu değiştiren şıkları ele.' };
    }
    if (/^(had|were|should)\b[^,]{3,},/i.test(g) || /^(if|unless|provided|as long as|only if|in case)\b/i.test(g)) {
      return grammarAnaliz(soru, siklar, true) || { baslik: 'Tamamlama · Koşul', metin: 'Koşul kısmının zamanına bak ve ana cümleyi buna göre seç: V1 → will, V2 / were → would, had + V3 → would have + V3.' };
    }
    if (/^(not until|only (after|when|if|by|then|once)|hardly|scarcely|no sooner|seldom|rarely|never|little|under no|on no|not once|so \w+|such)\b/i.test(g)) {
      return { baslik: 'Tamamlama · Devrik Yapı', metin: 'Cümle olumsuz/vurgulu bir ifadeyle başlıyor: boşluktaki ana cümle devrik olmalı (yardımcı fiil + özne). "No sooner"ın eşi "than", "Hardly"nin eşi "when" olur.' };
    }
    if (/^not only\b/i.test(g)) {
      return { baslik: 'Tamamlama · Not only', metin: '"Not only ..." ile başlayan cümle "but (...) also" ile tamamlanır.' };
    }
    if (/^the\s+(more|less|fewer|\w+er)\b/i.test(g)) {
      return { baslik: 'Tamamlama · Çift Karşılaştırma', metin: '"The + -er ..., the + -er ..." kalıbı: boşluk da "the + comparative" ile başlamalı.' };
    }
    if (/\b(so|such)\b[^_]*_{2,}\s*\.?$/i.test(g) && !/\bso that\b/i.test(g)) {
      return { baslik: 'Tamamlama · So / Such ... that', metin: 'Cümlede "so + sıfat / such + isim" var: boşluk "that + sonuç" ile başlamalı ve bu yoğunluğun mantıklı sonucunu vermeli.' };
    }
    if (/\btoo\b[^_]*_{2,}/i.test(g)) {
      return { baslik: 'Tamamlama · Too ... to', metin: '"too + sıfat" olumsuz sonuç verir: boşluk "to + V1" (ya da "for ... to") ile ... yapılamayacağını söylemeli.' };
    }
    if (/,\s*_{2,}\s*,/.test(g)) {
      return { baslik: 'Tamamlama · Virgüllü Ara Cümle', metin: 'Boşluk iki virgül arasında: isme ek bilgi veren ilgi cümlesi gelir (insan için who, nesne için which). Virgüllü yapıda "that" kullanılmaz.' };
    }
    const baglac = (g.match(/\b(because|so that|in order to|although|unless|if|when|while|since|until|before|after|as soon as|in case|as if|as though)\s+_{2,}/i) || [])[1];
    if (baglac) {
      return { baslik: 'Tamamlama · Bağlaçtan Sonra', metin: `Boşluk "${baglac}" bağlacından sonra geliyor: bu bağlacın kurduğu ilişkiye (zaman, sebep, amaç, koşul, zıtlık) uyan ve ana cümleyle zaman uyumu tutan şıkkı seç.` };
    }
    if (/,\s*_{2,}\s*\.?$/.test(g)) {
      return { baslik: 'Tamamlama · Mantık Bağı', metin: 'Virgülden sonraki kısım ilk yarıyla mantıklı bir bağ kurmalı: sonuç (so), zıtlık (but), ek bilgi (and / which). Önce ilk yarıda ne anlatıldığını Türkçe özetle, sonra konuyu değiştiren şıkları ele.' };
    }
    if (basta) {
      return { baslik: 'Tamamlama · Yan Cümle', metin: 'Boşluk cümlenin başında: verilen ana cümleyle anlamca bağ kuran yan cümleyi seç. Önce ilişkiyi belirle (zaman, sebep, zıtlık, koşul), sonra zaman uyumunu kontrol et.' };
    }
    return grammarAnaliz(soru, siklar, true) || {
      baslik: 'Tamamlama · Zaman Uyumu',
      metin: 'Verilen kısmın zamanına uy: geçmişte anlatılan bir cümle genellikle geçmiş zamanla tamamlanır. Konuyu değiştiren ya da yeni özne getiren şıkları ele.',
    };
  }

  // ---- Kelime ----
  function vocabularyAnaliz(soru, siklar) {
    const g = govdeAyikla(soru);
    if (ayniKok(siklar)) return { baslik: 'Kelime Türü', metin: kelimeTuruIpucu(g) };
    const once = ((g.match(/([A-Za-z']+)\s+_{2,}/) || [])[1] || '').toLowerCase();
    const sonra = ((g.match(/_{2,}\s+([A-Za-z']+)/) || [])[1] || '').toLowerCase();
    const edatlar = new Set(['to', 'of', 'with', 'from', 'for', 'in', 'on', 'at', 'about', 'into', 'over', 'against', 'by', 'up', 'out', 'off']);

    let turIpucu = '';
    if (['have', 'has', 'had', 'been'].includes(once)) turIpucu = `Boşluk "${once}" yardımcı fiilinden sonra: fiilin 3. hali (V3) gerekiyor. `;
    else if (['very', 'more', 'most', 'quite', 'extremely', 'highly', 'so', 'too', 'remains', 'became', 'seems', 'proved', 'remarkably'].includes(once)) turIpucu = 'Boşlukta bir sıfat aranıyor. ';
    else if (['a', 'an', 'the', 'this', 'these', 'their', 'its', 'our', 'his', 'her', 'my', 'your'].includes(once)) turIpucu = 'Boşlukta isim (ya da isimden önce sıfat) gerekiyor. ';
    else if (['to', 'can', 'could', 'will', 'would', 'must', 'should', 'may', 'might'].includes(once)) turIpucu = 'Boşlukta yalın fiil aranıyor. ';

    if (sonra && edatlar.has(sonra)) {
      return { baslik: 'Kelime · Eşdizim', metin: `${turIpucu}Boşluktan hemen sonra "${sonra}" geliyor: bu kelimeyle birlikte kullanılan (eşdizimli) şıkkı seç.` };
    }
    if (/\b(although|however|despite|but|yet|whereas|nevertheless|instead|rather than|unlike)\b/i.test(g)) {
      return { baslik: 'Kelime · Zıtlık İpucu', metin: `${turIpucu}Cümlede zıtlık var: boşluğa diğer taraftaki ifadenin TERSİ anlamda bir kelime gelir.` };
    }
    if (/\b(because|so|therefore|as a result|since|due to|which means)\b/i.test(g)) {
      return { baslik: 'Kelime · Sebep–Sonuç', metin: `${turIpucu}Cümlede sebep–sonuç bağı var: boşluktaki kelime diğer kısımla mantıklı bir neden ya da sonuç oluşturmalı.` };
    }
    const benzerYazim = siklar.filter((x) => /^[a-z-]+$/i.test(x)).map((x) => x.toLowerCase().slice(0, 2));
    if (benzerYazim.length >= 3 && new Set(benzerYazim).size === 1) {
      return { baslik: 'Kelime · Benzer Yazım', metin: `${turIpucu}Şıklar birbirine çok benziyor (aynı harflerle başlıyor). Her birini cümleye koyup anlamı kontrol et; yalnızca biri cümlenin konusuna uyar.` };
    }
    if (turIpucu) {
      return { baslik: 'Kelime (Vocabulary)', metin: `${turIpucu}Cümlenin konusunu belirle, anlamca uymayan şıkları ele.` };
    }
    return { baslik: 'Kelime (Vocabulary)', metin: 'Önce cümlenin ne anlattığını Türkçe özetle, sonra boşluğa Türkçe bir kelime koy. O anlamı karşılayan şıkkı seç; yazımı benzer ama anlamı farklı şıklara dikkat et.' };
  }

  // ---- Yakın Anlam (Restatement) ----
  function restatementAnaliz(soru) {
    const g = govdeAyikla(soru);
    const r = (baslik, metin) => ({ baslik: 'Restatement · ' + baslik, metin });
    if (/\?["”]\s*,?\s*(\w+\s+){1,3}(asked|wondered|wanted to know|inquired)\b|\b(asked|wondered)\b[^"“]*["“][^"”]+\?/i.test(g)) {
      return r('Dolaylı Soru', 'Tırnaklı bir soru dolaylı anlatıma çevriliyor: evet/hayır sorusunda "if / whether", zamanlar bir derece geçmişe kayar (has done → had done) ve soru sırası düz cümle sırasına döner.');
    }
    if (/[.!,]["”]\s*,?\s*(\w+\s+){1,3}(said|told|asked|explained|replied|warned|advised|suggested|promised|insisted)\b|\b(said|told \w+|asked \w+),?\s*["“]/i.test(g)) {
      return r('Dolaylı Anlatım', 'Tırnaklı söz aktarılıyor: zaman bir derece geçmişe kayar, "I / you / here / tomorrow" gibi ifadeler değişir. Emir ve ricalar "told / asked + to V1" olur.');
    }
    if (/^(people|they|experts|scientists|many|some)\s+(say|said|believe|believed|think|thought|report|reported|claim|claimed|know|knew|expect)\b|\bit is (said|believed|thought|reported|claimed|known|widely believed)\b/i.test(g)) {
      return r('Edilgen Haber', '"People say that ..." = "... is said to ...". Olay söyleme anıyla aynı zamandaysa "to + V1", daha önceyse "to have + V3" olur.');
    }
    if (/^(not until|only (after|when|if|by|then|once)|hardly|scarcely|no sooner|seldom|rarely|never|little|under no|on no|not once|so \w+ (was|were|is|are|did))\b/i.test(g)) {
      return r('Devrik Yapı', 'Devrik cümlenin düz halini kur: "Not until X did Y" = "Y ancak X\'ten sonra oldu", "Hardly ... when" = "... olur olmaz". Olayların sırasını değiştiren şıkları ele.');
    }
    if (/\b(as soon as|the moment|immediately after)\b/i.test(g)) {
      return r('Hemen Ardından', '"As soon as / The moment" = "Hardly / No sooner had ... (when / than)". Olayların sırasını ve zaman uyumunu koruyan şıkkı ara.');
    }
    if (/\bnot until\b|\b(didn't|did not|wasn't|weren't)\b[^.]*\buntil\b/i.test(g)) {
      return r('Not until', '"... until X olmadı" = "Ancak X\'ten sonra oldu" = "Only when / Not until X did ...". Olayın gerçekleşme anını kaydırmayan şıkkı seç.');
    }
    if (/\b(wish|regret|it'?s a pity|if only|it was a mistake to|shame)\b/i.test(g)) {
      return r('Pişmanlık / Dilek', 'Geçmişe pişmanlık "wish / if only + had V3" ya da "should (not) have V3" ile anlatılır. Olumlu–olumsuz yönü ters çevirmeye dikkat et.');
    }
    if (/\b(didn't|did not|wasn't|weren't|couldn't|hadn't)\b[^.]*\b(so|therefore|because|as a result)\b|\b(so|because)\b[^.]*\b(didn't|did not|wasn't|weren't|couldn't|lost|missed|failed)\b/i.test(g)) {
      return r('Gerçek Dışı Koşul', 'Gerçekte olmuş bir olay koşula çevriliyor: olumlu/olumsuz yön TERSİNE döner. Geçmiş için "If ... had (not) + V3, ... would (not) have + V3".');
    }
    if (/\bunless\b/i.test(g)) {
      return r('Unless', '"Unless" = "If ... not". Olumlu–olumsuz yönü karıştırmadan aynı şartı veren şıkkı bul.');
    }
    if (/\b(as long as|provided that|only if|on condition that)\b|\bif\b/i.test(g)) {
      return r('Koşul', 'Şart–sonuç yönünü koru: hangisi şart, hangisi sonuç? Şartı sonuçla yer değiştiren ya da "sadece ... olursa" vurgusunu kaybeden şıkları ele.');
    }
    if (/\btoo\s+\w+\s+(for|to)\b|\b(not|isn't|wasn't|aren't|weren't)\s+\w+\s+enough\b|\benough\b/i.test(g)) {
      return r('Too / Enough', '"too + sıfat" = "not + zıt sıfat + enough" (too short = not long enough). Sıfatı ve olumsuzluğu birlikte çevir.');
    }
    if (/\bso\s+\w+\s+that\b|\bsuch\s+(a|an)?\s*\w+[\w\s]*\bthat\b/i.test(g)) {
      return r('So / Such ... that', '"so + sıfat + that" = "such + (a) + sıfat + isim + that" = "So + sıfat + was ... that" (devrik). Sonucu koruyan şıkkı seç.');
    }
    if (/\b(it'?s|it is|it was) (possible|likely|probable|certain|clear|obvious|impossible)\b|\b(perhaps|maybe|probably|i'?m sure|surely|no doubt)\b/i.test(g)) {
      return r('Olasılık / Çıkarım', 'Kesinlik derecesini koru: "possible / maybe" = may / might (have), "certain / I\'m sure" = must (have), "impossible" = can\'t (have). Geçmiş için "have + V3".');
    }
    if (/\b(never|n't ever)\b[^.]*\bsuch\b|\bthe (most|best|worst|least|\w+est)\b|\b\w+er than\b|\bas \w+ as\b/i.test(g)) {
      return r('Karşılaştırma', '"I\'ve never seen such a ... " = "This is the most ... I\'ve ever seen". Karşılaştırmanın yönünü (daha çok / daha az) ters çevirmeyen şıkkı seç.');
    }
    if (/\b(has|have|had|is|are|was|were)\s+(being|been)\b|\bby\s+(a|an|the)\s+\w+/i.test(g) || /^(someone|somebody|they|people|engineers|the \w+)\s+\w+(ed|s)\s+(the|a|an)\b/i.test(g)) {
      return r('Etken–Edilgen', 'Etken cümle edilgene (ya da tersine) çevriliyor olabilir: zaman aynı kalmalı (is inspecting → is being inspected), işi yapan "by" ile gelir. Zamanı değiştiren şıkları ele.');
    }
    if (/\b(used to|no longer|not any more|anymore|any longer)\b/i.test(g)) {
      return r('Alışkanlık', '"used to" = geçmişte olup artık olmayan durum = "no longer / not any more". Şimdiki durumu yanlış anlatan şıkları ele.');
    }
    if (/\b(ago|started|began|since|for \d+|for (two|three|four|five|ten|several|many) \w+)\b/i.test(g)) {
      return r('Süre Dönüşümü', '"... years ago started" = "have been ... for ... years" = "It is ... years since ...". Süreyi ve zamanı aynı tutan şıkkı seç.');
    }
    if (/^(what|all)\b[^,]*\b(is|was)\b|^it (is|was)n?'?t?\s+[^,]*\bthat\b|\bthe only thing\b/i.test(g)) {
      return r('Vurgulu Yapı', 'Vurgulu yapıyı ("What I need is ...", "It was X that ...") düz cümleye çevir; vurgulanan öğenin değişmediği şıkkı seç.');
    }
    if (/\b(although|even though|though|despite|in spite of|however|nevertheless|much as|whereas|while)\b|^\w+ as \w+ (is|was|are|were|seems?|seemed)\b/i.test(g)) {
      return r('Zıtlık', 'Zıtlığın iki tarafını da koruyan şıkkı ara ("Although A, B" = "A; nevertheless, B" = "Despite A, B"). Zıtlığı sebep–sonuca çeviren şıkları ele.');
    }
    if (/\b(because|since|due to|owing to|therefore|as a result|consequently|so)\b/i.test(g)) {
      return r('Sebep–Sonuç', 'Hangisi sebep, hangisi sonuç? Yönü tersine çeviren şıkları ele ("A because B" = "B, so A" = "Due to B, A").');
    }
    if (/\b(must|have to|has to|should|ought to|needn't|don't have to|mustn't|not allowed|forbidden)\b/i.test(g)) {
      return r('Kip Anlamı', 'Zorunluluk, yasak, tavsiye ve gereksizlik derecesini koru: "mustn\'t" (yasak) ile "don\'t have to" (gerek yok) aynı değildir.');
    }
    return null;
  }

  // ---- Okuma ----
  function readingAnaliz(soru) {
    const q = etiketAyikla(soru);
    const low = q.toLowerCase();
    const r = (baslik, metin) => ({ baslik: 'Okuma · ' + baslik, metin });
    if (/\b(not true|except|false|not mentioned|not stated|incorrect|least likely|does not)\b/.test(low)) {
      return r('Olumsuz Detay', 'Parçada GEÇMEYEN ya da ters söylenen tek şıkkı arıyorsun. Diğer şıkları parçada tek tek bulup ele.');
    }
    if (/\b(main (idea|point|purpose|topic|argument|message)|best title|primarily (about|concerned)|(passage|text|paragraph|author|writer) (mainly|mostly|chiefly)|mainly (about|argue|discuss|concerned|deal)|mostly about|central (idea|theme)|best summari[sz]es|primary purpose)\b/.test(low)) {
      return r('Ana Fikir', 'Yalnızca tek bir örneği ya da tek ayrıntıyı anlatan dar şıkları ele. Parçanın tamamını kapsayan, ilk ve son cümledeki mesajla uyuşan şıkkı seç.');
    }
    if (/\bwhy (does|did|do) the (author|writer|passage|text)\b|\b(purpose of|in order to|to illustrate|as an example of)\b/.test(low)) {
      return r('Yazarın Amacı', 'Yazarın bu bilgiyi neden verdiğini sor: bir fikri örneklemek mi, karşı çıkmak mı, açıklamak mı? Bilginin geçtiği cümlenin hemen önündeki genel fikre bak.');
    }
    if (/\b(supported by|support|infer|inferred|imply|implied|suggests?|conclu(de|ded|sion)|can be understood|would (most likely )?agree|most likely)\b/.test(low)) {
      return r('Çıkarım', 'Cevap parçada aynı kelimelerle yazmaz ama bilgiden kesin çıkar. "always, never, all, completely, no effect at all" gibi aşırı genelleme yapan ve parçanın ötesine geçen şıkları ele.');
    }
    if (/\b(refers? to|the word "?(it|this|they|these|that|those)"?)\b/.test(low)) {
      return r('Gönderme', 'Zamirin bir önceki cümlesine dön: tekil/çoğul ve anlam uyumuna göre hangi ismin yerini tuttuğunu bul.');
    }
    if (/\b(closest in meaning|synonym|the (word|phrase|expression)|means?\b|meaning of)\b/.test(low)) {
      return r('Bağlamdan Kelime', 'Kelimeyi parçadaki cümlesinden çıkar, yerine şıkları tek tek koy. Cümlenin akışını ve tonunu bozmayan şık doğrudur.');
    }
    if (/\b(attitude|tone)\b|\b(author|writer)('s)?\b.*\b(feel|feels|view|opinion|think|thinks)\b/.test(low)) {
      return r('Yazarın Tutumu', 'Yazarın kullandığı sıfat ve zarflara bak: eleştirel mi, tarafsız mı, destekleyici mi? Aşırı duygusal şıklar genellikle yanlıştır.');
    }
    if (/\b(which word best describes|best describes|which statement)\b/.test(low)) {
      return r('Genel Değerlendirme', 'Parçadaki anahtar sonucu kendi cümlenle özetle, sonra bu özete en yakın şıkkı seç. Parçada geçmeyen yargılar içeren şıkları ele.');
    }
    const kw = anahtarKelimeler(q.replace(/^(how|what|why|when|where|who|which|according to the passage),?/i, ''), 3);
    if (/^(when|in (what|which) year|how (many|much|long|often|old))\b/.test(low)) {
      return r('Sayı / Zaman Detayı', `Parçada sayı ve tarihleri tara${kw.length ? ` ("${kw.join(', ')}" ifadelerinin yakınında)` : ''}. Benzer sayılar içeren şıklara dikkat: tam olarak sorulan olaya ait olanı seç.`);
    }
    if (/^why\b/.test(low)) {
      return r('Sebep Detayı', `Parçada${kw.length ? ` "${kw.join(', ')}" ifadelerinin geçtiği` : ' ilgili'} cümleyi bul; çevresindeki "because, so, since, as a result, which is why" gibi sebep bildiren ifadelere odaklan.`);
    }
    if (kw.length) {
      return r('Detay Sorusu', `Parçada "${kw.join(', ')}" ifadelerinin geçtiği cümleyi bul. Doğru şık genellikle o cümlenin farklı kelimelerle söylenmiş halidir; parçada olmayan ek bilgi içeren şıkları ele.`);
    }
    return null;
  }

  // Yardım düzeyi: gerçek sınav provası (tam deneme) sırasında yalnızca soru tipine göre
  // genel taktik verilir; pratikte ve okul denemelerinde soruya özel ipucu gösterilir.
  function yardimModu(el) {
    if (el && el.closest && el.closest('#full-exam-overlay')) return 'deneme';
    return 'tam';
  }

  function soruAnalizEt(el, turAdi) {
    const k = turAnahtar(turAdi);
    const { soru, siklar, acikCozum } = soruMetniCikar(el);

    // Zaten çözülmüş/açıklaması görünen soru kartlarında gerçek çözüm notunu özetle
    if (acikCozum && ['grammar','vocabulary','reading','restatement','cloze test','sentence completion','paragraph completion','dialogue','use of english','irrelevant sentence','sentence insertion','error identification','word formation','translation','practice card','mistake card','listening','listening while','listening note','reading task','reading short','reading matching'].includes(k)) {
      return {
        baslik: k === 'mistake card' ? 'Hata Çözüm Özeti' : 'Çözüm Özeti',
        metin: kisaMetin(acikCozum, 220),
      };
    }

    if (!soru) return null;
    if (yardimModu(el) === 'deneme') return null; // sabit genel taktik devreye girer

    if (['grammar','use of english','practice card','path quiz'].includes(k)) {
      const g = grammarAnaliz(soru, siklar);
      if (g) return g;
    }
    if (k === 'cloze test') {
      const c = grammarAnaliz(soru, siklar) || vocabularyAnaliz(soru, siklar);
      if (c) return { baslik: c.baslik.startsWith('Kelime') ? c.baslik : 'Boşluklu Parça · ' + c.baslik, metin: c.metin + ' Boşluğun bulunduğu cümleyi, önceki cümleyle birlikte oku.' };
    }
    if (k === 'sentence completion') {
      const t = tamamlamaAnaliz(soru, siklar);
      if (t) return t;
    }
    if (k === 'vocabulary') {
      const v = vocabularyAnaliz(soru, siklar);
      if (v) return v;
    }
    if (k === 'restatement') {
      const r = restatementAnaliz(soru);
      if (r) return r;
    }
    if (k === 'reading' || k === 'reading task') {
      const rd = readingAnaliz(soru);
      if (rd) return rd;
    }
    if (k === 'word formation') {
      return { baslik: 'Kelime Türetme', metin: kelimeTuruIpucu(govdeAyikla(soru)) };
    }
    if (k === 'sentence insertion') {
      const m = soru.match(/Sentence:\s*['"]([^'"]+)['"]/i);
      if (m) {
        const cumle = m[1];
        if (/\b(for example|for instance)\b/i.test(cumle)) {
          return { baslik: 'Cümle Yerleştirme · Örnek', metin: 'Verilen cümle "For example / For instance" ile örnek veriyor; kendisinden hemen önce genel bir fikir/iddia olmalı.' };
        }
        if (/\b(however|nevertheless|on the other hand|but)\b/i.test(cumle)) {
          return { baslik: 'Cümle Yerleştirme · Zıtlık', metin: 'Verilen cümlede zıtlık bağlacı var; kendisinden önce bunun tersini söyleyen cümleyi bulup hemen arkasına koy.' };
        }
        if (/\b(after that|then|finally|later|next)\b/i.test(cumle)) {
          return { baslik: 'Cümle Yerleştirme · Sıra', metin: 'Cümledeki zaman sırası ifadesi ("After that / Then") önceki adımın hemen ardından gelmesi gerektiğini gösterir.' };
        }
        if (/\b(this|these|such|they|it)\b/i.test(cumle)) {
          return { baslik: 'Cümle Yerleştirme · Zamir', metin: 'Verilen cümledeki işaret zamirinin (this / these / such) gönderme yaptığı kavramın geçtiği cümlenin hemen arkasına koy.' };
        }
      }
    }
    if (k === 'translation') {
      if (/\bthere (is|are|was|were)\b/i.test(soru)) {
        return { baslik: 'Çeviri · There is/are', metin: '"There is / are" yapısının Türkçesi "var"dır. Önce "var" yüklemini ve sayıları/miktarları eşleştir.' };
      }
      if (/\b(every\s+\w+|always|usually)\b/i.test(soru)) {
        return { baslik: 'Çeviri · Geniş Zaman', metin: 'İngilizce cümlede düzenli/geniş zaman var; Türkçede "-r / -ar / -er" geniş zaman yüklemiyle biten şıkkı eşleştir.' };
      }
      if (/\b(yesterday|ago|last\s+\w+)\b/i.test(soru)) {
        return { baslik: 'Çeviri · Geçmiş Zaman', metin: 'Cümlede geçmiş zaman zarfı var; Türkçede "-di / -dı" geçmiş zaman yüklemi ve zaman ifadesini birebir eşleştir.' };
      }
    }
    if (k === 'error identification') {
      if (/\b(in|on)\s+\w*\s*o'clock\b|\bin\s+night\b/i.test(soru)) {
        return { baslik: 'Hata Bulma · Zaman Edatı', metin: 'Zaman ifadelerinin önündeki edatları kontrol et: saatlerde "at", günlerde "on", ay ve yıllarda "in" kullanılır.' };
      }
      if (/\b(students|people|children|researchers|results)\b.+\b(is|was|has)\b/i.test(soru)) {
        return { baslik: 'Hata Bulma · Özne–Fiil', metin: 'Öznenin tekil mi çoğul mu olduğuna bak; aradaki edat öbeği (in my class vb.) fiilin tekil/çoğul uyumunu değiştirmez.' };
      }
    }
    return null;
  }

  function eslesmeOku(el) {
    if (!el || !el.getAttribute) return null;
    const ham = (el.getAttribute('data-hamur') || '').trim();
    const baslikAttr = (el.getAttribute('data-hamur-baslik') || '').trim();
    const turAttr = (el.getAttribute('data-hamur-tur') || '').trim();
    const sabit = sozlukBul(turAttr);

    if (ham) {
      const ayir = ham.indexOf('|');
      if (ayir > 0 && !baslikAttr) {
        return { el, baslik: ham.slice(0, ayir).trim(), metin: ham.slice(ayir + 1).trim() };
      }
      return { el, baslik: baslikAttr || sabit?.baslik || 'Soru Yardımı', metin: ham };
    }
    if (turAttr) {
      const dinamik = soruAnalizEt(el, turAttr);
      if (dinamik) {
        return { el, baslik: baslikAttr || dinamik.baslik, metin: dinamik.metin };
      }
    }
    if (sabit) {
      return { el, baslik: baslikAttr || sabit.baslik, metin: sabit.metin };
    }
    return null;
  }

  function baslat(turlar) {
    let tur = null, adimlar = [], durdu = false, gizli = true, disarida = 0, soru = false, sakla = 0;
    let serbest = null; // sürükle-bırak ile anlatılan öğe { el, baslik, metin }
    let drag = null;    // aktif sürükleme durumu
    let onizlemeEl = null;
    let sonSurukle = 0;

    const sustu = () => { try { return !!sessionStorage.getItem('pk_hamur_sus'); } catch { return false; } };
    const goruldu = (ad) => { try { return !!localStorage.getItem('pk_hamur_' + ad); } catch { return true; } };
    const gorulduYap = (ad) => { try { localStorage.setItem('pk_hamur_' + ad, '1'); } catch {} };
    const gorunen = (sec) => [...document.querySelectorAll(sec)].find((el) => el.getClientRects().length);

    const style = document.createElement('style');
    style.textContent = `
      .hr-hamur{position:fixed;left:0;top:0;width:${S}px;height:${S}px;z-index:2147483000;pointer-events:none}
      .hr-tut{position:fixed;left:0;top:0;width:76px;height:64px;border:0;background:none;border-radius:50%;cursor:pointer;z-index:2147483001;user-select:none;-webkit-user-select:none}
      .hr-tut.suruklenebilir{cursor:grab;touch-action:none}
      .hr-tut.surukleniyor{cursor:grabbing;touch-action:none}
      .hr-tut:focus-visible{outline:3px solid #2ec4b6}
      .hr-etiket{position:fixed;left:0;top:0;z-index:2147483002;pointer-events:none;background:#1f7a44;color:#fff;
        font:700 12px/16px inherit;font-family:inherit;padding:5px 11px;border-radius:999px;white-space:nowrap;
        max-width:min(240px,calc(100vw - 24px));overflow:hidden;text-overflow:ellipsis;
        box-shadow:0 8px 20px -4px rgba(15,23,42,.35);transition:opacity .14s,transform .14s}
      .hr-etiket.bos{background:#475569}
      .hr-etiket.gizli{opacity:0;transform:scale(.85);visibility:hidden}
      .hr-balon{position:fixed;left:0;top:0;width:min(310px,calc(100vw - 24px));z-index:2147483002;background:#fffdf9;color:#3d2c2e;
        border-radius:26px;padding:16px 18px 14px;font:500 14.5px/21px inherit;font-family:inherit;
        box-shadow:0 14px 30px -6px rgba(61,44,46,.28),inset 0 -4px 8px rgba(61,44,46,.08);
        transition:opacity .2s,transform .25s cubic-bezier(.3,1.8,.5,1);transform-origin:50% 100%}
      .hr-balon.gizli{opacity:0;transform:scale(.6);visibility:hidden}
      .hr-balon h4{margin:0 0 4px;font-weight:700;font-size:16.5px;line-height:22px;color:#1f7a44}
      .hr-balon p{margin:0;color:#3d2c2e;min-height:42px}
      .hr-alt{display:flex;align-items:center;gap:8px;margin-top:12px}
      .hr-alt[hidden]{display:none}
      .hr-yardim{justify-content:flex-end}
      .hr-alt span{margin-right:auto;font-size:12px;color:#7a6466}
      .hr-alt button{border:0;border-radius:999px;padding:7px 14px;font-family:inherit;font-weight:700;font-size:13px;cursor:pointer;background:#ffead2;color:#3d2c2e}
      .hr-alt .ana{background:#1f7a44;color:#fff}
      .hr-isaret{outline:4px solid #4cc26b!important;outline-offset:4px}
      .hr-hedef-onizleme{outline:3px dashed #2ec4b6!important;outline-offset:4px}
      .dark .hr-balon{background:#1e293b;color:#e2e8f0}
      .dark .hr-balon p{color:#e2e8f0}
      .dark .hr-balon h4{color:#86e0a0}
      .dark .hr-alt span{color:#94a3b8}
      .dark .hr-alt button:not(.ana){background:#334155;color:#e2e8f0}
      @media print{.hr-hamur,.hr-tut,.hr-balon,.hr-etiket{display:none!important}}`;
    document.head.append(style);

    const canvas = document.createElement('canvas');
    canvas.className = 'hr-hamur';
    canvas.setAttribute('aria-hidden', 'true');
    const tut = document.createElement('button');
    tut.className = 'hr-tut';
    tut.type = 'button';
    tut.setAttribute('aria-label', 'Hamur rehber: yardım al');
    const etiket = document.createElement('div');
    etiket.className = 'hr-etiket gizli';
    etiket.setAttribute('aria-hidden', 'true');
    const balon = document.createElement('div');
    balon.className = 'hr-balon gizli';
    balon.setAttribute('role', 'dialog');
    balon.setAttribute('aria-label', 'Site rehberi');
    balon.innerHTML = `<h4></h4><p aria-live="polite"></p>
      <div class="hr-alt hr-tur"><span></span>
        <button type="button" data-k="kapat">Kapat</button><button type="button" data-k="geri">Geri</button><button type="button" class="ana" data-k="ileri">İleri</button></div>
      <div class="hr-alt hr-yardim" hidden>
        <button type="button" data-k="hayir">Hayır</button><button type="button" data-k="destek">Destek</button><button type="button" class="ana" data-k="tur">Turu göster</button></div>
      <div class="hr-alt hr-serbest" hidden>
        <span>Başka soru için sürükle</span>
        <button type="button" class="ana" data-k="kose">Köşeye dön</button></div>`;
    document.body.append(canvas, tut, etiket, balon);

    const ctx = canvas.getContext('2d');
    const dpr = Math.min(devicePixelRatio || 1, 2);
    canvas.width = canvas.height = S * dpr;
    ctx.scale(dpr, dpr);

    const h4 = balon.querySelector('h4'), p = balon.querySelector('p'), say = balon.querySelector('.hr-tur span');
    const turSatiri = balon.querySelector('.hr-tur');
    const yardimSatiri = balon.querySelector('.hr-yardim');
    const serbestSatiri = balon.querySelector('.hr-serbest');
    const turBtn = yardimSatiri.querySelector('[data-k="tur"]');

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
      const altta = r.top < 110 && r.height < 120;
      return {
        x: Math.max(50, Math.min(innerWidth - 50, r.left + Math.min(56, r.width / 2))),
        y: Math.max(90, Math.min(innerHeight - 60, altta ? r.bottom + 18 : r.top - 28)),
      };
    }

    // Alt düğme satırı: 'tur' | 'yardim' | 'serbest'
    function satir(mod) {
      turSatiri.hidden = mod !== 'tur';
      yardimSatiri.hidden = mod !== 'yardim';
      serbestSatiri.hidden = mod !== 'serbest';
    }

    function onizlemeTemizle() {
      if (onizlemeEl) {
        onizlemeEl.classList.remove('hr-hedef-onizleme');
        onizlemeEl = null;
      }
    }

    function hedefBul(x, y) {
      const liste = document.elementsFromPoint ? document.elementsFromPoint(x, y) : [];
      for (const node of liste) {
        if (!node || node === canvas || node === tut || node === etiket || node === balon || balon.contains(node)) continue;
        if (node === document.body || node === document.documentElement) continue;

        // 1. Önce açık data-hamur / data-hamur-tur özniteliği
        const isaretli = node.closest('[data-hamur], [data-hamur-tur]');
        if (isaretli && isaretli.getClientRects().length) {
          const okunan = eslesmeOku(isaretli);
          if (okunan) return okunan;
        }

        // 2. Öğrenci paneli & soru seçicileri
        for (const kural of PANEL_YARDIM) {
          const bul = node.closest(kural.sec);
          if (bul && bul.getClientRects().length) {
            const dinamik = kural.tur ? soruAnalizEt(bul, kural.tur) : null;
            const sabit = kural.tur ? sozlukBul(kural.tur) : null;
            return {
              el: bul,
              baslik: kural.baslik || dinamik?.baslik || sabit?.baslik || 'Soru Yardımı',
              metin: kural.metin || dinamik?.metin || sabit?.metin || '',
            };
          }
        }

        // 3. Panel turu adımları
        if (tur && Array.isArray(tur.adimlar)) {
          for (const adim of tur.adimlar) {
            const bul = node.closest(adim.sec);
            if (bul && bul.getClientRects().length) {
              return { el: bul, baslik: adim.baslik, metin: adim.metin };
            }
          }
        }
        break; // Üstteki gerçek içerik öğesinde eşleşme yoksa alttaki saydam kabukları tarama
      }
      return null;
    }

    function sor() {
      if (index >= 0 || serbest) return;
      soru = true;
      sakla = innerWidth < 600 ? 10 : 0;
      satir('yardim');
      // Sınav/ders katmanı açıkken panel turu düğmesini gizle (tur ana panel menüsünü anlatır).
      if (turBtn) turBtn.hidden = !!tur?.surukle && !acik('#main-content-area');
      h4.textContent = 'Merhaba!';
      p.textContent = tur?.surukle
        ? 'Beni herhangi bir sorunun üstüne sürükleyip bırak, kısaca anlatayım!'
        : 'Yardıma ihtiyacın var mı?';
      p.setAttribute('aria-label', p.textContent);
      if (!gizli) balon.classList.remove('gizli');
    }

    function bosUyari() {
      if (index >= 0 || serbest) return;
      soru = true;
      sakla = 4.5;
      satir('yardim');
      if (turBtn) turBtn.hidden = !!tur?.surukle && !acik('#main-content-area');
      h4.textContent = 'Sorunun üstüne bırak';
      p.textContent = 'Yardım için beni bir soru kartının, şıkkın veya araç çubuğunun üstüne sürükleyip bırakabilirsin.';
      p.setAttribute('aria-label', p.textContent);
      if (!gizli) balon.classList.remove('gizli');
    }

    function sus() {
      soru = false;
      balon.classList.add('gizli');
    }

    function serbestAnlat() {
      if (!serbest || !hedef) return;
      soru = false;
      satir('serbest');
      hedef.classList.add('hr-isaret');
      h4.textContent = serbest.baslik;
      p.textContent = '';
      p.setAttribute('aria-label', serbest.metin);
      yazilan = calm ? serbest.metin.length : 0;
      balon.classList.remove('gizli');
    }

    function serbestBitir(eveDon = true) {
      hedef?.classList.remove('hr-isaret');
      onizlemeTemizle();
      hedef = null;
      serbest = null;
      soru = false;
      balon.classList.add('gizli');
      if (eveDon) yola();
    }

    function anlatOge(el) {
      if (!el || !el.getClientRects().length) return false;
      const eslesme = eslesmeOku(el) || hedefBul(
        el.getBoundingClientRect().left + el.getBoundingClientRect().width / 2,
        el.getBoundingClientRect().top + el.getBoundingClientRect().height / 2
      );
      if (!eslesme) return false;
      hedef?.classList.remove('hr-isaret');
      index = -1;
      soru = false;
      serbest = eslesme;
      hedef = eslesme.el;
      balon.classList.add('gizli');
      yola(serbestAnlat);
      return true;
    }

    function git(i) {
      if (serbest) serbestBitir(false);
      soru = false;
      satir('tur');
      hedef?.classList.remove('hr-isaret');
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
      if (!a || !hedef) return bitir();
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
      onizlemeTemizle();
      hedef = null;
      serbest = null;
      index = -1;
      balon.classList.add('gizli');
      yola(() => { if (!sustu()) sor(); });
      if (tur) gorulduYap(tur.ad);
    }

    balon.addEventListener('click', (e) => {
      const k = e.target.dataset.k;
      if (k === 'kapat') bitir();
      if (k === 'kose') serbestBitir(true);
      if (k === 'hayir') { sus(); try { sessionStorage.setItem('pk_hamur_sus', '1'); } catch {} }
      if (k === 'destek') { sus(); window.openSupportKvkkModal?.('support'); }
      if (k === 'tur') { durdu = false; git(0); }
      if (k === 'ileri') { durdu = false; git(index + 1); }
      if (k === 'geri') { durdu = false; git(Math.max(0, index - 1)); }
    });
    balon.addEventListener('pointerenter', () => { hover = true; });
    balon.addEventListener('pointerleave', () => { hover = false; });

    // Sürükle-bırak (yalnızca öğrenci paneli: tur.surukle === true)
    tut.addEventListener('pointerdown', (e) => {
      if (!tur?.surukle) return;
      if (e.pointerType === 'mouse' && e.button !== 0) return;
      drag = {
        id: e.pointerId,
        sx: e.clientX,
        sy: e.clientY,
        x: e.clientX,
        y: e.clientY,
        dokunmatik: e.pointerType === 'touch',
        aktif: false,
        eslesme: null,
      };
      try { tut.setPointerCapture(e.pointerId); } catch {}
    });

    tut.addEventListener('pointermove', (e) => {
      if (!drag || e.pointerId !== drag.id) return;
      drag.x = e.clientX;
      drag.y = e.clientY;
      if (!drag.aktif && Math.hypot(drag.x - drag.sx, drag.y - drag.sy) > 6) {
        drag.aktif = true;
        hedef?.classList.remove('hr-isaret');
        hedef = null;
        serbest = null;
        index = -1;
        hop = null;
        soru = false;
        balon.classList.add('gizli');
        tut.classList.add('surukleniyor');
        squashV -= 3.2;
        wobble = 0.85;
      }
      if (drag.aktif) {
        const px = drag.x;
        const py = drag.dokunmatik ? Math.max(24, drag.y - 46) : drag.y;
        const bulunan = hedefBul(px, py);
        drag.eslesme = bulunan;
        if (onizlemeEl !== (bulunan?.el || null)) {
          onizlemeTemizle();
          if (bulunan?.el) {
            onizlemeEl = bulunan.el;
            onizlemeEl.classList.add('hr-hedef-onizleme');
          }
        }
        etiket.textContent = bulunan ? bulunan.baslik : 'Sorunun üstüne bırak';
        etiket.classList.toggle('bos', !bulunan);
        etiket.classList.remove('gizli');
      }
    });

    function surukleBitir(e, iptal) {
      if (!drag || e.pointerId !== drag.id) return;
      const d = drag;
      drag = null;
      try { tut.releasePointerCapture(e.pointerId); } catch {}
      tut.classList.remove('surukleniyor');
      etiket.classList.add('gizli');
      onizlemeTemizle();

      if (!d.aktif) return; // Normal tıklama click olayına bırakılır
      sonSurukle = performance.now();
      squashV += 4.5;
      wobble = 1;

      if (!iptal && d.eslesme && d.eslesme.el.isConnected && d.eslesme.el.getClientRects().length) {
        serbest = d.eslesme;
        hedef = d.eslesme.el;
        yola(serbestAnlat);
      } else {
        hedef = null;
        serbest = null;
        yola(iptal ? null : bosUyari);
      }
    }

    tut.addEventListener('pointerup', (e) => surukleBitir(e, false));
    tut.addEventListener('pointercancel', (e) => surukleBitir(e, true));

    tut.addEventListener('click', () => {
      if (performance.now() - sonSurukle < 250) return;
      squashV += 4;
      wobble = 1;
      if (serbest) { serbestBitir(true); return; }
      if (index < 0) { if (soru) sus(); else sor(); }
    });

    addEventListener('keydown', (e) => {
      if (e.key !== 'Escape') return;
      if (serbest) serbestBitir(true);
      else if (index >= 0) bitir();
      else if (soru) sus();
    });
    addEventListener('pointermove', (e) => { mouse.x = e.clientX; mouse.y = e.clientY; });
    ['wheel', 'touchmove'].forEach((ad) => addEventListener(ad, () => { durdu = true; }, { passive: true }));

    function step(dt) {
      t += dt;
      let yuk = 0, vx = 0;

      if (drag && drag.aktif) {
        const tx = Math.max(36, Math.min(innerWidth - 36, drag.x));
        const ty = Math.max(46, Math.min(innerHeight - 36, drag.dokunmatik ? drag.y - 46 : drag.y));
        const nx = pos.x + (tx - pos.x) * Math.min(1, dt * 20);
        vx = (nx - pos.x) / dt;
        pos.x = nx;
        pos.y += (ty - pos.y) * Math.min(1, dt * 20);
        yuk = 16;
        squash += (-0.16 - squash) * Math.min(1, dt * 12);
      } else if (hop) {
        const b = yer();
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

      // Hedef DOM'dan kalktıysa ya da gizlendiyse (ör. yeni soruya geçildi) temizce kapanır.
      if (hedef && (!hedef.isConnected || !hedef.getClientRects().length)) {
        if (serbest) serbestBitir(true);
        else if (index >= 0) bitir();
      }

      // Anlattığı yer ekrandan çıktıysa ziyaretçi başka yere bakıyordur.
      if ((index >= 0 || serbest) && hedef && !hop && !balon.classList.contains('gizli')) {
        const r = hedef.getBoundingClientRect();
        disarida = r.bottom < 0 || r.top > innerHeight ? disarida + dt : 0;
        if (disarida > 0.8) {
          disarida = 0;
          if (serbest) serbestBitir(true);
          else bitir();
        }
      }

      if (soru && sakla > 0 && !gizli && !hover) { sakla -= dt; if (sakla <= 0) sus(); }

      konus = 0;
      if (serbest && !hop && !balon.classList.contains('gizli')) {
        const tam = serbest.metin || '';
        if (yazilan < tam.length) {
          yazilan = Math.min(tam.length, yazilan + dt * 58);
          konus = 1;
        }
        const parca = tam.slice(0, Math.floor(yazilan));
        if (p.textContent !== parca) p.textContent = parca;
      } else if (index >= 0 && !hop && !balon.classList.contains('gizli')) {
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
      if (drag && drag.aktif) {
        if (drag.eslesme?.el) {
          const r = drag.eslesme.el.getBoundingClientRect();
          lx = r.left + r.width / 2 - pos.x;
          ly = r.top + r.height / 2 - pos.y;
        } else {
          lx = vx * 0.4;
          ly = 60;
        }
      } else if (hop) { lx = vx; ly = 0; }
      else if (hedef) { const r = hedef.getBoundingClientRect(); lx = r.left + r.width / 2 - pos.x; ly = r.top + r.height / 2 - pos.y; }
      const d = Math.hypot(lx, ly) || 1;
      bak.x += (lx / d - bak.x) * Math.min(1, dt * 8);
      bak.y += (ly / d - bak.y) * Math.min(1, dt * 8);

      nextBlink -= dt;
      if (nextBlink <= 0) { blink = 0.13; nextBlink = 1.5 + Math.random() * 3; }
      blink = Math.max(0, blink - dt);
      return { yuk, egim: Math.max(-0.26, Math.min(0.26, vx / (drag?.aktif ? 1400 : 3000))) };
    }

    function draw({ yuk, egim }) {
      ctx.clearRect(0, 0, S, S);
      const taban = S - 22;
      const nefes = calm ? 0 : Math.sin(t * 2.4) * 0.025;
      const sx = 1 + squash + nefes, sy = 1 / sx;

      ctx.fillStyle = `rgba(120,60,30,${Math.max(0.05, 0.22 - yuk / 600)})`;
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
      else if (drag && drag.aktif) { ctx.ellipse(mx, my - 1, 4.5, 5.5, 0, 0, TAU); ctx.fill(); }
      else { ctx.arc(mx, my - 5, 7, 0.2 * Math.PI, 0.8 * Math.PI); ctx.stroke(); }
      ctx.restore();

      const x = pos.x - S / 2, y = pos.y - yuk - S / 2;
      canvas.style.transform = `translate(${x}px,${y}px)`;
      tut.style.transform = `translate(${pos.x - 38}px,${pos.y - yuk - 16}px)`;

      if (drag && drag.aktif) {
        const ew = etiket.offsetWidth || 120;
        const ex = Math.max(12, Math.min(innerWidth - ew - 12, pos.x - ew / 2));
        const ey = Math.max(10, pos.y - yuk - 74);
        etiket.style.left = `${ex}px`;
        etiket.style.top = `${ey}px`;
      }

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
      if (gizli) {
        balon.classList.add('gizli');
        etiket.classList.add('gizli');
        onizlemeTemizle();
      }
      if (yeni === tur) {
        if (!gizli && !hop && !drag?.aktif && (index >= 0 || soru || serbest) && balon.classList.contains('gizli')) {
          balon.classList.remove('gizli');
        }
        return;
      }
      if (!yeni) return;
      hedef?.classList.remove('hr-isaret');
      onizlemeTemizle();
      tur = yeni; adimlar = tur.adimlar; index = -1; hedef = null; serbest = null; hop = null; durdu = false; soru = false; drag = null;
      tut.classList.toggle('suruklenebilir', !!tur.surukle);
      tut.classList.remove('surukleniyor');
      tut.title = tur.surukle ? 'Sürükleyip bir sorunun üstüne bırak — kısaca anlatayım' : 'Hamur rehber';
      tut.setAttribute('aria-label', tur.surukle ? 'Hamur yardımcı: tıkla ya da sorunun üstüne sürükle' : 'Hamur rehber: yardım al');
      balon.classList.add('gizli');
      etiket.classList.add('gizli');
      Object.assign(pos, home());
      const acilan = tur;
      // İlk gelişte gezdirir; turu daha önce görmüş olana yalnızca yardım sorar.
      const ilk = !goruldu(tur.ad);
      setTimeout(() => {
        if (tur !== acilan || index >= 0 || soru || serbest || drag?.aktif) return;
        if (ilk && (!tur.surukle || acik('#main-content-area'))) { if (!gizli) git(0); }
        else if (!sustu()) sor();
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

    return {
      git,
      bitir,
      anlatOge,
      // Bir soru kartı için Hamur'un vereceği ipucunu animasyonsuz döndürür (test ve hata ayıklama).
      ipucu: (el) => { const e = el && (eslesmeOku(el) || null); return e ? { baslik: e.baslik, metin: e.metin } : null; },
      yardimEkle: (turAdi, baslik, metin) => {
        const k = turAnahtar(turAdi);
        if (k && metin) SORU_YARDIM[k] = { baslik: baslik || turAdi, metin };
      },
      durum: () => ({
        tur: tur?.ad,
        gizli,
        index,
        soru,
        serbest: !!serbest,
        surukleniyor: !!(drag && drag.aktif),
        x: Math.round(pos.x),
        y: Math.round(pos.y),
      }),
    };
  }

  const acik = (sec) => { const el = document.querySelector(sec); return !!el && el.getClientRects().length > 0; };

  const turlar = [
    {
      ad: 'tanitim',
      surukle: false,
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
      surukle: true,
      gorunur: () => !acik('#auth-modal') && (
        acik('#main-content-area') ||
        acik('#exam-simulation-area') ||
        acik('#full-exam-overlay') ||
        acik('#lesson-overlay')
      ),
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
