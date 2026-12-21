# SPDX-License-Identifier: Apache-2.0
"""Every number in the README's Results table is written in a measured evaluation report."""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]


def results_rows(readme: str) -> list[tuple[str, str]]:
    section = readme.split('## Results', 1)[1].split('\n## ', 1)[0]
    rows = []
    for line in section.splitlines():
        cells = [cell.strip() for cell in line.strip().strip('|').split('|')]
        if len(cells) == 2 and cells[0] not in ('Measurement', '---'):
            rows.append((cells[0], cells[1]))
    return rows


def in_order(text: str, numbers: list[str], window: int = 400) -> bool:
    pattern = r'.{0,%d}?' % window
    regex = pattern.join(r'(?<![\d.,])' + number + r'(?![\d,]|\.\d)' for number in numbers)
    return re.search(regex, text, flags=re.S) is not None


class ReadmeResultsTests(unittest.TestCase):
    def test_every_result_row_is_written_in_one_evaluation_report(self):
        # The numbers of a row must appear in one report, in the same order and close together.
        reports = [path.read_text(encoding='utf-8') for path in (ROOT / 'docs' / 'evaluation').glob('*.md')]
        rows = results_rows((ROOT / 'README.md').read_text(encoding='utf-8'))
        self.assertGreaterEqual(len(rows), 5)
        for measurement, result in rows:
            with self.subTest(measurement=measurement):
                self.assertTrue(any(in_order(report, re.findall(r'\d+', result)) for report in reports), result)

    def test_limits_state_what_the_code_does_not_do(self):
        # Each stated limit is checked against the code that causes it.
        readme = (ROOT / 'README.md').read_text(encoding='utf-8')
        limits = ' '.join(readme.split('## Limits', 1)[1].split('\n## ', 1)[0].split())
        local = ROOT / 'apps' / 'local'
        self.assertIn('the freshness check does not run and is not counted', limits)
        self.assertNotIn('sa-asof', (local / 'index.html').read_text(encoding='utf-8'))
        self.assertIn("reason==='no_as_of'", (local / 'sensor.js').read_text(encoding='utf-8'))
        self.assertIn('with the app or the tab closed nothing is watched', limits)
        self.assertIn('nothing works in the background while no page is open',
                      ' '.join((local / 'watch_store.py').read_text(encoding='utf-8').split()))
        self.assertIn('as Base64 text (an encoding, not encryption)', limits)
        store = (local / 'reference_store.py').read_text(encoding='utf-8')
        self.assertIn('references.json', store)
        self.assertIn('0o600', store)
        self.assertNotIn('encrypt', store.lower())

    def test_an_unmeasured_number_is_caught(self):
        readme = '## Results\n\n| Measurement | Result |\n| --- | --- |\n| A | 987654 found |\n\n## Limits\n'
        self.assertEqual(results_rows(readme), [('A', '987654 found')])
        self.assertTrue(in_order('found 10 of them, then 29 and 90', ['10', '29', '90']))
        self.assertFalse(in_order('found 10 of them, then 29 and 90', ['10', '31', '90']))


if __name__ == '__main__':
    unittest.main()
