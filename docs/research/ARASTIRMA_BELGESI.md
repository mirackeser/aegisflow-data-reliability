# Araştırma belgesi: sensör verisi hatalarını ilişkilerden ve kanıttan bulmak

Bu belge AegisFlow'un araştırma tarafını tek yerde anlatır: soru, mevcut yaklaşımlar, katkı, mimari, algoritmalar, veri,
deney düzeni, ölçütler, sonuçlar ve sınırlar. Bütün sayılar `docs/evaluation/` altındaki ölçüm raporlarından alındı.
Durum tarihi: 27 Aralık 2026.

## 1. Araştırma sorusu

> Çok değişkenli sensör ilişkileri ve kanıta dayalı çok ajanlı inceleme, sensör verisi hatalarının bulunmasını ve hangi
> sensörden kaynaklandığının belirlenmesini, yaygın istatistiksel ve tek değişkenli yöntemlere göre iyileştirir mi?

Soru dört alt soruya bölündü. Kısa cevaplar şöyle:

| Alt soru | Kısa cevap | Bölüm |
|---|---|---|
| Sistem, yaygın yöntemlerden daha çok hata buluyor mu? | Üretilmiş veride evet: 750 hatanın 740'ı, en iyi yaygın yöntemde 403'ü | 8.1 |
| Sensör ilişkileri bu farka katkı yapıyor mu? | Sensörler birbirine bağlıysa evet, bağımsızsa hayır | 8.2 |
| Hatanın kaynağı ve başlangıcı doğru gösteriliyor mu? | Çoğu zaman: hatalı sensör tek başına 750 dosyanın 564'ünde gösterildi | 8.3 |
| Çok ajanlı yapı ve dil modeli tespiti artırıyor mu? | Hayır. Katkıları denetim, izlenebilirlik ve öneri | 8.5 |

Gerçek tesis verisinde etiketli hata bulunmadığı için bu cevaplar gerçek veriye doğrudan taşınamaz (bölüm 9).

## 2. Mevcut yaklaşımlar

| Yaklaşım | Nasıl çalışır | Bu problemdeki eksiği |
|---|---|---|
| Aralık ve üç sigma denetimi | Değeri referansın sınırlarıyla karşılaştırır | Takılı kalan sensörü ve eksik veriyi neredeyse hiç görmez; küçük kaymayı kaçırır |
| Isolation Forest [1], LOF [2] | Kaydı diğer kayıtlardan ne kadar ayrıldığına göre puanlar | Kaydı işaretler, sensörü ve nedeni söylemez |
| Değişim noktası: CUSUM [3], PELT [4] | Serinin düzeyinin değiştiği yeri bulur | Değişikliğin sensörden mi süreçten mi geldiğini söylemez |
| Sensör yeniden kurma: PCA ile hatalı sensör ayırma [5] | Her sensörü diğerlerinden tahmin eder, sapanı ayırır | Sensörlerin birbirine bağlı olmasını gerektirir |
| Derin öğrenme: LSTM ile telemetri tahmini [6] | Normal davranışı öğrenir, tahmin hatasını izler | Çok veri ister, kararını açıklamak zordur |

Karşılaştırma yaparken literatürdeki üç uyarı dikkate alındı:

- Zaman serisi anomali veri setlerinin bir kısmı fazla kolay ya da yanlış etiketlidir; bunlarda alınan yüksek puan
  yanıltıcı olabilir [7].
- Yöntemlerin sırası veri setine göre değişir; tek bir en iyi yöntem yoktur [8].
- Basit yöntemler çoğu zaman güçlü bir ölçüttür ve karşılaştırmadan çıkarılmamalıdır [9].

Dil modelleri için de iki bulgu tasarımı belirledi: Hakem olarak kullanılan modeller sistematik yanlılık gösterir [10] ve
çok ajanlı sistemler tekrar eden biçimlerde başarısız olur [11]. Bu yüzden AegisFlow'da modelin yazdığı hiçbir şey kanıt
sayılmaz.

## 3. Önerilen katkı

