# SPDX-License-Identifier: Apache-2.0
"""The research document quotes numbers from the measurement reports. Each quoted number must still be in its report."""
from pathlib import Path
import re
import unittest

DOCS = Path(__file__).resolve().parents[1] / "docs"
DOCUMENT = DOCS / "research" / "ARASTIRMA_BELGESI.md"
# (report, what the report says, what the document says)
QUOTED = (
    ("methods.md", "| range | 363/750 (45–52%) | 7/60 (6–22%) | 17/30 (39–73%) |", "| Aralık | 363/750 | 7/60 | 17/30 | 0,64 |"),
    ("methods.md", "| three_sigma | 403/750 (50–57%) | 6/60 (5–20%) | 14/30 (30–64%) |", "| Üç sigma | 403/750 | 6/60 | 14/30 | 0,69 |"),
    ("methods.md", "| isolation_forest | 129/750 (15–20%) | 3/60 (2–14%) | 14/30 (30–64%) |", "| Isolation Forest | 129/750 | 3/60 | 14/30 | 0,29 |"),
    ("methods.md", "| lof | 369/750 (46–53%) | 4/60 (3–16%) | 10/30 (19–51%) |", "| LOF | 369/750 | 4/60 | 10/30 | 0,65 |"),
    ("methods.md", "| fixed | 562/750 (72–78%) | 14/60 (14–35%) | 24/30 (63–90%) |", "yalnız sabit katman | 562/750 | 14/60 | 24/30 | 0,83 |"),
    ("methods.md", "| segments | 617/750 (79–85%) | 17/60 (19–41%) | 24/30 (63–90%) |", "değişim noktasıyla | 617/750 | 17/60 | 24/30 | 0,88 |"),
    ("methods.md", "| relations | 617/750 (79–85%) | 17/60 (19–41%) | 24/30 (63–90%) |", "ilişkilerle | 617/750 | 17/60 | 24/30 | 0,88 |"),
    ("methods.md", "| twin | 653/750 (84–89%) | 17/60 (19–41%) | 24/30 (63–90%) |", "sensör ikiziyle | 653/750 | 17/60 | 24/30 | 0,90 |"),
    ("methods.md", "| full | 740/750 (98–99%) | 11/60 (11–30%) | 6/30 (10–37%) |", "| **740/750** | **11/60** | **6/30** | **0,98** |"),
    ("methods.md", "| full | 360/360 (99–100%) | 0/30 (0–11%) | 380/390 (95–99%) |", "tam sistem 380'ini"),
    ("methods.md", "| segments | 360/360 (99–100%) | 0/30 (0–11%) | 257/390 (61–70%) |", "390 hatanın 257'sini"),
    ("methods.md", "| three_sigma | 0.25 | 431/750", "En iyisi 431 hata buldu"),
    ("methods.md", "564/750 (72–78%) | 2 (n=598) |", "750 dosyanın 564'ünde"),
    ("methods.md", "first 272/360 (71–80%), among the first three 296/360 (78–86%), abstained 43/360", "272'sinde ilk sırada, 296'sında ilk üçteydi. 43 dosyada"),
    ("methods.md", "right 58/120 (40–57%), off 1/120 (0–5%), none proposed 61/120", "58'inde doğru, 1'inde yanlış büyüklükte öneri yapıldı. 61'inde"),
    ("methods.md", "| clock | 0/30 | 0/30 | 0/30 | 2/30 | 0/30 | 3/30 | 3/30 | 19/30 | 25/30 |", "30 dosyanın 25'i"),
    ("methods.md", "| full | 631.9 | 1.7 |", "ortalama 0,63 saniye"),
    ("relation-attribution.md", "**220/231 = 95% [92–97] (229/240 = 95% [92–97])**", "231 dosyanın 220'sinde, ikincide 240 dosyanın 229'unda"),
    ("process-rules.md", "| leak | 37/40 [80–97%] | 14/40 [22–50%] | 0/40 [0–9%] | 40/40", "sızıntıyı 40 dosyanın hiçbirinde görmedi"),
    ("context-profiles.md", "| daily | offset_1 | temp_c | 8/40 (10–35%) | 36/40 (77–96%)", "40 dosyanın 36'sında buldu; sabit katmanlar 8'inde"),
    ("challenge.md", "| **all** | 240 | 231/240 (96%) | 231/240 (96%) | 201/240 (84%)", "240 turun 231'inde hata bulundu, 201'inde"),
    ("model-contribution.md", "**560 of 560 cases**", "560 vakanın 560'ında"),
    ("model-contribution.md", "rejected 80 of its 1,040 mechanism claims", "1.040 mekanizma iddiasından 80'ini"),
    ("baseline-methods.md", "| **10 (8 %) [5–15]** | **29 (24 %) [17–33]** | **58 (48 %) [40–57]** | **90 (75 %) [67–82]** |", "| AegisFlow, sorunlar | 90/120 | 5 |"),
    ("real-data-second-looks.md", "| AegisFlow, with the second looks | 17 | 13 | 10 | 16 | 18 | 20 | 94/120 (70–85%) |", "| AegisFlow, ek sorularla | 94/120 | 4 |"),
    ("real-data-second-looks.md", "the flags fall from 121 to 118, with three from 90 to 79", "tek referansla 121'den 118'e, üç referansla 90'dan 79'a"),
    ("real-data-second-looks.md", "in 10 of 100 faults on one sensor", "100 hatanın yalnız 10'unda bozuk sensörün adını"),
    ("real-data-second-looks.md", "that was the faulty one in 10 of 11", "11 durumun 10'unda ad doğruydu"),
    ("correction-size.md", "| offset | 1/100 (0–5%) | 52/100 (42–62%) |", "doğru düzeltme 1'den 52'ye çıktı"),
    ("correction-size.md", "| Median size error (largest) | 17.9% (91%) | 6.4% (91%) |", "%17,9'dan %6,4'e indi"),
    ("reference-count.md", "| 1 | full | 64/100", "100 dosyanın 64'ü işaretlendi"),
    ("reference-count.md", "| 5 | full | 22/100", "beş referansla 22'si"),
    ("shared-outages.md", "| Problems to read, all windows | 162 | 95 |", "Okunacak sorun sayısı küçük boşluk kuralıyla birlikte 162'den 95'e indi"),
    ("shared-outages.md", "never put into a shared outage (0 of 165, 0–2%)", "165 tek sensör kesintisinin hiçbiri"),
    ("reference-variation.md", "| Full system | 744/750 (98–100%) | 584/750 (75–81%) | 10/60 (9–28%) |", "60 sağlam dosyanın 10'undan 5'ine"),
    ("reference-variation.md", "| With the references' own variation | 739/750 (97–99%) | 647/750 (84–89%) | 5/60 (4–18%) |", "744'ten 739'a"),
    ("reference-variation.md", "| process change | no | – | 12/100 (7–20%) |", "100 dosyanın 12'sinde yanlış öneri"),
    ("small-gaps.md", "| Challenge, seed 53000000: found, rightly explained | 231/240, 201/240 | 240/240, 211/240 |", "aynı turlarda 240 hata bulundu, 211'i"),
    ("small-gaps.md", "| UCI, planted faults found, problems (one reference) | 90/120 | 80/120 |", "küçük boşluk kuralından sonra | 80/120 |"),
    ("real-data-skab.md", "| range | 30/33 (76–97%) | 9/32 (16–45%) |", "| Aralık | 30/33 | 9/32 |"),
    ("real-data-skab.md", "| three_sigma | 31/33 (80–98%) | 14/32 (28–61%) |", "| Üç sigma | 31/33 | 14/32 |"),
    ("real-data-skab.md", "| isolation_forest | 19/33 (41–73%) | 2/32 (2–20%) |", "| Isolation Forest | 19/33 | 2/32 |"),
    ("real-data-skab.md", "| lof | 29/33 (73–95%) | 10/32 (18–49%) |", "| LOF | 29/33 | 10/32 |"),
    ("real-data-skab.md", "| AegisFlow, full | 33/33 (90–100%) | 32/32 (89–100%) |", "| AegisFlow, bütün kartlar | 33/33 | 32/32 |"),
    ("moving-process.md", "| SKAB, five other runs as references: healthy windows | 18/33 (38–70%) | 8/33 (13–41%) |", "| AegisFlow, şimdi | 25/33 | 8/33 |"),
    ("moving-process.md", "| SKAB, the same: fault windows | 32/33 (85–99%) | 25/33 (59–87%) |", "| AegisFlow, önce | 32/33 | 18/33 |"),
    ("moving-process.md", "exactly the faulty sensor | 224/390 (52–62%) | 242/390 (57–67%) |", "224'ten 242'ye"),
    ("moving-process.md", "| Coupled machine: only the process moved | 18/30 (42–75%) | 0/30 (0–11%) |", "18/30'dan 0/30'a"),
    ("moving-process.md", "| Coupled machine: healthy files | 6/30 (10–37%) | 1/30 (1–17%) |", "6/30'dan 1/30'a"),
    ("moving-process.md", "| Coupled machine: exactly the faulty sensor | 228/390 (54–63%) | 261/390 (62–71%) |", "228'den 261'e"),
    ("real-data-skab.md", "flagged healthy windows from 32 to 5, and flagged fault windows from 33 to 10", "sağlam pencere 32'den 5'e, arızalı pencere 33'ten 10'a"),
    ("sensor-twin.md", "the answer is wrong** (0 of 80)", "80 dosyanın hiçbirinde doğru değil"),
)


