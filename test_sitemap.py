from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from sitemap import generate, ROOT, ET


class SitemapTest(unittest.TestCase):
    def test_required_paths(self):
        with TemporaryDirectory(dir='.') as d:
            site = Path(d)
            for entry in ['', 'abc/', 'agents/']:
                folder = site / entry
                folder.mkdir(exist_ok=True)
                (folder/'index.html').write_text(f'<link rel="canonical" href="{ROOT}{entry}">')
                if entry != 'agents/':
                    with self.assertRaises(ValueError):
                        generate(site)
            generate(site)
            urls = [node.text for node in ET.parse(site/'sitemap.xml').iterfind('.//{*}loc')]
            self.assertEqual(urls, [ROOT, ROOT+'abc/', ROOT+'agents/'])
