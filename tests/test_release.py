# SPDX-License-Identifier: Apache-2.0
"""The release version in pyproject.toml has a matching entry at the top of CHANGELOG.md."""
from pathlib import Path
import re
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ReleaseTests(unittest.TestCase):
    def test_changelog_starts_with_the_package_version(self):
        version = tomllib.loads((ROOT / 'pyproject.toml').read_text(encoding='utf-8'))['project']['version']
        headings = re.findall(r'^## (\S+)', (ROOT / 'CHANGELOG.md').read_text(encoding='utf-8'), re.M)
        self.assertTrue(headings, 'CHANGELOG.md has no version heading')
        self.assertEqual(headings[0], version)


if __name__ == '__main__':
    unittest.main()
