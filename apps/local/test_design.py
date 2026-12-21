"""The page's design system: the palette tokens, no decorative effects, the sidebar menu and the simpler analysis form."""
import pathlib
import re
import unittest
from html.parser import HTMLParser

HERE = pathlib.Path(__file__).parent
CSS = (HERE / 'style.css').read_text(encoding='utf-8')
INDEX = (HERE / 'index.html').read_text(encoding='utf-8')
SENSOR = (HERE / 'sensor.js').read_text(encoding='utf-8')


def root_tokens():
    root = re.match(r':root\{([^}]*)\}', CSS)
    return dict(part.split(':', 1) for part in root.group(1).split(';') if part.startswith('--'))


class Palette(unittest.TestCase):
    def test_tokens_follow_the_enterprise_palette(self):
        tokens = root_tokens()
        expected = {'--bg': '#F5F6F4', '--panel': '#FFFFFF', '--text': '#202927', '--line': '#E5E8E5',
                    '--teal': '#426B5A', '--purple': '#B89B68', '--ok': '#398568', '--bad': '#C45D5D',
                    '--side-bg': '#171B1B'}
        for name, value in expected.items():
            self.assertEqual(tokens.get(name), value, name)
        self.assertIn('color-scheme:light', CSS.split('\n', 1)[0])
        self.assertIn('content="light"', INDEX)

    def test_no_neon_colours_glows_or_decorative_gradients(self):
        for old in ('#35f0d8', '#8b5cf6', '#3ee6a0', '#ff6f7f', '#060b14', '#0a1220', 'rgba(53,240,216', 'rgba(139,92,246'):
            self.assertNotIn(old, CSS.lower(), old)
        for name in ('charts.js', 'office.js'):
            script = (HERE / name).read_text(encoding='utf-8').lower()
            for old in ('#35f0d8', '#8b5cf6', '#3ee6a0', '#ff6f7f'):
                self.assertNotIn(old, script, (name, old))
        self.assertNotIn('radial-gradient', CSS)
        self.assertNotIn('backdrop-filter', CSS)
        self.assertIsNone(re.search(r'drop-shadow\(0 0 ', CSS))
        # only the striped legend key of the plant chart keeps a gradient: it is a pattern, not a decoration
        self.assertEqual(re.findall(r'[a-z-]*gradient\(', CSS), ['repeating-linear-gradient('])

    def test_no_data_uri_that_the_content_policy_would_block(self):
        self.assertNotIn('data:', CSS)


class MenuParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links, self.current, self.depth = [], None, 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'nav' and attrs.get('id') == 'main-nav':
            self.depth = 1
        elif self.depth and tag == 'a':
            self.current = {'href': attrs.get('href'), 'svg': False, 'label': None, 'own_i18n': 'data-i18n' in attrs}
            self.links.append(self.current)
        elif self.current is not None and tag == 'svg':
            self.current['svg'] = attrs.get('aria-hidden') == 'true'
        elif self.current is not None and tag == 'span':
            self.current['label'] = attrs.get('data-i18n')

    def handle_endtag(self, tag):
        if tag == 'a':
            self.current = None
        elif tag == 'nav':
            self.depth = 0


class Menu(unittest.TestCase):
    def test_every_menu_entry_has_an_inline_icon_and_a_translated_label(self):
        parser = MenuParser()
        parser.feed(INDEX)
        self.assertEqual([link['href'] for link in parser.links], ['/analyze', '/saved', '/office', '/quality'])
        for link in parser.links:
            self.assertTrue(link['svg'], link)
            self.assertTrue(link['label'], link)
            # a data-i18n on the link itself would replace the icon with the text
            self.assertFalse(link['own_i18n'], link)

    def test_the_menu_is_a_fixed_sidebar_on_wide_screens(self):
        layer = CSS[CSS.index('Enterprise design layer'):]
        self.assertRegex(layer, r'\.app-header\{position:fixed;inset:0 auto 0 0;width:var\(--side\)')
        self.assertRegex(layer, r'@media \(max-width:900px\)\{\s*\.app-header\{position:sticky')


class AnalysisForm(unittest.TestCase):
    def files_panel(self):
        start = SENSOR.index('function saFilesPanel(){')
        return SENSOR[start:SENSOR.index('\n}\n', start)]

    def test_the_form_has_no_check_time_field(self):
        panel = self.files_panel()
        self.assertNotIn('asOf', panel)
        self.assertNotIn('sa.asof', panel)
        self.assertIn('f.sens', panel)

    def test_saved_references_and_folder_watch_are_folded_away(self):
        self.assertNotIn('saLibraryRow()', self.files_panel())
        render = SENSOR[SENSOR.index('function renderSensor(){'):]
        self.assertIn('saAdvanced(),', render)
        self.assertNotIn('  saWatchPanel(),', render)
        advanced = SENSOR[SENSOR.index('function saAdvanced(){'):]
        self.assertIn("h('details',{class:'sa-fold-panel sa-advanced sa-noprint'", advanced[:600])

    def test_the_optional_freshness_check_is_not_reported_as_skipped(self):
        coverage = SENSOR[SENSOR.index('function saCoverageBox(r){'):SENSOR.index('function saNoteText(n){')]
        self.assertNotIn('sa.cov.optional', coverage)
        self.assertNotIn('sa.tile.checks.optional', SENSOR)
        self.assertIn("file.filter(([k])=>hm.file[k].state!=='optional')", SENSOR)

    def test_model_advice_and_decision_sit_side_by_side_without_a_sparkle(self):
        self.assertIn("h('div',{class:'sa-pair'},saComments(),saReviewPanel(r))", SENSOR)
        self.assertNotIn("saIcon('spark')", SENSOR)
        self.assertNotIn("saIcon('spark')", (HERE / 'agentflow.js').read_text(encoding='utf-8'))


class Wording(unittest.TestCase):
    def test_the_count_line_reads_right_for_one_difference(self):
        strings = (HERE / 'strings.js').read_text(encoding='utf-8')
        english, turkish = re.search(r"'sa\.split':\['([^']*)','([^']*)'\]", strings).groups()
        for text in (english, turkish):
            line = text.replace('{diff}', '1').replace('{file}', '1')
            self.assertNotIn('1 differences', line)
            self.assertNotIn('1 findings', line)
            self.assertIn('{diff}', text)
            self.assertIn('{file}', text)

if __name__ == '__main__':
    unittest.main()