Yöntemlerin tek tek hiçbiri yeni değildir. Katkı, bunların nasıl birleştirildiği ve ölçüldüğüdür:

1. **Süreç değişikliğini sensör hatasından ayırmak.** Bir sensörün düzeyi değiştiğinde sistem diğer sensörlere sorar. Hepsi
   birlikte değiştiyse bu bir süreç değişikliği olarak okunur, yalnız biri ayrıldıysa o sensör gösterilir.
2. **Bulgudan açıklamaya kanıtla gitmek.** Aday açıklamalar sabit yoklamalarla sınanır. Destekleyen ve çürüten ölçümler
   saklanır. Hiçbiri tutmazsa sistem "desteklenen aday yok" der.
3. **Neyin bilinmediğini söylemek.** Yetersiz veri, görülmemiş saat ya da çalışma modu ve ayırt edilemeyen durum ayrı ayrı
   bildirilir.
4. **Düzeltmeyi insana bırakmak.** Öneri yalnızca güçlü kanıt varsa yapılır, kopya üzerinde denenir, kaynak dosyaya
   dokunulmaz.
5. **Her katmanı ayrı ölçmek.** Hangi katmanın ne kattığı ve hiçbir şey katmadığı yerler raporlanır.

## 4. Mimari

```mermaid
flowchart LR
  R[Referans dosyalar] --> K[Sabit karşılaştırma]
  Y[Yeni dosya] --> D[Dosya içi kontroller]
  Y --> K
  Y --> S[Değişim noktası ve kayma]
  Y --> I[İlişkiler ve süreç kuralları]
  Y --> T[Sensör ikizi]
  Y --> B[Bağlam profili]
  D & K --> H[Aday açıklamalar ve yoklamalar]
  S --> H
  H --> C[Sonuç: hangi sensör, ne, nereden itibaren]
  S & I & T & B --> C
  C --> O[Düzeltme önerisi, kopyada deneme]
  O --> P[İnsan onayı]
  J[Hakem A27] -. iddiaları kanıtla karşılaştırır .-> C
```

- Bulguyu sabit kontroller üretir. Diğer katmanlar kanıt ekler ve sabit kontrollerin hükmünü değiştirmez.
- 36 rol aynı motorları çağırır. 31'i modelsiz çalışır. Hakem (A27) her iddiayı saklanan kanıtla karşılaştırır.
- Her şey tek bilgisayarda çalışır. Bulut ve ücretli servis yoktur. Dil modeli (`qwen3:4b`) isteğe bağlıdır.

Ayrıntı: [FINAL_ARCHITECTURE.md](../final/FINAL_ARCHITECTURE.md), [AGENT_CATALOG.md](../final/AGENT_CATALOG.md).

## 5. Algoritmalar

| Katman | Modül | Yöntem | Karar kuralı |
|---|---|---|---|
| Sabit karşılaştırma | `baseline.py` | Referansın ondalık dilimleriyle PSI | PSI > 0,25 ve en az 150 değer |
| Değişim noktası | `changepoint.py`, `segments.py` | Ortalama ve varyansın birlikte değiştiği en iyi tek bölünme | Hem sabit eşiği hem sağlam referanslardaki en büyük değeri aşmalı |
| Yavaş kayma | `segments.py` | Theil-Sen eğimi | Aynı iki koşul |
| İlişki | `relations.py` | Kayan pencerede korelasyon | Referans bandının dışında ve ortancadan en az 0,3 uzakta, art arda en az iki pencere |
| Süreç kuralları | `relations.py` | Kişinin yazdığı sınır, aralık, hız, yön ve tepki kuralları | Kuralı bozan kayıtlar gösterilir |
| Sensör ikizi | `twin.py` | En çok 4 ilişkili sensörden en küçük kareler tahmini | Hata, görülmemiş referanstaki en büyük hatanın 1,5 katını art arda iki pencerede aşmalı |
| Hatalı sensörü ayırma | `twin.py` | Ayrılan sensörler sırayla dışarıda bırakılır | Yalnız bir sensör çıkınca diğerleri uyuşuyorsa o sensör |
| Bağlam profili | `profiles.py` | Saat, gün, ay ve çalışma moduna göre ortancalar | Görülmemiş referansta hatayı en az %10 azaltıyorsa kullanılır |
| Ortak kesinti | `outage.py` | Boş kayıt dizilerinin başlangıç ve bitişini karşılaştırma | En az 5 kayıt, en çok 1 kayıt fark; bu kayıtlar çıkınca sensör boş değer kontrolünü geçmeli |
| Düzeltme miktarı | `twin_fix.py` | Ölçülen eksi beklenen değerde basamak arama | İkiz tek sensörü ayırmalı, sensörün kendi açıklaması kalibrasyon kayması olmalı |
| Açıklama | `hypotheses.py` | 12 aday mekanizma, 8 sabit yoklama | Desteklenen, açık ve çürütülen adaylar sıralanır |
| Eğilim | `forecast.py` | Mann-Kendall [12] ve %90 tahmin aralığı | Eğilim anlamlıysa ve tek bir sıçramadan gelmiyorsa |
| Benzer vaka | `cases.py` | Bulgu kümelerinin Jaccard benzerliği | Yalnız insan kararı taşıyan analizler aranır |