class ResearchDocumentTests(unittest.TestCase):
    def setUp(self):
        self.text = DOCUMENT.read_text(encoding="utf-8")
        self.flat = " ".join(self.text.split())

    def test_every_quoted_number_is_still_in_its_report(self):
        for report, source, quoted in QUOTED:
            with self.subTest(report=report, quoted=quoted):
                self.assertIn(source, " ".join((DOCS / "evaluation" / report).read_text(encoding="utf-8").split()))
                self.assertIn(quoted, self.flat)

    def test_the_document_covers_what_was_asked(self):
        for title in ("Araştırma sorusu", "Mevcut yaklaşımlar", "Önerilen katkı", "Mimari", "Algoritmalar", "Veri",
                      "Deney düzeni ve ölçütler", "Sonuçlar", "Sınırlar", "Kaynaklar"):
            self.assertRegex(self.text, r"(?m)^## (\d+\. )?%s$" % re.escape(title))

    def test_references_are_cited_and_links_exist(self):
        body, references = self.text.split("\n## Kaynaklar\n")
        numbers = {int(n) for n in re.findall(r"\[(\d+)\]", body)}
        listed = [int(n) for n in re.findall(r"(?m)^(\d+)\. ", references)]
        self.assertEqual(listed, list(range(1, len(listed) + 1)))
        self.assertEqual(numbers, set(listed))
        for target in re.findall(r"\]\(([^)#]+\.md)\)", self.text):
            self.assertTrue((DOCUMENT.parent / target).is_file(), target)


if __name__ == "__main__":
    unittest.main()
