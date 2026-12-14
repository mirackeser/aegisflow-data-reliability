# Değişiklik günlüğü

## 1.0.0 — Bitirme teslim sürümü (Aralık 2026)

- **Sensör karşılaştırması:** yeni bir sensör dosyası, aynı sensörün 1–5 referans dosyasıyla karşılaştırılır. Profilleme,
  referans karşılaştırması ve hipotez döngüsü bu bilgisayarda çalışır; bulut veya ücretli servis gerekmez.
- **Sorun / değişim ayrımı:** sonuç "Sorunlar" ve katlanmış "İncelenecek değişimler" olarak ikiye ayrılır. Referansın
  tüm aralığından büyük bir sıçrama, kayma veya dağılım değişimi sorun sayılır. Hassasiyet ayarı vardır (hassas,
  normal, gevşek).
- **Hata kodu tanıma:** sütunda tekrarlanan -999, -9999 ve 9999 "olası hata kodu" olarak adlandırılır. Bu koda giren ya
  da koddan çıkan adım seviye kayması sayılmaz. Koddan oluşan düz bir dizi için öneri, bu kayıtları analizden
  çıkarmaktır.
- **Türkçe CSV ve Excel:** virgül, noktalı virgül veya sekmeyle ayrılmış dosyalar okunur (UTF-8 ve Windows Türkçe kod
  sayfası); ondalık virgül de okunur. Excel'de (.xlsx) ilk sayfa okunur. Sınırlar 100.000 satır, 40 sütun ve 5 MB'tır.
  Boş dosya, bozuk Excel dosyası, sınır aşımı ve referansla uyuşmayan dosya Türkçe bir mesajla bildirilir.
- **Karar kaydı:** kişi her sonuca "Gerçek sorun", "Yanlış alarm" veya "İnceleniyor" kararı ve not ekleyebilir. Karar
  analizle birlikte saklanır; motorun sonucu değişmez.
- **Geçmiş ve PDF:** analizler bu bilgisayarda saklanır (en yeni 100 tanesi). Sensör eğilimi, dönem özeti ve CSV dışa
  aktarımı vardır. Sonuç ve dönem raporu PDF olarak kaydedilir.
- **Gerçek veri denemesi (UCI Air Quality):** halka açık bir yıllık veriye yerleştirilen 120 hatanın 106'sı bulundu
  (93'ü "Sorunlar" altında; normal hassasiyet). Veri depoya eklenmedi.
- **Uzun dosyalarda şans eseri uyarı azaldı:** sıçrama ve seviye kayması eşiği, test edilen değer sayısına göre
  Bonferroni sınırının altına inmez. 100.000 satırlık saf gürültü dosyalarında uyarı çıkan dosya 40'ta 22'den 3'e indi;
  gerçek veri denemesinin sonucu değişmedi.
- **Sensör kartı:** her sütun için ad, birim ve fiziksel sınırların yanında zaman sütunu için beklenen örnekleme aralığı
  girilebilir. Ortanca adım bu değerden yüzde 10'dan fazla saparsa dosya sorun sayılır.
- **Kaynak izi (W3C PROV-JSON):** Geçmiş sayfasından kayıtlı bir analiz, dosyaların SHA-256 özetleri, yazılım, sonuç,
  model yorumu ve kişinin kararıyla birlikte PROV-JSON belgesi olarak indirilebilir.
- **Yeni ölçümler:** hata büyüklüğü eğrisi, iki basit yöntemle karşılaştırma (120 hatada aralık yöntemi 10, üç
  standart sapma 29, AegisFlow "Sorunlar" 90) ve modelin katkısı (model kapalıyken kurallara dayalı sonuç 560 vakanın
  560'ında aynı). Ayrıntılar `docs/evaluation/` altında.
- **Bilinen sınırlar:** kesinlik (precision) ölçülmedi; gerçek verinin hata etiketi yok. Değiştirilmemiş 26 gerçek
  veri çiftinin (ardışık iki haftalık pencereler) hiçbiri temiz çıkmadı (ortanca 3 sorun, 10 değişim). Tek bir gerçek
  veri seti kullanıldı. Yavaş kayma yalnızca "değişim" olarak görünür. Ayrıntılar:
  [docs/evaluation/thesis-summary.md](docs/evaluation/thesis-summary.md).
