import base64
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import client
import check_release


class UpdateLanguages(unittest.TestCase):
    def test_status_and_details(self):
        for language in ("ru", "de", "fr", "es", "pt", "pl", "zh"):
            for status in ("Up to date", "Available: 0.6.2", "Update failed: ValueError",
                           "Saved in Downloads/RunnerBuilder: 0.6.2",
                           "Build active. Check again after it finishes.",
                           "Installed. Restart RunnerBuilder."):
                with self.subTest(language=language, status=status):
                    result = client.localized_status(status, language)
                    self.assertNotEqual(result, status)
                    self.assertTrue(result.endswith(status.partition(": ")[2]))
        self.assertEqual(client.localized_status("Unknown: detail", "de"), "Unknown: detail")
        self.assertEqual(client.localized_status("Available: 1", "en"), "Available: 1")


class Desktop(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.key = self.root/'public.pem'
        self.private = self.root/'temporary.pem'
        subprocess.run(['openssl','genrsa','-out',self.private,'2048'], capture_output=True,check=True)
        subprocess.run(['openssl','rsa','-in',self.private,'-pubout','-out',self.key],capture_output=True,check=True)
        self.data = b'test package'
        self.info = dict(versionCode=33,versionName='0.5.5',tag='builder-0.5.5',
                         size=len(self.data),sha256=hashlib.sha256(self.data).hexdigest())

    def feed(self, platform, channel):
        item = dict(self.info, platform=platform,channel=channel,file=client.filename(platform,'0.5.5'))
        raw = json.dumps(item).encode()
        sig = subprocess.check_output(['openssl','dgst','-sha256','-sign',self.private],input=raw)
        return json.dumps(dict(data=base64.b64encode(raw).decode(),signature=base64.b64encode(sig).decode())).encode()

    def test_signed_channels(self):
        for platform in ['linux','macos']:
            for channel in ['stable','prerelease']:
                feed = self.feed(platform,channel)
                info = client.decode(feed,platform,channel,self.key)
                with self.assertRaises(ValueError):
                    client.decode(feed,'windows',channel,self.key)
                with self.assertRaises(ValueError):
                    client.decode(feed,platform,'unknown',self.key)
                broken = json.loads(feed)
                broken['data'] = base64.b64encode(b'{}').decode()
                with self.assertRaises(subprocess.CalledProcessError):
                    client.decode(json.dumps(broken),platform,channel,self.key)
                path = client.download(info,self.root,lambda *a,**kw:io.BytesIO(self.data))
                with self.assertRaises(ValueError):
                    client.download(info,self.root,lambda *a,**kw:io.BytesIO(b'invalid'))
                self.assertEqual(path.read_bytes(), self.data)

    def test_auto_modes_and_downgrade(self):
        (self.root/'version-builder.json').write_text('{"versionCode":32}')
        with patch.object(client,'HERE',self.root/'updates'), patch.object(client.Path,'home',return_value=self.root), \
                patch.object(client,'install') as install, patch.object(client,'download') as download, \
                patch.object(client,'decode',return_value=self.info), \
                patch('urllib.request.urlopen',side_effect=lambda *a,**kw: io.BytesIO(b'feed')):
            client.check('linux','stable','notify')
            download.assert_not_called()
            client.check('linux','stable','download')
            download.assert_called_once()
            install.assert_not_called()
            client.check('linux','stable','install')
            install.assert_called_once()
            import fcntl
            with (self.root/'.runnerbuilder-work.lock').open('a') as handle:
                fcntl.flock(handle,fcntl.LOCK_EX)
                self.assertIn('active',client.check('linux','stable','install'))
                install.assert_called_once()
            self.info['versionCode']=31
            client.check('linux','stable','install')
            install.assert_called_once()

    def test_incomplete_release(self):
        with self.assertRaisesRegex(ValueError,'Missing or invalid package'):
            check_release.check(self.root,True)
