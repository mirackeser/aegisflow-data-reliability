# Demo rehberi

Sunumda sistemi baştan sona göstermek için adımlar. Bütün dosyalar sentetiktir (üretilmiş veri; fabrika verisi değil).
Her şey bilgisayarda çalışır, internet gerekmez.

## Başlatma

```bash
python3 apps/local/workbench.py --state-dir /tmp/aegis-sunum --open
```

Tarayıcı oturum açılmış olarak açılır. Yerel model (Ollama) açıksa ajanların model rolleri de çalışır; kapalıysa kural
tabanlı roller yine çalışır, model rolleri "kanıt gerekli" der.

## Kullanım kolaylıkları

- **Rehberli tur**: Analiz sayfasının üstündeki **Rehberli tur** düğmesi. Sayfada sonuç yoksa önce sentetik kalibrasyon
  örneğini çalıştırır, sonra dosyalar, sonuç, bulgu kartları, sağlık matrisi, sensör ilişkileri, model yorumu, insan
  kararı, ajanlar ve meydan okuma bölümlerini sırayla aydınlatıp iki cümleyle anlatır. ← → ile gezilir, Esc kapatır.
- **Komut paleti**: Ctrl+K (Mac'te ⌘K) ya da yazı alanı dışında `/`. Sayfa, örnek veya işlem adı yazılır ("birim",
  "geçmiş", "zincir"); Türkçe karakter gerekmez. `?` kısayolları gösterir, Analiz sayfasında Ctrl+Enter analizi başlatır.
- **Analiz öncesi kontrol**: dosyalar seçilince, analizden önce kayıt sayısı, zaman sütunu, ortak sensörler ve eksik
  ya da fazla sütunlar gösterilir. Yalnızca dosyaları okur; analizin sonucunu değiştirmez.
- **Geçmişten açma**: kayıtlı bir analiz, yapıldığı günkü gibi açılır; ilişki haritası, sensör ikizi, bağlam profili ve
  değişim noktaları da kayıtla birlikte saklanır. Ham dosyalar saklanmaz. Bu özellikten önce kaydedilenlerde bu paneller
  yoktur.
- **Geçmişte arama**: dosya, referans, sensör adı, insan notu ya da "sorun", "temiz" gibi durum kelimeleriyle.
- **Silmeyi geri al**: silinen analiz 8 saniye boyunca **Geri al** ile geri gelir; süre dolunca silinir ve mühürlü
  defterde "silindi" olarak kayda geçer.

## 1. Kalibrasyon kayması ve onaylı düzeltme (yaklaşık 3 dk)

1. **Analiz** sayfasında "Kalibrasyon kayması" örneğine bas.
2. Sonuç turuncu, "1 sorun bulundu": temp_c referanstan kaymış. Ajan paneli 36 rolün çalışmasını gösterir.
3. Aşağıda **Önerilen düzeltme** kutusu: "temp_c: 3,22 çıkar (kalibrasyon kayması)", "Kopyada denendi: temp_c bulgusu
   kalktı. Yeni bulgu çıkmadı."
4. **Onayla** → **Düzeltilmiş kopyayı hazırla**. Ekranda: 400 değer düzeltildi, ortalama 23,2281 → 20,0077, diğer
   sütunlar ve kayıtlar aynı, dosyanın SHA-256 değeri değişmedi (öncesinde ve sonrasında okundu).
5. **Düzeltilmiş kopyayı indir (CSV)** ve **Düzeltme raporunu indir (JSON)**.

Vurgulanacak nokta: ajan hiçbir şeyi kendisi uygulamaz. Kararı insan verir. Yüklenen dosya hiç değişmez. Kopya
yalnızca o çalıştırmanın analiz ettiği dosyadan (SHA-256 ile kontrol edilir) hazırlanır.

