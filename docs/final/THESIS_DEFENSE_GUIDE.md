# Tez savunma rehberi

Jürinin sorabileceği sorular ve kanıta dayalı kısa cevaplar. Sayılar `docs/final/EXPERIMENTAL_EVALUATION.md`
belgesinden gelir; orada olmayan bir sayı söylenmez.

## Tek cümlede proje

Bilinen sağlam bir referans dosyayla yeni bir sensör dosyasını karşılaştırıp hatalı veriyi rapora ya da karara
girmeden yakalayan, her bulguyu ölçüsüyle gösteren ve düzeltmeyi yalnızca insan onayıyla, kopya üzerinde yapan yerel
bir sistem.

## Farkı nedir?

1. **Bulgu kurallardan gelir, model yalnızca öneri verir.** 36 rolden 31'i modelsiz çalışır: 11 kontrol ve 20 kural
   rolü. Kalan 5 rol (3 model, 2 karma) yerel ve küçük bir model kullanır. Hakem (A27), kanıt göstermeyen iddiayı
   reddeder.
2. **Sabit eşiklerin göremediğini görür.** Örnekler: dosyanın ortasında başlayan kayma (değişim noktası, A20), bir
   sensörün saatinin kayması (sensörler arası gecikme, A21) ve dosyadan dosyaya yavaş kayma (Geçmiş'teki sağlık
   tablosu).
3. **Güvenli düzeltme.** Yalnızca güçlü ve doğrulanmış basamak düzeltilir. Önce bellekteki bir kopyada denenir (A31),
   yeni bulgu çıkmadığı kontrol edilir (A32), sonra insan onaylar (A33). Orijinal dosyanın SHA-256 değeri öncesinde ve
   sonrasında okunur. İndirilen kopya, neyin hangi kayıttan itibaren değiştiğini gösteren bir raporla gelir.
4. **Dürüst değerlendirme.** Ayar verisi ile son değerlendirme verisi ayrıdır. İlk görülmemiş veri koşusundaki (v1)
   hatalar raporda durur; kural sıkılaştırıldıktan sonra yeni, hiç görülmemiş setlerle ölçüldü.

## Olası sorular

**Neden derin öğrenme değil?** Etiketli fabrika verisi yok (SKAB küçük bir deney düzeneğidir); olmayan veriyle model eğitmek sahte başarı üretir.
Kural tabanlı çekirdek açıklanabilir ve test edilebilir; her eşiğin gerekçesi kodda yazılıdır.

**Gerçek veride doğruluk nedir?** Etiketli tek gerçek veri SKAB'dır (bir su devresi).
Beş sağlam deney referans verildiğinde sayfa 33 arızalı pencerenin 25'inde, 33 sağlam pencerenin de 8'inde "sorun" diyor;
3-sigma 21 ve 7'de kalıyor. İlk ölçümde bu sayılar 32 ve 18'di. Neden sağlam pencere de işaretleniyor? Çünkü sağlam süreç de
yavaşça kayıyor. İki şey düzeltildi: referansların kendi arasında da görülen fark artık "sorun" değil "incelenecek değişim"
sayılıyor ve referans aralığı tek dosyadan değil bütün dosyalardan hesaplanıyor (bu bir hataydı). Bedeli de ölçüldü:
üretilmiş 390 arızanın 15'i "Sorunlar"dan "İncelenecek değişimler"e geçti (`docs/evaluation/moving-process.md`).
Sensörler referanslardaki gibi birlikte hareket ettiyse ya da saatine, moduna göre olağan seviyedeyse aynı kural işler. Hiç
görülmemiş üretilmiş dosyalarda yalnız sürecin değiştiği 30 dosyadan "sorun" denenler 18'den 0'a indi.
UCI Air Quality verisinde ise arıza etiketi yok. Orada
yalnızca değiştirilmemiş pencerelerde yöntemlerin ne sıklıkta uyarı verdiği ve yerleştirilen hataların bulunup bulunmadığı
ölçüldü. 27 Aralık'ta sensör ikizi ve öteki ek sorularla tekrarlandı: 120 hatanın 94'ü bulundu (ek sorular olmadan 90),
hiçbir hata gizlenmedi. Değiştirilmemiş pencerelerdeki işaretler ise çok az azaldı (121'den 118'e). Küçük boşluk kuralı
eklenince bu sayılar 84 ve 80 oldu, çünkü gerçek kesinti yaşayan sütunlar artık baştan işaretli
(`docs/evaluation/small-gaps.md`).

