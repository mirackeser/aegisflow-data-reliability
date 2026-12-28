# Demo: 5 dakikalık senaryo

Bu senaryodaki veriler **sentetiktir**: bilgisayarda üretilmiştir, tesis ya da gerçek sensör verisi değildir.

## Dosyalar

| Rol | Dosya | İçerik |
| --- | --- | --- |
| Referans (sağlam) | [`apps/local/examples/reference.csv`](../apps/local/examples/reference.csv) | Sayfadaki örneklerin sentetik referansı: 400 kayıt; sütunlar `ts`, `temp_c`, `pressure_kpa`, `flow_lpm` |
| Yeni dosya | [`docs/demo/sentetik_yeni_dosya.csv`](demo/sentetik_yeni_dosya.csv) | Sentetik `healthy.csv` üzerine iki hata eklendi: `pressure_kpa` her satırda 10 kat büyük (birim hatası) ve `flow_lpm`'de 3 büyük sıçrama (81, 171 ve 311. kayıtlarda 48,0 · 52,5 · 45,0; olağan değer 5 civarı) |

Yeni dosyayı yeniden üretmek için: `python3 tools/build_demo_file.py`. Testler, depodaki dosyanın bu araçla birebir aynı
olduğunu denetler.

## Kurulum (sunumdan önce, bir kez)

Depo klasöründe, Python 3.11 veya üstüyle:

```bash
python3 -m venv .venv
```

```bash
source .venv/bin/activate
```

```bash
python3 -m pip install ".[test,a2a,mcp,curation]"
```

Sunumda başlatmak için:

```bash
python3 apps/local/workbench.py --state-dir /tmp/aegis-demo --open
```

- **Adres:** Sayfa `http://127.0.0.1:8765/analyze` adresinde açılır.
- **Durum klasörü:** Boş bir `--state-dir` kullan. Böylece geçmiş, kayıtlı referanslar ve sensör adları boş başlar.
- **Yerel model:** "Yapay zekâ yorumu" için Ollama'da `qwen3:4b` modeli gerekir. Sunumdan önce `ollama list` ile
  kontrol et. Model kapalıyken de demo çalışır; ekranda neyin değiştiği aşağıda,
  [Model kapalıyken](#model-kapalıyken) bölümündedir.

## Adımlar

| Süre | Ne yapılır | Ne söylenir |
| --- | --- | --- |
| 0:00–0:30 | Analiz sayfası açık. | Sağlam bir dönemin dosyası referanstır; yeni dosya onunla karşılaştırılır. |
| 0:30–1:00 | `reference.csv` dosyasını **Referans dosyalar (sağlam)** alanına bırak. `sentetik_yeni_dosya.csv` dosyasını **Kontrol edilecek yeni dosya** alanına bırak. Hassasiyet **Normal (önerilen)** kalsın. **Analiz et**'e tıkla. | Dosyanın tamamı incelenir, örnekleme yapılmaz. |
| 1:00–2:30 | Sonucu ve iki bulguyu göster. | Araç bir neden kanıtlamaz; ölçümle desteklenen açıklamayı gösterir. |
| 2:30–3:15 | **Yapay zekâ yorumu** ve **Ajan iş akışı** kutularını göster. İstersen **Ajan ofisinde izle →** bağlantısına tıkla. | Çekirdek kurallara dayalı kontrollerdir. Model yalnızca öneri verir; Hakem denetler. Model kapalı olsa da bulgular aynıdır. |
| 3:15–4:00 | **Senin kararın** altında **Gerçek sorun**'u seç, ardından **Kararı kaydet**'e tıkla. | Son karar kişinindir. |
| 4:00–4:30 | **PDF olarak kaydet**'e tıkla. | Tarayıcının yazdırma penceresi açılır; hedef olarak PDF seçilir. PDF'te kaydedilen karar yazar, karar düğmeleri yoktur. |
| 4:30–5:00 | Üst menüden **Geçmiş**'e geç. | Her analiz bu bilgisayarda saklanır. |

## Ekranda beklenen sonuç

Bu bölüm, 2026-12-05'te boş bir durum klasörüyle yukarıdaki adımlar uygulanarak ekranda görüldüğü gibi yazıldı. Kapanış
turundaki değişikliklerden sonra aynı gün, yine boş bir durum klasörüyle yeniden denendi ve ekrana göre güncellendi. Sayfa
dili Türkçeydi. Sonuç, **Analiz et**'e tıkladıktan sonra 1 saniyeden kısa sürede geldi (ölçülen 0,2 s; yeniden denemede
0,1 s). Ajan iş akışı ve model yorumu 6,3 saniyede tamamlandı (yeniden denemede 9,1 s; Ollama bu denemeden hemen önce
başlatılmıştı).