**Geçmiş vakalar (yaklaşık 1 dk).** "Birim hatası" örneğini çalıştır. **Senin kararın** kutusunda "Gerçek sorun"u seç,
bir not yaz (örneğin "Basınç vericisi yanlış birime ayarlanmış") ve kaydet. Aynı örneği bir daha çalıştır. **Buna
benzeyen geçmiş vakalar** kartı önceki analizi kararı, notu ve tarihiyle gösterir: "bulguların %100 kadarı ortak",
"Ortak: Dağılım kayması · pressure_kpa, Birim değişikliği · pressure_kpa". "Kalibrasyon kayması" örneğinde kart "benzer
yok" der. Önceki karar yalnızca bilgi için gösterilir: yeni analizin sonucunu ya da kararını değiştirmez, ona dayanarak
hiçbir düzeltme yapılmaz. Ölçüm: `docs/evaluation/cases.md`.

**Referansı güncelleme (yaklaşık 1 dk).** "Kalibrasyon kayması" örneğini çalıştır ve **Senin kararın** kutusunda
"Yanlış alarm"ı seçip kaydet: süreç gerçekten değişmiş, sensör sağlam. Altında **Referans bu dosyayla güncellensin mi?**
paneli açılır. "Bu dosyayı ekle" ya da "Yeni çalışma noktası"nı seç ve **Yeni referansı kontrol et**'e bas. Ekranda:
"Yeni referansla bulunan deneme arızaları: 6 arızadan 6" ve her sensörün referans ortalamasının ne kadar kayacağı.
Yeni set yalnızca sen kaydedersen ve yeni bir adla kaydedilir. Var olan bir ad seçilirse sistem reddeder, eski set
değişmez. Vurgulanacak nokta: tek seferlik bir süreç değişiminden sonra "Yeni çalışma noktası" yanlış alarmları 280'den
41'e indirdi. Yavaş kaymada referans güncellemesi işe yaramadı. Yanlışlıkla "yanlış alarm" denmiş birim hatası ve takılı
sensör her zaman engellendi, küçük bir kalibrasyon kayması engellenmedi. Ölçüm: `docs/evaluation/reference-update.md`.

## 2. Dosyanın ortasında başlayan kayma (yaklaşık 1 dk)

Referans: `apps/local/examples/reference.csv`, yeni dosya: `docs/demo/sentetik_ara_kayma.csv`.
Sonuç sarı: "İncelenmesi gereken 1 değişim var". Seviye 201. kayıtta değişiyor, ani bir basamak. Sabit kontroller bunu
sorun saymaz; değişim noktası analizi (A20) yerini bulur.

## 3. Sensör saatinin kayması (yaklaşık 1 dk)

Referans: `docs/demo/sentetik_iliskili_referans.csv`, yeni dosya: `docs/demo/sentetik_saat_kaymasi.csv`.
Sabit kontrollerin hepsi geçer (13/13). Ajanlar bitince sonuç sarıya döner. **Sensörler arası zamanlama** kutusunda şu
yazar: "pressure_kpa, flow_lpm sensörüne göre 4 kayıt geç (referanslarda 0); korelasyon bu gecikmede 0,9927,
referanstaki gecikmede 0,4809". Değerler doğru olabilir, ama yanlış zamana kaydedilmiştir.
Aşağıdaki **Sensör ilişkileri ve arıza zaman çizelgesi** kutusunda aynı şey haritada görünür: "1 kopan ilişki",
flow_lpm ile pressure_kpa arasındaki çizgi kırmızı ve kesikli, etiketi "0,99 → 0,48".
Kutunun altındaki **Pencere analizi** bölümü ilişkinin hangi kayıtlarda koptuğunu yazar. Saat kayması dosyanın tamamını
etkilediği için burada "1–400. kayıtlarda korelasyon 0,43; referanslarda 0,99" yazar. Altında kopukluğun nedenine dair
not çıkar: "İki sensörün de kendi başına bir bulgusu yok: değişen, aralarındaki ilişki, iki sensörün zaman hizası ya da
süreç olabilir." Bir sensörde arıza mekanizması desteklenseydi not o sensörü gösterirdi. Ölçüm:
`docs/evaluation/relation-attribution.md`. 471 dosyada kanıt %95 oranında tam olarak değişen sensörü gösterdi; hiçbir
dosyada sağlam sensör suçlanmadı.
İstersen **Sensör kartları → Süreç kuralları** bölümünden süreç bilgisiyle bir kural ekle, örneğin "temp_c en
fazla flow_lpm + 10". Sonra yeniden analiz et. Kural bozulursa **Fiziksel kural** olarak, kayıt aralığıyla birlikte
listelenir. Referanslar da kurala uymuyorsa sayfa bunu söyler: "kuralı gözden geçir". Kural hiçbir dosyayı değiştirmez.
Ölçüm: `docs/evaluation/relations-benchmark.md`. 80 sağlam dosyada yanlış alarm yok. Pencere analizi, dosyanın
ortasında başlayan kopmaların 17–18'ini bütün dosyaya bakan kuraldan fazla bulur.

