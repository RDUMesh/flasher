"""Generate crawler files from the assembled static flasher site."""
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = 'https://flasher.rdumesh.org/'
NS = 'http://www.sitemaps.org/schemas/sitemap/0.9'


class Canonical(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = []

    def handle_starttag(self, tag, attrs):
        link = dict(attrs)
        if tag == 'link' and link.get('rel') == 'canonical':
            self.urls.append(link.get('href'))


def generate(site):
    sitemap = ET.Element('urlset', xmlns=NS)
    for page in sorted(site.rglob('index.html')):
        parser = Canonical()
        parser.feed(page.read_text(encoding='utf-8'))
        expected = ROOT + page.relative_to(site).as_posix().removesuffix('index.html')
        if parser.urls != [expected]:
            raise ValueError(f'Expected one canonical for {expected}, got {parser.urls}')
        ET.SubElement(ET.SubElement(sitemap, 'url'), 'loc').text = expected
    if not (site / 'index.html').is_file():
        raise ValueError('Missing flasher homepage')
    ET.ElementTree(sitemap).write(site / 'sitemap.xml', encoding='utf-8', xml_declaration=True)
    (site / 'robots.txt').write_text(f'User-agent: *\nAllow: /\nSitemap: {ROOT}sitemap.xml\n')


if __name__ == '__main__':
    generate(Path('site'))