**Range ve 3-sigma ile karşılaştırma?** Aynı dosyalar ve aynı kurallarla ölçüldü (tablo değerlendirme belgesinde).
Son görülmemiş sette (held_out_2) range sağlam dosyaların %42'sinde, 3-sigma %49'unda yanlış alarm verdi. AegisFlow ile
değişim noktası analizi sağlam dosyalarda hiç alarm vermedi (FPR 0). Karşılığında küçük kaymaları kaçırıyor: 0,5
boyutundaki kaymaların 54'ünden 21'ini buldu. Duyarlılık (recall) 0,549'dan 0,784'e çıktı.

**Veri sızıntısını nasıl önlediniz?** Geliştirme seti (tohum 20261222) yalnızca ayar için kullanıldı. Görülmemiş setler
kod dondurulduktan sonra bir kez koşuldu. Kod SHA-256 ile donduruldu. v1 görülmemiş setinde hata görülünce düzeltme
yapıldı ve son sayılar yeni setlerden (held_out_2, period_mismatch_2) alındı.

**Periyot uyuşmazsa ne olur?** Yeni dosyanın döngü periyodu referanstan %10'dan fazla farklıysa kanıt "belirsiz"
sayılır ve otomatik düzeltme yapılmaz; karar insana gider.

**Düzeltme ne kadar doğru?** Sentetik görülmemiş sette 60 otomatik önerinin hepsi gerçek kaymalardaydı. Dosyanın
ortasında başlayan birim hatası (×10) önce hiç düzeltilmiyordu; 24 Aralık değişikliğinden sonra aynı 18 dosyanın 18'inde
"169. kayıttan itibaren 10'a böl" önerildi (bu set daha önce görüldüğü için görülmemiş set sonucu sayılmaz). Değer hatasının
ortancası 0,041, en büyüğü 0,180'di (gerçek 3,0, tahmin 2,82; kalan 0,18 raporda yazılı). Başlangıç en çok 1 kayıt
sapıyordu. Gerçek veride (UCI) ilk kuralla 34 önerinin değer hatası ortanca %17,9'du. Miktar
artık diğer sensörlere sorulduğu için 66 öneride ortanca hata %6,4. En kötüsü hâlâ %91; bu yüzden öneri her zaman insan
onayı bekler. Ölçüm: `docs/evaluation/correction-size.md`.

**CUSUM neden yok?** Proje sahibinin kararıyla çıkarıldı; doğru çalıştığından emin olunamadı. Kayma eğimi Theil–Sen ile
ölçülür.

**Model ne işe yarıyor?** Bulgu üretmez. Yalnızca planı sözcüklere döker ve olası açıklamaları önerir. Model kapalıyken
sonuç aynıdır, yalnızca öneri metinleri yoktur.

**Sınırlamalar?** `docs/final/KNOWN_LIMITATIONS.md`. En önemlileri: zaman adımlarındaki küçük düzensizlik
yakalanmıyor (en az 5 adımın, olağan adımdan en az yüzde 40 sapması gerekir), küçük kaymalar gürültülü döngüde
yerini bulamayabiliyor, yalnızca iki mekanizma (kalibrasyon kayması ve 10'un kuvveti birim hatası) düzeltiliyor ve
fabrika verisi yok.

## Sunum sırası (önerilen)

1. Problem: hatalı sensör verisi rapora sessizce girer (1 dk).
2. Mimari: kurallar, ajanlar, hakem, insan onayı (`FINAL_ARCHITECTURE.md`, 2 dk).
3. Canlı demo: `DEMO_GUIDE.md` 1 → 3 → 4. adımlar (6 dk).
4. Ölçülen sonuçlar ve başarısızlıklar (`EXPERIMENTAL_EVALUATION.md`, 3 dk).
5. Sınırlamalar ve gelecek iş: fabrika verisi, izinle (1 dk).