**Süreç bilgisi (yaklaşık 2 dk).** Referans `docs/demo/sentetik_sogutma_referans.csv`, yeni dosya
`docs/demo/sentetik_sogutma_yeni.csv`. İlk analizde 13 kontrolün hepsi geçer, yine de sonuç sarıdır:
"İncelenmesi gereken 1 değişim var". Sayfa pump ile flow'un artık birbirine uymadığını yazar, ama hangisinin değiştiğini
söyleyemez. Şimdi **Süreç kuralları** bölümünden iki kural ekle: "flow bir
aralıkta kalır, en çok 0,8, yalnızca pump 0,5 altındayken, oturma süresi 6" ve "pump en az 0,5 yükselince flow en geç 5
kayıt içinde en az 3 artmalı". Yeniden analiz et. Sonuç "tutarsız" olur ve iki süreç kuralı bulgusu çıkar. Zamansal kural
şunu yazar: 5 yükselişin 3'ünde tepki gelmedi, ilki 251. kayıtta, akış gereken değişime 13 kayıt sonra ulaştı.
Vurgulanacak nokta: hiçbir fizik kuralı koda gömülü değildir, kuralı süreci bilen kişi yazar. Referans da kuralı bozuyorsa
bulgu sayılmaz, sayfa kuralı gözden geçirmeyi ister. Ölçüm: `docs/evaluation/process-rules.md`.

**Ortak kesinti (yaklaşık 1 dk).** Referans `docs/demo/sentetik_kesinti_referans.csv`, yeni dosya
`docs/demo/sentetik_kesinti_cihaz.csv`. Yedi sensörün yedisi de boş değer kontrolünden kalır, ama sayfa yedi ayrı arıza
yerine tek kart gösterir: "7 sensör aynı anda sustu", 52–118. kayıtlar. "7 bulguyu tek tek göster" ile bulguların hepsi
açılır, hiçbiri silinmemiştir. Vurgulanacak nokta: bu özellik gerçek veri ölçümünden doğdu. UCI verisinde okunacak sorun
sayısı 162'den 95'e indi. Ölçüm: `docs/evaluation/shared-outages.md`.

