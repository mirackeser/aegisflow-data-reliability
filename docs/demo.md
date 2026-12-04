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
  kontrol et. Bu deneme model açıkken yapıldı; model kapalıyken bu senaryo denenmedi.

## Adımlar

| Süre | Ne yapılır | Ne söylenir |
| --- | --- | --- |
| 0:00–0:30 | Analiz sayfası açık. | Sağlam bir dönemin dosyası referanstır; yeni dosya onunla karşılaştırılır. |
| 0:30–1:00 | `reference.csv` dosyasını **Referans dosyalar (sağlam)** alanına bırak. `sentetik_yeni_dosya.csv` dosyasını **Kontrol edilecek yeni dosya** alanına bırak. Hassasiyet **Normal (önerilen)** kalsın, kontrol zamanı boş kalsın. **Analiz et**'e tıkla. | Dosyanın tamamı incelenir, örnekleme yapılmaz. |
| 1:00–2:30 | Sonucu ve iki bulguyu göster. | Araç bir neden kanıtlamaz; ölçümle desteklenen açıklamayı gösterir. Çalışmayan kontrolü de saklamaz. |
| 2:30–3:15 | **Yapay zekâ yorumu** ve **Ajan iş akışı** kutularını göster. İstersen **Ajan ofisinde izle →** bağlantısına tıkla. | Model yalnızca öneri verir; Hakem denetler. |
| 3:15–4:00 | **Senin kararın** altında **Gerçek sorun**'u seç, ardından **Kararı kaydet**'e tıkla. | Son karar kişinindir. |
| 4:00–4:30 | **PDF olarak kaydet**'e tıkla. | Tarayıcının yazdırma penceresi açılır; hedef olarak PDF seçilir. |
| 4:30–5:00 | Üst menüden **Geçmiş**'e geç. | Her analiz bu bilgisayarda saklanır. |

## Ekranda beklenen sonuç

Bu bölüm, 2026-12-04'te boş bir durum klasörüyle yukarıdaki adımlar uygulanarak ekranda görüldüğü gibi yazıldı. Sayfa
dili Türkçeydi. Sonuç yaklaşık 3 saniyede geldi. Ajan iş akışı ve model yorumu yaklaşık 9 saniyede tamamlandı.

- **Başlık:** "2 sorun bulundu". Altında "Referanstan 1 fark · dosya içinde 1 sorun" yazar.
- **Öneri:** "Ne yapmalısın: Sensörün birimini ve kalibrasyonunu referans dönemle karşılaştır."
- **Kutucuklar:**
  - SORUN 2;
  - REFERANSLA UYAN KONTROL 12 / 13;
  - KAYIT 400 → 400;
  - SÜTUN 4 → 4.
- **Çalışmayan kontrol:** "13 kontrol çalıştı; 1 kontrol çalışamadı: Güncellik · ts — “Değerlendirme anı” verilmedi."
  Bunun nedeni kontrol zamanının boş bırakılmasıdır.
- **Bulgu 1 — Dağılım kayması, `pressure_kpa`:**
  - Ekranda "referansın yaklaşık 10 katı değer gösteriyor" yazar.
  - Ortalama 100,104'ten 999,457'ye çıkar. Dağılım değişimi (PSI) 5,943'tür; sınır 0,25'tir.
  - **Olası açıklama** (kanıtlanmış neden değil): Birim değişikliği. Ölçülen ortanca oranı 9,988'dir.
- **Bulgu 2 — Yalıtılmış sıçrama, `flow_lpm`, dosya içinde:**
  - Ekranda "3 yalıtılmış sıçrama" yazar; ilk kayıtlar 81, 171 ve 311'dir.
  - "Ne yapmalısın: Bu sıçramaları cihaz günlüğüyle karşılaştır; ölçüm hatasıysa çıkar."
- **İncelenecek değişimler:** Bu bölüm çıkmaz. İki hatanın ikisi de "Sorunlar" altındadır.
- **Yapay zekâ yorumu (öneri):** "Birim değişikliği — sınamalarca da destekleniyor". Hakem kararı "Tavsiye".
- **Ajan iş akışı:**
  - "Tamamlandı. Görevi Planlayıcı aldı; Yönlendirici işi 19 uzmana yönlendirdi."
  - "36 ajanın 36 tanesi bu dosyada görev aldı."
  - Ajan ofisinde 36 ajan tamamlandı, 0 ajan başarısız görünür.
- **Karar:** **Kararı kaydet**'ten sonra "Karar kaydedildi" yazar ve düğme "Kararı güncelle" olur.
- **Geçmiş:**
  - "1 analiz · 1 sorunlu · 0 sorunsuz".
  - Liste satırında "2 sorun bulundu · Referans: reference.csv · Yeni dosya: sentetik_yeni_dosya.csv" görünür.
  - Değişen sensör olarak `pressure_kpa` gösterilir.

## Sınırlar

Bu maddeler yalnızca [`docs/evaluation`](evaluation/) altındaki ölçümlere dayanır.

1. **Küçük kaymalar yalnızca "değişim" olarak çıkabilir.**
   - Gerçek veriye 20 kalibrasyon kayması (+2 standart sapma) yerleştirildi; normal ayarda bunların 13'ü bulundu.
   - Bulunan 13 kaymanın yalnızca 4'ü "Sorunlar" altındaydı; 9'u katlanmış "İncelenecek değişimler" altında kaldı.
   - Kaynaklar: [thesis-summary.md](evaluation/thesis-summary.md) ve
     [real-data-uci-air-quality.md](evaluation/real-data-uci-air-quality.md).
2. **Değiştirilmemiş gerçek veride de uyarı çıkıyor.**
   - Hata eklenmemiş 26 iki haftalık dosya çiftinin hiçbiri temiz çıkmadı.
   - Çift başına medyan 3 sorun (en fazla 16) ve 10 incelenecek değişim (en fazla 21) çıktı.
3. **Kesinlik (precision) bilinmiyor.**
   - Gerçek veride doğal hata etiketi yok. Bu yüzden uyarıların ne kadarının gerçek hata olduğu hesaplanamıyor.
   - Bulma oranı yalnızca yerleştirilen hatalarla ölçüldü: normal ayarda 120 hatanın 104'ü bulundu.
4. **Referans sonucu belirler.**
   - Referans benzer koşullardan (mevsim, çalışma düzeni) seçilmeli. Mart referansına göre Kasım'daki NOx atlamaları
     sorun sayılıyor.
   - Aynı hatayı taşıyan bir referans o hatayı gizler.
5. **Bu demo ve gerçek veri denemesi dar kapsamlıdır.**
   - Demo sentetik veriyle yapılır. Sentetik sağlam çiftlerde normal ayar 30 çiftin hiçbirinde bulgu vermedi.
   - Ancak sentetik seriler, kontrolleri yazan ekip tarafından üretildi.
   - Gerçek veri tek bir cihazdan, tek bir şehirden ve bir yıldan geliyor.
