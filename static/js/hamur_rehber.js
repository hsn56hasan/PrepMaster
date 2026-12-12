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

  function grammarAnaliz(soru, siklar) {
    const low = soru.toLowerCase();
    const sikLow = siklar.map((s) => s.toLowerCase());
    const tumSik = sikLow.join(' | ');

    // 1. Devrik koşul & devrik yapılar
    if (/^\s*had\s+(?!to\b)/i.test(soru) || /\bhad\s+the\b|\bhad\s+\w+\s+(not\s+)?\w+ed\b/i.test(soru)) {
      return {
        baslik: 'Devrik Koşul (Type 3)',
        metin: 'Cümle "Had ..." ile başlıyor; bu "If ... had" kalıbının devrik halidir. Ana cümlede geçmişe dönük sonuç yapısını (would / could have + V3) ara.',
      };
    }
    if (/^\s*were\s+/i.test(soru) && /___|____|\bwould\b/i.test(soru)) {
      return {
        baslik: 'Devrik Koşul (Type 2)',
        metin: 'Cümle "Were ..." ile başlıyor; bu "If ... were" yapısının devrik halidir. Varsayımsal durum olduğu için "to + V1" veya "would + V1" uyumuna bak.',
      };
    }
    if (/^\s*should\s+/i.test(soru) && /___|____/i.test(soru)) {
      return {
        baslik: 'Devrik Koşul (Type 1)',
        metin: 'Cümle başındaki "Should ..." ifadesi "If ... should" (olur da ... olursa) anlamındadır. Ana cümlede geniş/gelecek zaman veya emir kipi ara.',
      };
    }
    if (/\b(not until|only after|only when|hardly\b|scarcely\b|no sooner\b|seldom\b|rarely\b|never before|little did)\b/i.test(soru)) {
      return {
        baslik: 'Devrik Yapı (Inversion)',
        metin: 'Cümlede olumsuz/vurgulu bir başlangıç var; bu yüzden yardımcı fiil özneden önce (soru sırası gibi) gelir. Yardımcı fiil + özne sırasını kontrol et.',
      };
    }

    // 2. İkili bağlaçlar & özne-fiil uyumu
    if (/\bneither\b/i.test(soru) && /\bnor\b/i.test(soru)) {
      return {
        baslik: 'Neither ... nor Uyumu',
        metin: '"Neither ... nor" yapısında fiil, "nor" kelimesinden hemen sonra gelen özneye göre tekil ya da çoğul çekilir. İkinci özneyi kontrol et.',
      };
    }
    if (/\beither\b.+\bor\b|____.+\bor\b/i.test(soru) && (/\beither\b/i.test(tumSik) || /\beither\b/i.test(low))) {
      return {
        baslik: 'Either ... or Kalıbı',
        metin: 'Cümlede "... or ..." eşleşmesi var. İkili bağlaç olarak "either ... or" uyumunu ve fiilin "or" sonrasındaki özneye göre çekimini kontrol et.',
      };
    }
    if (/\bnot only\b/i.test(soru) || /\bbut also\b/i.test(soru)) {
      return {
        baslik: 'Not only ... but also',
        metin: '"Not only ... but also" yapısında iki taraf dilbilgisi olarak paralel olmalı. Fiil çekimi "but also" sonrasındaki özneye uyar.',
      };
    }
    if (/\bthe\s+(more|less|\w+er)\b/i.test(soru) && /,\s*___/i.test(soru)) {
      return {
        baslik: 'Çift Karşılaştırma',
        metin: 'Cümle "The more / -er ..." ile başlamış. Virgülden sonra da "the + comparative" (ne kadar ..., o kadar ...) kalıbı gelmelidir.',
      };
    }

    // 3. Zaman (Tense) ipuçları
    if (/\bby the time\b/i.test(soru)) {
      const gecmis = /\b(opened|arrived|reached|finished|started|began|ended|came|left|was|were|had|completed|launched|published|built|graduated|\d{4})\b/i.test(soru)
        && !/\b(next|will|tomorrow|announces|arrives|finishes|202[7-9]|203\d)\b/i.test(soru);
      if (gecmis) {
        return {
          baslik: 'By the time + Geçmiş',
          metin: '"By the time" ile geçmiş zaman (V2) birlikte kullanılmış. O andan daha önce tamamlanmış eylemi gösteren Past Perfect (had + V3) yapısını ara.',
        };
      }
      return {
        baslik: 'By the time + Gelecek',
        metin: 'Cümledeki "By the time" gelecekteki bir zamana işaret ediyor. O ana kadar bitmiş ya da sürüyor olacak Future Perfect (will have + V3 / been V-ing) yapısını seç.',
      };
    }
    if (/\b(over the next|in the next|by next|next (week|month|year|semester|decade)|tomorrow)\b/i.test(soru)) {
      return {
        baslik: 'Gelecek Dönem (Future)',
        metin: 'Cümledeki gelecek zaman ifadesi, önümüzdeki dönemin sonuna kadar tamamlanacak bir eylemi gösterir. Geçmiş zaman şıklarını eleyip Future / Future Perfect yapısına bak.',
      };
    }
    if (/\b(every\s+\w+|always|usually|often|regularly|annually|each\s+(year|day|week|semester))\b/i.test(soru)) {
      return {
        baslik: 'Geniş Zaman (Simple Present)',
        metin: 'Cümlede düzenli/tekrarlanan bir zaman zarfı ("every / always / usually") var. Geniş zaman kullan ve özne tekilse fiilde "-s" takısını kontrol et.',
      };
    }
    if (/\b(already)\b/i.test(soru) && /\b(when|before|arrived|reached|came|started|entered)\b/i.test(soru)) {
      return {
        baslik: 'Öncelik Sırası (already)',
        metin: 'Geçmişteki bir olay gerçekleştiğinde diğerinin "already" (çoktan) bitmiş olduğunu anlatıyor. Daha önce olan eylem için Past Perfect (had + V3) yapısına bak.',
      };
    }
    if (/\b(for\s+(over\s+|more than\s+)?(\d+|two|three|four|five|several|many|centuries|decades|years|months|weeks|days|hours)|since\s+\w+)\b/i.test(soru)) {
      return {
        baslik: 'Süreç İpucu (for / since)',
        metin: 'Cümledeki "for / since" belirli bir zaman aralığını vurgular. Perfect zaman (have/has/had + V3) ara; özne işten etkileniyorsa edilgen (been + V3) olmasına dikkat et.',
      };
    }
    if (/\b(yesterday|ago|last\s+(week|month|year|night)|in\s+(19\d\d|20[01]\d))\b/i.test(soru)) {
      return {
        baslik: 'Geçmiş Zaman (Simple Past)',
        metin: 'Cümlede bitmiş, net bir geçmiş zaman ifadesi var. "have/has" içeren Present Perfect şıklarını eleyip doğrudan geçmiş zaman (V2 / was-were) yapılarına bak.',
      };
    }

    // 4. Koşul, dilek, ettirgen, isim cümleciği
    if (/\b(if|unless|provided that|as long as)\b/i.test(soru)) {
      return {
        baslik: 'Koşul Cümlesi (Conditional)',
        metin: 'Koşul kısmındaki zamanla ana cümleyi eşleştir: V1 ↔ will, V2 ↔ would, had + V3 ↔ would have + V3. Zaman uyumu bozulan şıkları hemen ele.',
      };
    }
    if (/\b(wish|if only|would rather)\b/i.test(soru)) {
      return {
        baslik: 'Dilek / Tercih Kalıbı',
        metin: '"wish / if only / would rather" yapılarında şimdiki zaman için bir derece geçmiş (V2 / were), geçmiş pişmanlık için Past Perfect (had + V3) kullanılır.',
      };
    }
    if (/\b(had|have|has|got|get)\s+(the|a|an|my|his|her|their|its)\s+\w+\s+___/i.test(soru)) {
      return {
        baslik: 'Ettirgen Yapı (Causative)',
        metin: '"have / get + nesne" kalıbında iş nesneye yaptırılıyorsa boşluğa fiilin 3. hali (V3) gelir.',
      };
    }
    if (/\b(decided|know|wonder|asked|explain|unsure|unclear|determine)\s+___/i.test(soru)) {
      return {
        baslik: 'İsim Cümleciği (Noun Clause)',
        metin: 'Fiilden sonra gelen cümlecikte soru sırası değil düz cümle sırası (özne + fiil) kullanılır. "whether / if / that / what" anlam farkına dikkat et.',
      };
    }
    if (/\b(whereas|although|even though|though)\b/i.test(soru)) {
      return {
        baslik: 'Zıtlık Bağlacı',
        metin: 'Cümlede zıtlık bağlacı var; iki yargı anlamca birbirine karşıt olmalı. Özne–fiil yapısının tam bir cümle kurduğundan emin ol.',
      };
    }
    if (/\b(despite|in spite of)\b/i.test(soru)) {
      return {
        baslik: 'Despite / In spite of',
        metin: '"Despite / In spite of" arkasından tam cümle değil, isim öbeği veya V-ing (ya da "the fact that + cümle") alır.',
      };
    }

    // 5. Şıklara bakarak yapı tespiti
    const baglacSay = sikLow.filter((s) => /^(however|therefore|consequently|nevertheless|whereas|conversely|moreover|furthermore|similarly|for instance|although|unless|despite|because|while|meanwhile|instead|thus|hence)\b/.test(s)).length;
    if (baglacSay >= 2) {
      return {
        baslik: 'Bağlaç Seçimi',
        metin: 'Şıkların çoğu bağlaç! Önce iki yargı arasında neden–sonuç mu, zıtlık mı, yoksa ekleme/örnek mi var belirle; zıt yönlü bağlaçları hemen ele.',
      };
    }
    const ilgiSay = sikLow.filter((s) => /^(who|which|that|whose|where|whom|what|in which|by which)$/.test(s)).length;
    if (ilgiSay >= 2) {
      return {
        baslik: 'İlgi Zamiri (Relative Clause)',
        metin: 'Boşluktan hemen önceki isme bak: insan için "who", nesne/kavram için "which", yer için "where", sahiplik için "whose" gelir. Virgül varsa "that" elenir.',
      };
    }
    const edatSay = sikLow.filter((s) => /^(in|on|at|to|for|from|with|by|of|into|over|under|between|among|about|against|through)$/.test(s)).length;
    if (edatSay >= 2) {
      return {
        baslik: 'Edat (Preposition)',
        metin: 'Boşluktan önceki fiil/sıfatın eşdizimine veya zaman/yer kuralına bak (saatlerde "at", günlerde "on", ay/yıl ve kapalı alanlarda "in").',
      };
    }
    const modalSay = sikLow.filter((s) => /^(must|should|might|may|could|can't|cannot|have to|needn't|ought to|would)\b/.test(s)).length;
    if (modalSay >= 2) {
      return {
        baslik: 'Kip (Modal) Seçimi',
        metin: 'Cümlenin tonuna bak: zorunluluk (must/have to), olasılık (might/could), tavsiye (should) ya da geçmiş çıkarım (must/can\'t have V3) farkına göre ele.',
      };
    }
    const belirleyiciSay = sikLow.filter((s) => /^(this|that|these|those|much|many|few|a few|little|a little|some|any|each|every|several|most)$/.test(s)).length;
    if (belirleyiciSay >= 2) {
      return {
        baslik: 'Belirleyici / Miktar',
        metin: 'Boşluktan hemen sonraki isme bak: tekil mi çoğul mu, sayılabilir mi sayılamaz mı? Uymayan şıkları anında eleyebilirsin.',
      };
    }
    const pasifSay = sikLow.filter((s) => /\b(is|are|was|were|been|be)\s+\w+(ed|en|t)\b/.test(s)).length;
    if (pasifSay >= 1 && pasifSay < sikLow.length && sikLow.length >= 3) {
      return {
        baslik: 'Etken mi Edilgen mi?',
        metin: 'Şıklarda etken ve edilgen (be + V3) yapılar karışık. Özne işi yapan mı, yoksa işten etkilenen mi? Boşluktan sonra nesne yoksa edilgen ağır basar.',
      };
    }
    const fiilimsiSay = sikLow.filter((s) => /^(to\s+\w+|\w+ing)$/.test(s)).length;
    if (fiilimsiSay >= 2) {
      return {
        baslik: 'Gerund / Infinitive',
        metin: 'Boşluktan önceki fiil veya edata bak: edatlardan (in, of, for, without) sonra V-ing, amaç bildirirken veya sıfatlardan sonra "to + V1" gelir.',
      };
    }
    return null;
  }

  function vocabularyAnaliz(soru, siklar) {
    const bosOncesi = soru.match(/([A-Za-z']+)\s+_{2,}/);
    const bosSonrasi = soru.match(/_{2,}\s+([A-Za-z']+)/);
    const once = bosOncesi ? bosOncesi[1].toLowerCase() : '';
    const sonra = bosSonrasi ? bosSonrasi[1].toLowerCase() : '';
    const edatlar = new Set(['to','of','with','from','for','in','on','at','about','into','over','against','by']);

    let turIpucu = '';
    if (['have','has','had'].includes(once)) turIpucu = 'Boşluk "' + once + '" yardımcı fiilinden sonra geliyor; fiilin 3. hali (V3) gerekiyor. ';
    else if (['very','more','most','quite','extremely','highly','is','are','was','were','remains','became','seems'].includes(once)) turIpucu = 'Boşlukta bir sıfat (adjective) aranıyor. ';
    else if (['a','an','the','this','these','their','its','our'].includes(once)) turIpucu = 'Boşlukta isim veya sıfat + isim yapısı gerekiyor. ';
    else if (['to','can','could','will','would','must','should','may','might'].includes(once)) turIpucu = 'Boşlukta yalın fiil (V1) aranıyor. ';

    if (sonra && edatlar.has(sonra)) {
      return {
        baslik: 'Kelime · Edat Eşdizimi',
        metin: `${turIpucu}Boşluktan hemen sonra "${sonra}" edatı geliyor; bu edatla birlikte kullanılan kelimeyi seç.`,
      };
    }
    if (/\b(although|however|despite|but|yet|whereas|nevertheless)\b/i.test(soru)) {
      return {
        baslik: 'Kelime · Zıtlık İpucu',
        metin: `${turIpucu}Cümlede zıtlık bağlacı var; boşluğa diğer taraftaki ifadenin karşıt yönünde anlam taşıyan kelime gelmelidir.`,
      };
    }
    if (turIpucu) {
      return {
        baslik: 'Kelime (Vocabulary)',
        metin: `${turIpucu}Cümlenin olumlu mu olumsuz mu aktığına bakıp anlamca zıt duran şıkları ele.`,
      };
    }
    return null;
  }

  function restatementAnaliz(soru) {
    if (/\bnot until\b/i.test(soru)) {
      return {
        baslik: 'Restatement · Not until',
        metin: '"Not until ..." yapısı bir olayın ancak belirli şart/zaman tamamlandıktan SONRA gerçekleştiğini anlatır. "only after" anlamındaki şıkkı ara.',
      };
    }
    if (/\b(although|even though|though|despite|in spite of)\b/i.test(soru)) {
      return {
        baslik: 'Restatement · Zıtlık',
        metin: 'Cümledeki zıtlık yapısının ("although / despite") iki tarafını koruyan şıkkı ara. Neden–sonuç ilişkisine dönüştüren veya anlamı ters çeviren şıkları ele.',
      };
    }
    if (/\bunless\b/i.test(soru)) {
      return {
        baslik: 'Restatement · Unless',
        metin: '"Unless" = "If ... not" (... olmazsa / ... -medikçe) demektir. Olumlu–olumsuz yönünü karıştırmadan eşdeğer koşul şıkkını bul.',
      };
    }
    if (/\btoo\s+\w+\s+to\b/i.test(soru)) {
      return {
        baslik: 'Restatement · Too ... to',
        metin: '"Too + sıfat + to" olumsuz sonuç bildirir ("... yapamayacak kadar ..."). Eşdeğeri "so ... that ... cannot" veya "not ... enough to" kalıbıdır.',
      };
    }
    if (/\b(must have|can't have|cannot have|should have|could have|might have)\b/i.test(soru)) {
      return {
        baslik: 'Restatement · Geçmiş Kip',
        metin: 'Kesinlik derecesine dikkat et: "must have" güçlü çıkarım, "might/could have" olasılık, "should have" yapılmamış tavsiye/pişmanlıktır.',
      };
    }
    if (/\b(hardly|scarcely|no sooner)\b/i.test(soru)) {
      return {
        baslik: 'Restatement · Hemen Ardından',
        metin: '"Hardly / No sooner" bir olay biter bitmez diğerinin başladığını anlatır. "As soon as / immediately after" anlamındaki şıkkı ara.',
      };
    }
    if (/\b(as long as|provided that|only if)\b/i.test(soru)) {
      return {
        baslik: 'Restatement · Koşul',
        metin: 'Cümledeki şart–sonuç yönünü tersine çevirmeyen şıkkı bul. "Sadece ... olursa" vurgusunu kaybeden genel şıkları ele.',
      };
    }
    return null;
  }

  function readingAnaliz(soru) {
    const low = soru.toLowerCase();
    if (/\b(not true|except|false|not mentioned|incorrect|least likely)\b/i.test(low)) {
      return {
        baslik: 'Okuma · Olumsuz Detay',
        metin: 'Parçada GEÇMEYEN ya da ters söylenen tek şıkkı arıyorsun. Diğer üç şıkkı parçada bularak tek tek ele.',
      };
    }
    if (/\b(main idea|best title|primarily about|mainly about|central theme|best summarizes)\b/i.test(low)) {
      return {
        baslik: 'Okuma · Ana Fikir',
        metin: 'Yalnızca tek bir örneği veya tek paragrafı anlatan dar şıkları ele; ilk ve son cümledeki genel mesajı kapsayan şıkkı seç.',
      };
    }
    if (/\b(infer|implied|suggests?|conclude|can be understood)\b/i.test(low)) {
      return {
        baslik: 'Okuma · Çıkarım (Inference)',
        metin: 'Cevap parçada kelimesi kelimesine yazmaz ama verilen bilgiden kesin çıkar. "always, never, all" gibi aşırı genellemeli şıkları ele.',
      };
    }
    if (/\b(refers? to)\b/i.test(low)) {
      return {
        baslik: 'Okuma · Gönderme (Reference)',
        metin: 'Sorulan zamirin hemen bir önceki cümlesine dön. Tekil/çoğul ve anlam uyumuna göre hangi ismin yerini tuttuğunu kontrol et.',
      };
    }
    if (/\b(closest in meaning|synonym|means?)\b/i.test(low)) {
      return {
        baslik: 'Okuma · Bağlamdan Kelime',
        metin: 'Kelimeyi parçadaki cümleden çıkarıp yerine şıkları tek tek koy. Cümlenin akışını ve tonunu bozmayan şık doğrudur.',
      };
    }
    if (/\b(attitude|tone|author feels?)\b/i.test(low)) {
      return {
        baslik: 'Okuma · Yazarın Tutumu',
        metin: 'Yazarın kullandığı sıfat ve zarflara bak: eleştirel mi, tarafsız mı, yoksa destekleyici mi konuşuyor?',
      };
    }
    const kw = anahtarKelimeler(soru, 3);
    if (kw.length) {
      return {
        baslik: 'Okuma · Detay Sorusu',
        metin: `Parçada "${kw.join(', ')}" ifadelerinin geçtiği cümleyi tara; sorunun cevabı doğrudan o bölümde yer alıyor.`,
      };
    }
    return null;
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

    if (['grammar','use of english','cloze test','sentence completion','practice card','path quiz'].includes(k)) {
      const g = grammarAnaliz(soru, siklar);
      if (g) return g;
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
      const v = vocabularyAnaliz(soru, siklar);
      if (v) return { baslik: 'Kelime Türetme', metin: v.metin };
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