Isolation Forest ve LOF, yeni bir paket eklememek için özgün makalelerine göre saf Python ile yazıldı.

CUSUM ürüne eklenmedi, çünkü bu verilerde doğru çalıştığından emin olunamadı. Onun yerine tek değişim noktası ve Theil-Sen
eğimi kullanılıyor.

## 6. Veri

### Kullanılan veri

| Veri | Ne | Etiket | Nerede kullanıldı |
|---|---|---|---|
| Üretilmiş bağımsız sensörler | Birbirine bağlı olmayan üç sensör, dosya başına 400 kayıt | Eklenen hata bilinir | Yöntem karşılaştırması, katman ölçümü |
| Üretilmiş bağlı sensörler | Tek bir yükün sürüklediği üç sensör | Eklenen hata ve süreç değişikliği bilinir | Yöntem karşılaştırması, sensör ikizi |
| Üretilmiş soğutma devresi | Pompa ve debi, kişinin yazdığı kurallar | Eklenen hata bilinir | Süreç kuralları |
| UCI Air Quality [13] | Bir yıllık saatlik gerçek hava kalitesi verisi, 13 sütun | Hata etiketi yok; 120 hata sonradan eklendi | Gerçek veri denemesi |

UCI verisi araştırma amaçlı kullanıma açıktır, ticari kullanıma kapalıdır ve depoya konmamıştır.

### İncelenen ama kullanılmayan veri

| Veri | Neden kullanılmadı |
|---|---|
| SWaT [14], WADI [15] | Erişim için başvuru gerekir ve veri yeniden dağıtılamaz. Etiketler siber saldırıyı gösterir, sensör hatasını değil |
| NASA SMAP/MSL [6] | Etiketler uzay aracı anomalileridir. Verinin kullanım koşulu açık değildir |
| NAB [16] | Çoğu tek değişkenli bilişim ölçümüdür; sensörler arası ilişki sınanamaz |
| TimeEval [8] | Veri seti değil, yöntem karşılaştırma aracıdır. Kurulumu yeni bağımlılık getirir |

## 7. Deney düzeni ve ölçütler

**Düzen**

- Eşikler ölçümden önce sabitlendi. Bir ölçümden sonra tasarım değiştiyse raporda yazıldı ve yeni gruplarla yeniden ölçüldü.
- Yeni ölçümler daha önce kullanılmamış grup numaralarıyla yapıldı. Aynı setin yeniden kullanıldığı yer raporda yazılıdır.
- Bütün yöntemler aynı dosyaları aynı kuralla değerlendirir.
- "Bulundu" demek, yöntemin hatalı sensörü göstermesi ve aynı dosyanın hatasız halinde göstermemiş olması demektir.
- Ana karşılaştırma 840 dosyadır: 13 türden 750 hatalı dosya, 60 sağlam dosya ve sürecin gerçekten değiştiği 30 dosya.

**Ölçütler**