- **Yükleme alanının altı:** "Sınırlar: her dosya en fazla 100.000 veri satırı ve 40 sütun; CSV'ye çevrildiğinde en
  fazla 5 MB, yüklenen dosya en fazla 5 MB." (Sınırlar aynı gün yükseltildi; bu satır yükseltmeden sonra ekranda yeniden
  okundu.)
- **Başlık:** "2 sorun bulundu". Altında "Referanstan 1 fark · dosya içinde 1 bulgu" yazar.
- **Öneri:** "Ne yapmalısın: Sensörün birimini ve kalibrasyonunu referans dönemle karşılaştır."
- **Kutucuklar:**
  - SORUN 2 ("referans farkı ve dosya içi sorun");
  - REFERANSLA UYAN KONTROL 12 / 13 ("tüm kontroller çalıştı");
  - KAYIT 400 → 400;
  - SÜTUN 4 → 4.
- **Kontroller:** "Dosyanın tamamı incelendi: 400 kayıt (örnekleme yok)." ve "13 kontrolün hepsi çalıştı." Kontrol
  zamanı alanı 2026-12-20'de formdan kaldırıldı; geç gelen veri (güncellik) kontrolü bu sayfada yapılmaz ve sonuçta
  "yapılmadı" diye de listelenmez. Yerleşik örnekler kendi dışa aktarma zamanlarıyla gelir; onlarda bu kontrol çalışır.
- **Bulgu 1 — Dağılım kayması, `pressure_kpa`:**
  - Ekranda "referansın yaklaşık 10 katı değer gösteriyor" yazar.
  - Ortalama 100,104'ten 999,457'ye çıkar. Dağılım değişimi (PSI) 5,943'tür; sınır 0,25'tir.
  - Grafik ve olası açıklama kapalı gelir; **Grafik ve olası açıklama** satırına tıklayınca açılır.
  - **Olası açıklama** (kanıtlanmış neden değil): Birim değişikliği. Ölçülen ortanca oranı 9,988'dir.
- **Bulgu 2 — Yalıtılmış sıçrama, `flow_lpm`, dosya içinde:**
  - Ekranda "3 yalıtılmış sıçrama" yazar; ilk kayıtlar 81, 171 ve 311'dir.
  - "Ne yapmalısın: Bu sıçramaları cihaz günlüğüyle karşılaştır; ölçüm hatasıysa çıkar."
  - Grafik bunun altında, kapalı **Grafik** satırındadır.
