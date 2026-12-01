/// Uygulama sürümü TEK yerde.
///
/// `pubspec.yaml`'daki `version` ile elle aynı tutulmalı; Flutter bu değeri koda
/// otomatik vermiyor. İki yerde kullanılıyor:
///  - hata kayıtlarında (error_reporter) hangi sürümün patladığını görmek için,
///  - her API isteğine eklenen `X-Client-Version` başlığında. Sunucu bu başlığa
///    bakarak cevap anahtarını yanıttan düşürüp düşürmeyeceğine karar veriyor
///    (backend/app.py `_anahtar_ayiklanmali`, eşik 2.4.0).
///
/// SÜRÜMÜ 2.4.0'a ÇIKARMADAN ÖNCE: uygulamanın hiçbir yerde API'den gelen
/// `correct_answer` alanına dayanmadığından emin ol. 2.4.0 denildiği anda sunucu
/// o alanı göndermeyi bırakıyor; bir yer kalırsa kullanıcının her cevabı yanlış
/// sayılır ve bu telefonda sessizce olur.
const String kAppVersion = '2.4.0';