**Sensör ikizi (yaklaşık 2 dk).** Referans `docs/demo/sentetik_ikiz_referans.csv`, yeni dosya
`docs/demo/sentetik_ikiz_ariza.csv`. Sabit kontrollerin hiçbiri sorun bulmaz, ama sonuç "İncelenmesi gereken 1 değişim var"
der. **Sensör ikizi** kutusunda "Uyumsuz olan temp_c" yazar: 181–400. kayıtlarda diğer iki sensöre göre olması gerekenden
ortalama 2,97 yüksek. Grafikte ölçülen çizgi beklenen çizginin üstüne çıkar. Şimdi yeni dosya olarak
`sentetik_ikiz_surec.csv` seç. Bu kez üç sensör de değişmiştir ve sayfa 3 değişim listeler, ama ikiz "Sensörler uyumlu"
der ve sonuç kutusu üç sensörün birlikte değiştiğini, bunun süreç değişimine benzediğini yazar. Vurgulanacak nokta: aynı araç arızalı sensörü süreç değişiminden ayırır.
Kutunun altındaki **Ya bir sensör başka bir değer gösterseydi?** bölümünde temp_c seç ve seviyeyi 36,85 dolayına (%20
aşağı) çek: current_a için 12,29 yerine yaklaşık 9,34, pressure_kpa için 297,2 yerine yaklaşık 326,3 beklenir. Bu,
referansların o seviyede gösterdiğidir; süreci elle değiştirmenin sonucunu söylemez. Ölçüm:
`docs/evaluation/sensor-twin.md`. İkizi olan arızalı sensör 240 dosyanın hepsinde bulundu, 80 süreç değişiminin hiçbiri
arıza sanılmadı. Veri üretilmiş veridir, en iyi durumu gösterir.

**Süreç hareket ederken düzeltme (yaklaşık 2 dk).** Referans olarak `docs/demo/sentetik_duzeltme_referans_1.csv`, `_2.csv` ve
`_3.csv` dosyalarının üçünü birden, yeni dosya olarak `docs/demo/sentetik_duzeltme_yeni.csv` seç. temp_c 106. kayıttan
itibaren 6,46 yüksek okur, ama makinenin yükü de sürekli değiştiği için seviyeye bakan kural miktarı bulamaz. Ajanlar
bitince **Önerilen düzeltme** kutusu "106. kayıttan itibaren 6,468 çıkar" der ve miktarın diğer sensörlerden geldiğini
yazar. Vurgulanacak nokta: sistem "bu sensör, diğerlerine göre ne okumalıydı?" sorusunu sorar. Ölçüm:
`docs/evaluation/correction-size.md`.

**Excel biçimli dosya ve küçük boşluk (yaklaşık 1 dk).** Referans olarak aynı üç `sentetik_duzeltme_referans` dosyası, yeni
dosya olarak `docs/demo/sentetik_excel_bicimi.csv`. Dosya Türkçe Excel'in yazdığı gibidir: noktalı virgül, ondalık virgül,
`01.01.2026`, ayrı saat sütunu ve 20 hücrede `NaN`. Sayfa "1 sorun bulundu" der (pressure_kpa boş oranı 0'dan %5'e çıkmış)
ve sonuç kutusunda neyi nasıl okuduğunu tek tek yazar. Vurgulanacak nokta: sistem dosyayı sessizce yorumlamaz.
Ölçüm: `docs/evaluation/small-gaps.md`.

**Bağlam profili (yaklaşık 2 dk).** Referans `docs/demo/sentetik_baglam_referans.csv`, yeni dosya
`docs/demo/sentetik_baglam_ariza.csv`. temp_c gün içinde kendiliğinden inip çıkar, bu yüzden sabit kontroller 1,5
derecelik kaymayı görmez. **Bağlam profili** kutusu "Olağan dışı: temp_c" der ve grafikte noktalar günün hemen her
saatinde olağan çizginin üstündedir. Sonra yeni dosya olarak `sentetik_baglam_mod.csv` seç: makine yalnızca daha uzun
çalışmıştır. Sonuç "sorun" değil, "İncelenmesi gereken 2 değişim var" olur: sayfa current_a'nın o çalışma modunda olağan
seviyesinde olduğunu, state sütununda ise yalnızca modların süresinin değiştiğini yazar. Vurgulanacak nokta: aynı değer bir saatte olağan, başka bir saatte arıza olabilir.

## 4. Dosyalar arasında yavaş kayma (yaklaşık 2 dk)

