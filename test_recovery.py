"""Offline checks for the Cascade paired installer selection."""
import io
import json
import unittest
import zipfile
from hashlib import sha256
from sync_repeaters import CURRENT, paired_installer


class Recovery(unittest.TestCase):
    def setUp(self):
        self.variant = 'board_repeater-with-bootloader-2.4.22-full-ota'
        self.name = self.variant + '-' + CURRENT + '.zip'
        self.meta = dict(profile='board', release='2.4.22', automatic_delay_seconds=70,
                         app_offset=3, image_bytes=4, candidate_sha256=sha256(b'boot').hexdigest())

    def resolve(self, binary=b'app', image=b'appboot', sd=182):
        caps = dict(artifact_target=self.variant, verified=True, capabilities=['bootloader.embedded'],
                    embedded_bootloader=self.meta)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w') as z:
            app = dict(bin_file='app.bin',dat_file='app.dat',init_packet_data=dict(softdevice_req=[sd]))
            z.writestr('manifest.json', json.dumps(dict(manifest=dict(application=app))))
            z.writestr('app.bin', image)
            z.writestr('app.dat', b'dat')
        return paired_installer('board_repeater-full-ota', 'board', binary, 182, {self.name},
                                lambda key: buf.getvalue() if key == self.name else json.dumps(caps))

    def test_pair(self):
        self.assertTrue(self.resolve())
        self.assertIsNone(self.resolve(image=b'appboot'+bytes(0xD4000-0x26000)))
        self.assertIsNone(self.resolve(binary=bytes(0xD4000-0x26000)))

    def test_mismatch(self):
        for args in [dict(binary=b'bad'), dict(image=b'appFAIL'), dict(sd=291)]:
            with self.assertRaises(ValueError):
                self.resolve(**args)
        self.meta['profile'] = 'other'
        with self.assertRaises(ValueError):
            self.resolve()


if __name__ == '__main__':
    unittest.main()