| Ölçüt | Anlamı |
|---|---|
| Duyarlılık (recall), kesinlik (precision), F1 | Bulunan hata oranı, işaretlerin doğruluğu, ikisinin harmonik ortalaması |
| Yanlış alarm | İşaretlenen sağlam dosyalar; süreç değişiklikleri ayrı sayılır |
| İlk sırada ve ilk üçte (Top-1, Top-3) | Doğru açıklamanın sıradaki yeri |
| Başlangıç hatası | Söylenen ilk kayıt ile gerçek başlangıç arasındaki uzaklık |
| Düzeltme doğruluğu | Önerilen düzeltme eklenen büyüklüğün %25 yakınındaysa doğru |
| Süre ve bellek | Dosya başına süre, en yüksek bellek |

Oranlar %95 Wilson aralığıyla [17] verilir. İki yöntem aynı dosyalarda McNemar testiyle [18] karşılaştırılır. Sistem bitmiş
dosyayı değerlendirdiği için zamanda gecikme ölçülmez; onun yerine başlangıç hatası verilir.

## 8. Sonuçlar

### 8.1 Yaygın yöntemlerle karşılaştırma

| Yöntem | Bulunan hata | İşaretlenen sağlam dosya | Hata sanılan süreç değişikliği | F1 |
|---|---|---|---|---|
| Aralık | 363/750 | 7/60 | 17/30 | 0,64 |
| Üç sigma | 403/750 | 6/60 | 14/30 | 0,69 |
| Isolation Forest | 129/750 | 3/60 | 14/30 | 0,29 |
| LOF | 369/750 | 4/60 | 10/30 | 0,65 |
| AegisFlow, yalnız sabit katman | 562/750 | 14/60 | 24/30 | 0,83 |
| AegisFlow, değişim noktasıyla | 617/750 | 17/60 | 24/30 | 0,88 |
| AegisFlow, ilişkilerle | 617/750 | 17/60 | 24/30 | 0,88 |
| AegisFlow, sensör ikiziyle | 653/750 | 17/60 | 24/30 | 0,90 |
| **AegisFlow, tamamı** | **740/750** | **11/60** | **6/30** | **0,98** |

- Tam sistem ile her yöntem arasındaki fark anlamlıdır (McNemar p < 0,001).
- Yaygın yöntemlere sınırları sonradan, onların lehine seçilerek ikinci bir şans verildi. En iyisi 431 hata buldu; sıra değişmedi.
- **Bedeli var.** Tam sistem 60 sağlam dosyanın 11'ini işaretledi; bu, dört yaygın yöntemin hepsinden (3–7) fazladır.

Kaynak: [methods.md](../evaluation/methods.md).

Sonradan referans dosyalarının birbirinden ne kadar farklı olduğu da hesaba katıldı. Yeni dosyalarda yanlış alarm 60 sağlam
dosyanın 10'undan 5'ine indi, bulunan hata 744'ten 739'a düştü. Sayfada bulgu silinmez, yanına bu bilgi yazılır
([reference-variation.md](../evaluation/reference-variation.md)).

### 8.2 İlişkilerin katkısı