Referans `apps/local/examples/reference.csv` ile sırayla `docs/demo/sentetik_hafta_1.csv` … `sentetik_hafta_4.csv`
dosyalarını analiz et. Sonra **Geçmiş** sayfasını aç. **Analizler boyunca sensör sağlığı** tablosunda temp_c
satırı turuncuya döner. Üstte şu yazar: "son analizlerin her birinde referanstan biraz daha uzaklaşıyor: +0,4 → +0,7
→ +1 referans standart sapması". Tek tek bakınca ilk dosyalar sorunsuz görünür; asıl sinyal dizinin kendisidir.
Tablonun **Durum** sütunu sabit kurallarla sensörün durumunu yazar: bir değişimde "bozuluyor", art arda ikincisinde
"karantina önerisi", sonra temiz bir analizde "toparlanıyor", ikinci temiz analizde yeniden "sağlam". Karantina bir
öneridir; hiçbir değer değiştirilmez ya da doldurulmaz.

**Eğilim nereye gidiyor (yaklaşık 1 dk).** `sentetik_hafta_5.csv` dosyasını da analiz et ve **Geçmiş** sayfasına dön.
Sağlık tablosunun altındaki panelde temp_c için şu yazar: "Eğilim böyle sürerse yaklaşık 3 analiz sonra 2 referans
standart sapmasına ulaşır (2 ile 4 analiz arası)" ve "Sonraki analiz: +1,56 bekleniyor, +1,39 ile +1,73 arası". Şimdi
`sentetik_hafta_6.csv` dosyasını analiz et: gerçek uzaklık +1,5 çıkar ve sayfa kendi tahminini sınar: "önceki
tahminler: 1 tahminin 1 tanesi aralığında çıktı". Vurgulanacak nokta: sistem gün ya da kalan ömür söylemez, çünkü
sensörün fiziksel ömrünü bilmez. Eğilim yoksa ya da seviye bir kez sıçradıysa tahmin yapmaz ve nedenini yazar. Ölçüm:
`docs/evaluation/trend-forecast.md`. Eğilim yokken ve tek sıçramada 200'er denemenin hiçbirinde tahmin yapılmadı; kayan
serilerde "sınıra ulaşır" denen 228 durumun 221'inde gerçekten ulaştı. Yeni başlayan kaymada geç kalır (%30).

## 5. Sisteme meydan oku (yaklaşık 2 dk)

Analiz sayfasındaki **Sisteme meydan oku** kutusunda arıza türünü, sensörü ve büyüklüğü hocaya seçtir ya da "gizli"
bırak. Sayfa arızayı sağlam örnek dosyanın bir kopyasına tarayıcıda ekler; sunucu ve ajanlar ne eklendiğini bilmez.
Sonuç çıktıktan sonra ne eklendiği açılır ve dört soru puanlanır: bulundu mu, yalnız o sensör mü, açıklama doğru mu,
başlangıç 5 kayıt içinde mi. 120 turluk ölçüm `docs/evaluation/challenge.md` içinde. Boşluk arızasında zaman
çizelgesi boş okumaların başladığı kaydı gösterir.

Arıza bir dağılım kayması bulgusu verirse kartın altında bir not çıkar. Not, aynı kontrolü dosyanın değişim noktasından
önceki ve sonraki parçalarına ayrı ayrı uygular. Örneğin: "229. ve sonraki kayıtlar olmasaydı bu kontrol geçerdi: 1–228.
kayıtlarda PSI 0,10, 229. kayıttan itibaren 3,98". Kayma dosyanın tamamındaysa not bunu söyler. Ölçüm:
`docs/evaluation/counterfactual.md`. 452 dosyanın 451'inde beklenen sonuç çıktı, bölünme noktası gerçek başlangıca 10
kayıttan yakındı ve sağlam sensörlerde hiç not çıkmadı.

