import json
from pathlib import Path
import unittest

from site_metadata import devices, render, SEATS


class MetadataTest(unittest.TestCase):
    def test_static_page(self):
        page = Path('site/index.html').read_text()
        models = {'Seeed Studio SenseCAP MeshTracker X1': 'MeshCore companion'}
        html = render(page, models)
        self.assertEqual(render(html, models), html)
        schema = json.loads(html.split('application/ld+json">')[1].split('</script>')[0])
        for name in ['RDUMesh', 'MeshCore', 'KeyMind Cascade', 'Raleigh', 'Durham', 'Chapel Hill']:
            self.assertIn(name, schema['description'])
        self.assertEqual(html.count(schema['description']), 4)
        self.assertEqual(len(SEATS), 16)
        self.assertEqual(SEATS, json.loads(Path("fixtures/geography.json").read_text()))
        for county, seat in SEATS.items():
            self.assertIn(f'{county} County · {seat}', html)
        self.assertEqual(SEATS['Orange'], 'Hillsborough')
        self.assertEqual(schema['mentions'][0]['name'], next(iter(models)))

    def test_roles_require_current_files(self):
        hardware = [dict(id='x',maker='Test',name='A&B',variant='',role=role)
                    for role in ['companion','repeater']]
        releases = [dict(id='x',role=role,files=files,family=family,familyName=name,previous=previous)
                    for role,family,name,files,previous in [
                        ('companion','meshcore','MeshCore',{'x.zip':'a'},False),
                        ('companion','cascade','KeyMind Cascade',{},False),
                        ('companion','cascade','KeyMind Cascade',{'x.zip':'a'},True),
                        ('repeater','cascade','KeyMind Cascade',{'x.zip':'a'},False)]]
        models = devices(hardware, releases)
        self.assertEqual(models, {'Test A&B': 'KeyMind Cascade repeater, MeshCore companion'})
        self.assertIn('Test A&amp;B', render(Path('site/index.html').read_text(), models))

    def test_seat_change(self):
        from unittest.mock import patch
        page = Path('site/index.html').read_text()
        with patch.dict(SEATS, Chatham='FixtureTown'):
            html = render(page, {'Example': 'MeshCore'})
            self.assertIn('Chatham County · FixtureTown', html)
            self.assertIn('FixtureTown, North Carolina', html)
        self.assertNotIn('FixtureTown', render(page, {'Example':'MeshCore'}))