- **Sensörler bağımsızken** sabit katman ve değişim noktası 360 hatanın tamamını buldu, yanlış alarm vermedi. İkiz hiçbir şey eklemedi.
- **Sensörler bağlıyken** ikizsiz katmanlar 390 hatanın 257'sini, tam sistem 380'ini buldu.
- **İlişki penceresi tek başına yeni hata bulmadı** (617'ye karşı 617). Katkısı yer bildirmektir: ilişkinin hangi kayıtlarda
  koptuğunu söyler ([relations-benchmark.md](../evaluation/relations-benchmark.md)).
- **Kopan ilişki doğru sensöre bağlandı:** ilk tohumda 231 dosyanın 220'sinde, ikincide 240 dosyanın 229'unda. Hiçbir dosyada
  yanlış sensör suçlanmadı ([relation-attribution.md](../evaluation/relation-attribution.md)).
- **Süreç kuralları** 160 hatanın tamamını buldu. Çıkarılan ilişkiler sızıntıyı 40 dosyanın hiçbirinde görmedi, kural hepsinde
  gördü. Kuralları süreci üretenler yazdığı için bu en iyi durumdur ([process-rules.md](../evaluation/process-rules.md)).
- **Bağlam profili,** günlük döngüde 1 standart sapmalık kaymayı 40 dosyanın 36'sında buldu; sabit katmanlar 8'inde buldu
  ([context-profiles.md](../evaluation/context-profiles.md)).

### 8.3 Kaynağın ve başlangıcın belirlenmesi

- Hatalı sensör, yalnız o sensör olarak 750 dosyanın 564'ünde gösterildi.
- Başlangıç hatasının ortancası 2 kayıttır. Aykırı kayıt sayan yöntemlerde yaklaşık 50 kayıttır.
- Doğru açıklama 360 dosyanın 272'sinde ilk sırada, 296'sında ilk üçteydi. 43 dosyada sistem açıklama vermedi.
- Meydan okuma sayfasında, sonuca bakılmadan seçilen yeni bir tohumla 240 turun 231'inde hata bulundu, 201'inde doğru
  açıklandı. Kaçan 9 turun hepsi küçük boşluktu. Küçük boşluk kuralından sonra aynı turlarda 240 hata bulundu, 211'i doğru
  açıklandı; bu turlar daha önce görülmüştü ([challenge.md](../evaluation/challenge.md),
  [small-gaps.md](../evaluation/small-gaps.md)).

### 8.4 Düzeltme

120 kayma ve birim hatasının 58'inde doğru, 1'inde yanlış büyüklükte öneri yapıldı. 61'inde sistem öneri vermedi ve kararı
insana bıraktı. Sistem emin olmadığında susmayı seçer; bedeli, düzeltilebilecek hataların yarısını elle bırakmasıdır.

Süreç değiştiğinde sağlam bir sensöre düzeltme önerilmesi ayrıca ölçüldü. Düzeltme ajanı sensör ikizine sormadan 100 dosyanın
12'sinde yanlış öneri yaptı, sorunca hiçbirinde yapmadı; doğru önerilerden hiçbiri kaybolmadı
([reference-variation.md](../evaluation/reference-variation.md)).

### 8.5 Ajanlar ve dil modeli

- Dil modeli kapatıldığında kurala dayalı iddialar 560 vakanın 560'ında aynı kaldı.
- Hakem, modelin 1.040 mekanizma iddiasından 80'ini reddetti. Modelin hiçbir önerisi bulgu olarak kabul edilmedi.
- Sonuç olarak çok ajanlı yapı tespit başarısını artırmaz. Getirdiği şey iş bölümü, bağımsız denetim ve her iddianın kanıta
  kadar izlenebilmesidir ([model-contribution.md](../evaluation/model-contribution.md)).

### 8.6 Gerçek veride

UCI verisine eklenen 120 hatada, sütun başına aynı kuralla (27 Aralık 2026 ölçümü):

| Yöntem | Bulunan hata | Değiştirilmemiş dosyada işaretlenen sütun (ortanca, 13 sütunda) |
|---|---|---|
| Aralık | 10/120 | 10 |
| Üç sigma | 29/120 | 7 |
| AegisFlow, sorunlar | 90/120 | 5 |
| AegisFlow, ek sorularla | 94/120 | 4 |
| AegisFlow, sorunlar, küçük boşluk kuralından sonra | 80/120 | 5 |

Son satır bir bedeldir. Kural, gerçek kesinti yaşayan sütunları artık baştan işaretler. Zaten işaretli bir sütuna eklenen hata
bulunmuş sayılmaz ([small-gaps.md](../evaluation/small-gaps.md)). Aşağıdaki sayılar kuraldan öncedir.

Değiştirilmemiş 26 dosya çiftinin hiçbiri tamamen temiz çıkmadı. Bu işaretlerin kaçının gerçek hata olduğu bilinmiyor, çünkü
veride hata etiketi yok ([baseline-methods.md](../evaluation/baseline-methods.md)).

Ek sorular şunlardır: sensörler birlikte mi değişti, sensör saatinin olağan düzeyinde mi, referanslar kendi aralarında da bu
kadar farklı mı? Bu sorular gerçek veride hiçbir hatayı gizlemedi, ama üretilmiş verideki kadar da rahatlatmadı.
Değiştirilmemiş dosyalardaki işaretli sütunlar tek referansla 121'den 118'e, üç referansla 90'dan 79'a indi. Sensör ikizi
100 hatanın yalnız 10'unda bozuk sensörün adını verdi. Hata yüzünden yeni bir ad verdiği 11 durumun 10'unda ad doğruydu
([real-data-second-looks.md](../evaluation/real-data-second-looks.md)).

Bu ölçüm yeni bir katman doğurdu. Değiştirilmemiş dosyalardaki 131 sorunun 81'i boş değerdi ve çoğunda cihazın bütün
sensörleri aynı anda susmuştu. Birlikte susan sensörler artık tek olay olarak gösteriliyor. Okunacak sorun sayısı küçük
boşluk kuralıyla birlikte 162'den 95'e indi. Eklenen 165 tek sensör kesintisinin hiçbiri ortak kesintiye karışmadı. Fikir bu veriden çıktığı için sonuç
görülmemiş veri sonucu sayılmaz ([shared-outages.md](../evaluation/shared-outages.md)).

### 8.7 Düzeltme miktarı ve referans sayısı

Gerçek veri iki zayıflık gösterdi. İkisi de ölçülerek azaltıldı.

Düzeltme ajanı kaymanın miktarını yalnız sensörün kendi seviyesinden alıyordu. Süreç de hareket edince miktar yanlış
çıkıyordu. Artık ikiz tek bir sensörü ayırdığında miktar, diğer sensörlere göre beklenen değerden hesaplanıyor. İki tahmin
%25'ten fazla ayrılırsa karar insana kalıyor. Yeni 100 dosyada doğru düzeltme 1'den 52'ye çıktı. UCI verisinde öneri sayısı
34'ten 66'ya çıktı, ortanca hata %17,9'dan %6,4'e indi. En büyük hata hâlâ %91'dir
([correction-size.md](../evaluation/correction-size.md)).

Tek referans dosyasıyla sağlam 100 dosyanın 64'ü işaretlendi, beş referansla 22'si. Hataların 400'de 398'i her durumda
bulundu. Sayfa, bulgular üçten az referansa dayanıyorsa bunu söylüyor
([reference-count.md](../evaluation/reference-count.md)).

### 8.8 Etiketli gerçek deney: SKAB

SKAB, bir su devresinde yapılmış 34 deneydir ve arızalı kayıtları etiketlidir [19]. Bir deney, arızası referans bölümünde
başladığı için dışarıda kaldı. Her deneyin ilk 400 kaydı referans alındı:

| Yöntem | İşaretlenen arızalı pencere | İşaretlenen sağlam pencere |
|---|---|---|
| Aralık | 30/33 | 9/32 |
| Üç sigma | 31/33 | 14/32 |
| Isolation Forest | 19/33 | 2/32 |
| LOF | 29/33 | 10/32 |
| AegisFlow, bütün kartlar | 33/33 | 32/32 |

**AegisFlow bu düzenekte arızayı sağlamdan ayıramadı.** Sağlam süreç de yavaşça kayıyor: 32 deneyin
15'inde sıcaklığın ortalaması, arıza başlamadan önce referanstan en az bir standart sapma uzaklaşmış. AegisFlow dağılımın aynı olup olmadığını sorar ve burada doğru cevap "hayır"dır. Üç
sigma ise yalnızca görülmüş sınırın dışına çıkan kayıtları sayar ve kayan bir süreçte daha iyi çalışır. SKAB'daki arızalar
süreç arızasıdır; AegisFlow sensör ve veri hataları için yapıldı.

Referansların kendi oynaklığını süzgeç yapmak denendi. Beş ayrı deney referans alındığında işaretlenen sağlam pencere 32'den
5'e, arızalı pencere 33'ten 10'a indi. Gizlediği, kazandırdığından çok olduğu için eklenmedi
([real-data-skab.md](../evaluation/real-data-skab.md)).

Bunun yerine 28 Aralık'ta sayfanın iki grubu ele alındı: "Sorunlar" ve "İncelenecek değişimler". Yalnızca referansların kendi
aralarında da görülen büyüklükteki bir fark artık ikinci grupta duruyor. Aynı incelemede bir hata bulundu: referans aralığı bütün
dosyalardan değil, tek dosyadan hesaplanıyordu. Beş referansla sonuç
([moving-process.md](../evaluation/moving-process.md)):

| "Sorun" denen pencere | Arızalı | Sağlam |
|---|---|---|
| Üç sigma | 21/33 | 7/33 |
| AegisFlow, önce | 32/33 | 18/33 |
| AegisFlow, şimdi | 25/33 | 8/33 |

Bedeli, üretilmiş 390 arızanın 15'inin "Sorunlar"dan "İncelenecek değişimler"e geçmesidir. Tam olarak bozuk sensörü gösterme
ise 224'ten 242'ye çıktı. SKAB daha önce görüldüğü için bu, görülmemiş veri sonucu değildir.

Aynı kural iki yanıta daha uygulandı: sensörler referanslardaki gibi birlikte hareket ettiyse ya da saatine, gününe veya çalışma
moduna göre olağan seviyedeyse. Son hâli hiç kullanılmamış 30 sentetik grupta bir kez ölçüldü: yalnız sürecin değiştiği dosyalarda
"sorun" 18/30'dan 0/30'a, sağlam dosyalarda 6/30'dan 1/30'a indi; tam olarak bozuk sensörü gösterme 228'den 261'e çıktı (390 arıza).

### 8.9 Maliyet

Tam analiz dosya başına ortalama 0,63 saniye, yaygın yöntemler en çok 0,03 saniye sürdü. Sürenin çoğu değişim noktasına
gider. Bu süreler tek bilgisayarda bir kez ölçüldü.

## 9. Sınırlar

- **Ana sonuçlar üretilmiş veridendir ve en iyi durumu gösterir.** Hataları, kontrolleri ve süreçleri aynı kişi yazdı.
- **Kayan gerçek süreçte sağlam veri de işaretlenir.** Etiketli gerçek deneyde beş referansla bile 33 sağlam
  pencerenin 8'inde "sorun" çıktı.
  Çalışan bir tesisten etiketli veri yoktu.
- Karşılaştırılan yöntemlerin yalın halleri kullanıldı. Eğitilmiş derin öğrenme modelleriyle karşılaştırma yapılmadı.
- Sensör ikizi en az üç bağlı sensör ister. İki sensörle hangisinin bozulduğu ayırt edilemez.
- "Olsaydı" sorusu, bir sensör elle değiştirildiğinde yanlış cevap verir (80 dosyanın hiçbirinde doğru değil,
  [sensor-twin.md](../evaluation/sensor-twin.md)). Veri birlikteliği gösterir, nedeni göstermez.
- Kayma ile sıçrama aynı sensördeyken 1 standart sapmalık kayma çoğu zaman açıklanamaz (9 turun 3'ü).
- Saati geciken sensör en zor hatadır (30 dosyanın 25'i).
- Aylık profil yalnızca birim testleriyle sınandı.

Tam liste: [KNOWN_LIMITATIONS.md](../final/KNOWN_LIMITATIONS.md).

## 10. Sonraki adım

İlk iş, yavaş kayan süreçlerde sağlam oynaklığı arızadan ayıran bir karar kuralıdır ve SKAB dışındaki bir veride sınanmalıdır.
Eksik olan ikinci şey çalışan bir tesisin etiketli verisidir. Bakım kayıtlı veri, kesinliğin gerçek kullanımda ölçülmesini
sağlar. Bunun için şirketin izni gerekir.

## Kaynaklar

1. Liu, F. T., Ting, K. M., Zhou, Z.-H. (2008). Isolation Forest. *IEEE ICDM*, 413–422. doi:10.1109/ICDM.2008.17
2. Breunig, M. M., Kriegel, H.-P., Ng, R. T., Sander, J. (2000). LOF: Identifying Density-Based Local Outliers. *ACM SIGMOD*, 93–104. doi:10.1145/342009.335388
3. Page, E. S. (1954). Continuous Inspection Schemes. *Biometrika*, 41(1–2), 100–115. doi:10.1093/biomet/41.1-2.100
4. Killick, R., Fearnhead, P., Eckley, I. A. (2012). Optimal Detection of Changepoints With a Linear Computational Cost. *Journal of the American Statistical Association*, 107(500), 1590–1598. doi:10.1080/01621459.2012.737745
5. Dunia, R., Qin, S. J., Edgar, T. F., McAvoy, T. J. (1996). Identification of Faulty Sensors Using Principal Component Analysis. *AIChE Journal*, 42(10), 2797–2812. doi:10.1002/aic.690421011
6. Hundman, K., Constantinou, V., Laporte, C., Colwell, I., Soderstrom, T. (2018). Detecting Spacecraft Anomalies Using LSTMs and Nonparametric Dynamic Thresholding. *ACM SIGKDD*, 387–395. doi:10.1145/3219819.3219845
7. Wu, R., Keogh, E. (2021). Current Time Series Anomaly Detection Benchmarks are Flawed and are Creating the Illusion of Progress. *IEEE Transactions on Knowledge and Data Engineering*. doi:10.1109/TKDE.2021.3112126
8. Schmidl, S., Wenig, P., Papenbrock, T. (2022). Anomaly Detection in Time Series: A Comprehensive Evaluation. *Proceedings of the VLDB Endowment*, 15(9), 1779–1797. doi:10.14778/3538598.3538602
9. Sarfraz, M. S., Chen, M.-Y., Layer, L., Peng, K. ve diğerleri (2024). Position: Quo Vadis, Unsupervised Time Series Anomaly Detection? *ICML*. arXiv:2405.02678
10. Zheng, L., Chiang, W.-L., Sheng, Y., Zhuang, S. ve diğerleri (2023). Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena. arXiv:2306.05685
11. Cemri, M., Pan, M. Z., Yang, S., Agrawal, L. A. ve diğerleri (2025). Why Do Multi-Agent LLM Systems Fail? arXiv:2503.13657
12. Mann, H. B. (1945). Nonparametric Tests Against Trend. *Econometrica*, 13(3), 245. doi:10.2307/1907187
13. De Vito, S., Massera, E., Piga, M., Martinotto, L., Di Francia, G. (2008). On Field Calibration of an Electronic Nose for Benzene Estimation in an Urban Pollution Monitoring Scenario. *Sensors and Actuators B: Chemical*, 129(2), 750–757. doi:10.1016/j.snb.2007.09.060
14. Mathur, A. P., Tippenhauer, N. O. (2016). SWaT: A Water Treatment Testbed for Research and Training on ICS Security. *CySWater*, 31–36. doi:10.1109/CySWater.2016.7469060
15. Ahmed, C. M., Palleti, V. R., Mathur, A. P. (2017). WADI. *CySWATER*, 25–28. doi:10.1145/3055366.3055375
16. Lavin, A., Ahmad, S. (2015). Evaluating Real-Time Anomaly Detection Algorithms: The Numenta Anomaly Benchmark. *IEEE ICMLA*, 38–44. doi:10.1109/ICMLA.2015.141
17. Wilson, E. B. (1927). Probable Inference, the Law of Succession, and Statistical Inference. *Journal of the American Statistical Association*, 22(158), 209–212. doi:10.1080/01621459.1927.10502953
18. McNemar, Q. (1947). Note on the Sampling Error of the Difference Between Correlated Proportions or Percentages. *Psychometrika*, 12(2), 153–157. doi:10.1007/BF02295996
19. Katser, I. D., Kozitsin, V. O. (2020). Skoltech Anomaly Benchmark (SKAB). *Kaggle*. doi:10.34740/KAGGLE/DSV/1693952