Referans dosyaları birbirinden de bu kadar farklıysa kartta "bu olağan değişkenlik olabilir" notu çıkar. Bulgu silinmez.
Süreç değiştiğinde ve sensörler birlikte hareket ettiğinde A30 düzeltme önermez, kararı insana bırakır
(`docs/evaluation/reference-variation.md`).

**Arıza sayısı** seçimini "İki arıza" yaparsan ikinci bir arıza gizlice başka bir sensöre eklenir. Her arıza ayrı
puanlanır. Bir soru daha sorulur: yerleştirilenler dışında bir sensör işaret edildi mi? 120 turluk iki ölçümde 240
arızanın 218'i ve 225'i bulundu. Bu, tek arızalı oranla aynı düzeyde. Hiçbir turda başka bir sensör işaret edilmedi.
"İki sensörde aynı arıza" seçimi, ortak bir besleme ya da kayıt cihazı arızası gibi, aynı arızayı aynı kayıttan itibaren
iki sensöre ekler.

Arıza türleri arasında aralıklı kayma, değiştirilmiş sensör ve "kayma ve sıçrama birlikte" de var. Yeni 240 turda arıza
231 turda bulundu, 201 turda doğru açıklandı. Kayma ve sıçrama birlikteyken 1 standart sapmalık küçük kayma çoğu zaman
açıklanamaz (9 turun 3'ü).

Aynı sensörde kalibrasyon kayması ve gürültü birlikte olduğunda sistem yanlış bir açıklama uydurmaz, "Desteklenen aday
yok" der. Ölçüm: `docs/evaluation/multi-fault.md`.

Ölçümle desteklemek için: `docs/evaluation/layer-benchmark.md`. 240 eklenmiş arızada referans karşılaştırması,
dosya içi kontroller ve değişim noktası tek başına %42–72 bulur; üçü birlikte %99 (McNemar p < 0,001). 30 sağlam
dosyada 90 sensörde yanlış alarm yok.

## 6. Mühürlü kayıt defteri (yaklaşık 1 dk)

**Geçmiş** sayfasında **Zinciri doğrula** düğmesine bas. Kayıtlı her analiz, model yorumu, karar ve silme bir SHA-256
zincirine bir giriş olarak eklenmiştir. Sonuç "zincir sağlam; kayıtlı analizlerin hepsi son mührüyle eşleşiyor" olur ve
son mühür (zincir başı) yazılır. Bir analizin sonucu `analyses.json` içinde elle "tutarlı"ya çevrilirse, sunucu yeniden
başladıktan sonraki doğrulamada o analiz kırmızı "Mühür eşleşmiyor" ile işaretlenir. Bunu yalnızca deneme durum
klasöründe göster; gerçek kayıtlara dokunma.

## 7. Ajan ofisi ve Kalite (isteğe bağlı)

- **Ajan ofisi**: her rolün ne yaptığı, hangi aracı kullandığı ve neden çalışmadığı.
- **Kalite**: sentetik değerlendirmede yöntemlerin karşılaştırması (`docs/final/EXPERIMENTAL_EVALUATION.md`).

## Sık sorulabilecek sorular

- *Yeşil sonuç verinin doğru olduğunu mu gösterir?* Hayır. Yalnızca çalışan kontrollerin fark bulmadığını gösterir.
- *Model yanlış bir şey söylerse?* Hakem (A27) kanıta dayanmayan her iddiayı reddeder. Düzeltmeyi model değil,
  kural tabanlı A30 önerir.
- *Gerçek veride ne kadar doğru?* Etiketli tek gerçek veride (SKAB su devresi) beş referansla arızalı
  33 pencerenin 25'inde, sağlam 33 pencerenin 8'inde "sorun" dedi (3-sigma 21 ve 7). Uyarı "farklı" demektir, "arızalı" değil. UCI verisinde yalnızca yöntemlerin ne sıklıkta uyarı
  verdiği ve yerleştirilen kaymaların bulunup bulunmadığı ölçüldü; kesinlik (precision) iddia edilmez.