- **Kartlar kısa gelir** (2026-12-06'da eklendi): her kartta ne değiştiği, sayıları ve ne yapılacağı açıktır; grafik ve
  olası açıklama birer tıklama uzaktadır. Bu akış 2026-12-06'da aynı dosyayla ekranda yeniden denendi (aynı SHA-256);
  model yorumu ve ajan iş akışı bu denemede kontrol edilmedi. Yazdırma görünümünde bu bölümler açık gelir (yazdırma
  penceresi açılmadan denetlendi).
- **İncelenecek değişimler:** Bu bölüm çıkmaz. İki hatanın ikisi de "Sorunlar" altındadır.
- **Yapay zekâ yorumu (öneri):** "Birim değişikliği — sınamalarca da destekleniyor". Hakem kararı "Tavsiye".
- **Ajan iş akışı:**
  - "Tamamlandı. Görevi Planlayıcı aldı; Yönlendirici işi 19 uzmana yönlendirdi."
  - "36 ajanın 36 tanesi bu dosyada görev aldı."
  - Ajan ofisinde 36 ajan tamamlandı, 0 girdi yok, 0 ajan başarısız görünür.
- **Karar:** **Kararı kaydet**'ten sonra "Karar kaydedildi" yazar; düğme "Kararı güncelle" olur ve yanında "Kararı
  kaldır" çıkar.
- **PDF:** Yazdırma görünümünde karar düğmeleri, not kutusu ve ajan listesi yoktur. Kaydedilen karar "Kişinin kararı:
  Gerçek sorun (tarih)." olarak yazar; ajan iş akışından yalnızca iki satırlık özet kalır. Kutularda koyu zemin yoktur.
  Bu görünüm tarayıcıda yazdırma kurallarıyla denetlendi: arka plan grafikleri açıkken okunmayan yazı 0. Yazdırma
  penceresinin kendisi bu denetimde açılmadı.
- **Geçmiş:**
  - Özet: "1 analiz · 1 sorunlu · 0 sorunsuz · kararların: 1 gerçek, 0 yanlış alarm, 0 inceleniyor, 0 bekliyor".
  - Son satırda: "Son: sentetik_yeni_dosya.csv, (tarih) — 2 sorun".
  - Liste satırında "2 sorun bulundu", "Referans: reference.csv · Yeni dosya: sentetik_yeni_dosya.csv" ve
    "Kararın: Gerçek sorun" görünür.
  - Değişen sensör olarak `pressure_kpa` gösterilir.

## Model kapalıyken

Aynı adımlar 2026-12-05'te, modele ulaşamayan ikinci bir çalışma alanıyla ve boş bir durum klasörüyle denendi. Ollama
durdurulmadı; bu çalışma alanı modeli boş bir bağlantı noktasında aradı. Sonuç 0,3 saniyede, ajan iş akışı 1,3 saniyede
tamamlandı. Kapanış turundan sonra, aynı gün Ollama çalışmıyorken yeniden denendi: başlık, kutucuklar, iki bulgu, yapay
zekâ yorumu ve "36 ajanın 34 tanesi" satırı aşağıdakiyle aynı göründü.

- **Aynı kalanlar:** başlık, kutucuklar, iki bulgu, olası açıklama (Birim değişikliği, ortanca oranı 9,988), karar ve
  geçmiş. Kurallara dayalı sonuç modele bağlı değildir.
- **Yapay zekâ yorumu:** "Model geçerli bir cevap vermedi (model kullanılamıyor). Yukarıdaki bulgular bundan bağımsız geçerli."
  Altında **Yeniden sor** düğmesi çıkar.
- **Ajan iş akışı:** "Tamamlandı. Görevi Planlayıcı aldı; Yönlendirici işi 19 uzmana yönlendirdi." ve "36 ajanın 34
  tanesi bu dosyada görev aldı."
- **Ajan ofisi:** 34 tamamlandı, 2 girdi yok, 0 başarısız. Girdi alamayan iki ajan **YZ önerici** ve **Düzeltme
  planlayıcı**dır (A23 ve A29). İkisi de yerel modeli kullanan rollerdendir; model cevap vermeyince girdileri olmaz.

Sunumda söylenecek: "Model kapalı olsa da kontroller ve sonuç aynıdır; yalnızca öneri kutusu boş kalır."

## İsteğe bağlı: sensör kartı

Sensör kartı her sütun için anlaşılır ad, birim, fiziksel alt ve üst sınır tutar; zaman sütunu için de beklenen
örnekleme aralığını. Bu değerler kontrol ekler: sınır dışındaki okuma ya da karttakinden farklı aralıkla örneklenmiş
dosya sorun sayılır.

2026-12-13'te şöyle denendi:

1. **Sağlam dosya** örneği çalıştırıldı. Sonuç "Tutarsızlık bulunmadı" oldu.
2. Sayfanın altındaki **Sensör kartları: ad, birim, sınırlar ve örnekleme aralığı** bölümü açıldı. `ts` satırındaki
   **Beklenen aralık (sn)** alanına 30 yazılıp **Kaydet**'e tıklandı. Örnek dosyalar dakikada bir kayıt içerir.
3. Aynı örnek yeniden çalıştırıldı. "Sorunlar" altında tek kart çıktı: "ts: okumalar 30 sn yerine 60 sn arayla geliyor
   (399 adım farklı)". Referans da 60 saniyelik olduğu için karşılaştırma bu farkı görmez; farkı kart yakalar.

Denemeden sonra alan boşaltılıp kaydedildi. Sunumda söylenecek: "Kural, sensörü bilen kişinin bilgisinden gelir.
Referansla karşılaştırma yalnızca değişimi görür; kart ise beklenen değeri bilir."

## İsteğe bağlı: kaynak izi (W3C PROV-JSON)

**Geçmiş** sayfasında her analizin satırında **Kaynak izi (PROV-JSON)** düğmesi vardır. Bu düğme analizi W3C PROV
standardının JSON biçiminde bir dosya olarak indirir. Dosyada şunlar bulunur: kullanılan yeni dosya ve referans dosyaları
(SHA-256 özetleriyle), analizi yapan yazılım ve motor sürümleri, sonuç, varsa model yorumu ve kişinin kararı.

2026-12-13'te **Birim hatası** örneği çalıştırıldıktan sonra belge alındı. Belgedeki `unit_error.csv` ve `reference.csv`
özetleri, diskteki dosyaların `shasum -a 256` çıktısıyla aynıydı (8256505236f6… ve c5b603de4f51…).

Sunumda söylenecek: "Kayıtlar uluslararası bir kaynak izi standardında dışa verilebiliyor; bir denetçi dosyaların
değişmediğini araç olmadan da kontrol edebilir."

## Sınırlar

Bu maddeler yalnızca [`docs/evaluation`](evaluation/) altındaki ölçümlere dayanır.

1. **Çekirdek kurallara dayalıdır; yapay zekâ yalnızca öneri verir.**
   - Bulguları ve "olası açıklama"ları sabit kontroller ve sabit sınamalar üretir.
   - Yerel model yalnızca bir öneri ekler; Hakem bu öneriyi denetler. Model kapalıyken bulgular aynıdır
     ([Model kapalıyken](#model-kapalıyken)).
   - Ölçüm (2026-12-13, yeniden 2026-12-23, 560 kayıtlı simüle vaka): model kapalıyken kurallara dayalı iddialar 560 vakanın 560'ında aynı
     kaldı. Hakem modelin 1.040 mekanizma iddiasının 960'ını öneri olarak tuttu, 80'ini reddetti, hiçbirini bulgu olarak kabul
     etmedi. Kalibrasyon düzeltmesinden sonra (2026-12-23 kaydı) döngü 440 katalog vakasının hepsini tek başına
     çözüyor. Modelin ölçülen katkısı yalnızca öneri olarak tutulan çözüm taslağı ve planlayıcı notu. Kullanıcı kararlarıyla uyuşma ölçülmedi. Kaynak:
     [model-contribution.md](evaluation/model-contribution.md).
2. **Küçük ve yavaş kaymalar yalnızca "değişim" olarak çıkabilir.**
   - Gerçek veriye 20 kalibrasyon kayması (+2 standart sapma) yerleştirildi; normal ayarda bunların 13'ü bulundu.
   - Bulunan 13 kaymanın yalnızca 4'ü "Sorunlar" altındaydı; 9'u katlanmış "İncelenecek değişimler" altında kaldı.
   - 1.000 kayıtta yavaşça 3 °C yükselen sentetik bir sıcaklık yalnızca bir incelenecek değişim verdi, sorun vermedi.
   - Hata büyüklüğü eğrisi (2026-12-13): dosyanın yarısına eklenen kayma büyüdükçe bulunma oranı artıyor (0,5 standart
     sapmada 20'de 5, 3 standart sapmada 20'de 15), ama "Sorunlar" altına düşme oranı artmıyor (2 standart sapmada 5,
     3 standart sapmada 0). Yayılım sondası dosyanın tamamının yayılımına bakıyor; dosyanın yarısındaki büyük bir kayma
     yayılımı şişirdiği için kayma değil gürültü artışı gibi okunuyor. Kaynak:
     [fault-size-curve.md](evaluation/fault-size-curve.md).
   - Basit yöntemlerle karşılaştırma (2026-12-13): referansın en küçük ve en büyük değeri dışına çıkan değere bakan
     yöntem 120 hatanın 10'unu, "ortalama ± 3 standart sapma" yöntemi 29'unu, AegisFlow'un "Sorunlar" grubu 90'ını
     buldu. Basit yöntemler hata eklenmemiş çiftlerde 13 sütunun ortanca 10 ve 7'sini işaretliyor, AegisFlow'un
     "Sorunlar" grubu 3'ünü. Kalibrasyon kaymasında ise üç sigma yöntemi daha iyi (20'de 9'a karşı 3). Kaynak:
     [baseline-methods.md](evaluation/baseline-methods.md).
   - Kaynaklar: [thesis-summary.md](evaluation/thesis-summary.md) ve
     [real-data-uci-air-quality.md](evaluation/real-data-uci-air-quality.md).
3. **Değiştirilmemiş gerçek veride de uyarı çıkıyor.**
   - Hata eklenmemiş 26 iki haftalık dosya çiftinin hiçbiri temiz çıkmadı.
   - Çift başına medyan 3 sorun (en fazla 15) ve 10 incelenecek değişim (en fazla 23) çıktı.
4. **Uzun sağlam dosyalarda eşik dosya uzunluğuyla büyür.**
   - Her değer ayrı bir testtir; eşik sabit kalırsa dosya uzadıkça eşiği şans eseri aşan değer bulunma olasılığı
     artar. Sabit eşikle saf gürültüden üretilen 40 dosyanın 22'sinde (100.000 satır) şans eseri sıçrama çıkıyordu.
   - Eşik artık, test edilen değer sayısına göre Bonferroni sınırının altına inmiyor (sütun ve kontrol başına %5).
     Aynı dosyalarda sıçrama çıkan dosya sayısı: 1.000 satırda 0, 20.000 satırda 2, 90.000 ve 100.000 satırda 3.
   - Yaklaşık 7.400 değerden kısa dosyalar eskisi gibi değerlendirilir. Daha uzun dosyalarda bir sıçramanın sayılması
     için daha büyük olması gerekir (100.000 değerde 4,5 yerine 5,03 robust standart sapma).
   - Kaynak: [thesis-summary.md](evaluation/thesis-summary.md), bölüm 4.
5. **Kesinlik (precision) bilinmiyor.**
   - Gerçek veride doğal hata etiketi yok. Bu yüzden uyarıların ne kadarının gerçek hata olduğu hesaplanamıyor.
   - Bulma oranı yalnızca yerleştirilen hatalarla ölçüldü: normal ayarda 120 hatanın 103'ü bulundu.
6. **Referans sonucu belirler.**
   - Referans benzer koşullardan (mevsim, çalışma düzeni) seçilmeli. Mart referansına göre Kasım'daki NOx atlamaları
     sorun sayılıyor.
   - Aynı hatayı taşıyan bir referans o hatayı gizler.
7. **Bu demo ve gerçek veri denemesi dar kapsamlıdır.**
   - Demo sentetik veriyle yapılır. Sentetik sağlam çiftlerde normal ayar 30 çiftin hiçbirinde bulgu vermedi.
   - Ancak sentetik seriler, kontrolleri yazan ekip tarafından üretildi.
   - Gerçek veri tek bir cihazdan, tek bir şehirden ve bir yıldan geliyor.
