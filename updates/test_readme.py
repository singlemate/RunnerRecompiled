import re
import unittest

from readme import ROOT, render


class ReadmeTests(unittest.TestCase):
    def setUp(self):
        self.text = (ROOT / "README.md").read_text(encoding="utf-8")
        self.release = dict(tag_name="builder-1.2.3", draft=False, prerelease=False, assets=[])
        self.add("RunnerBuilder-1.2.3.apk", "RunnerBuilder.exe", "SHA256SUMS.txt",
                 "runnerbuilder_1.2.3-1_amd64.deb",
                 *(f"RunnerBuilder-1.2.3-1-macOS.{ext}" for ext in ("dmg", "pkg", "zip")))

    def add(self, *names):
        self.release["assets"].extend(dict(name=n, size=1, state="uploaded") for n in names)

    def test_only_actual_assets_and_repeatable(self):
        output = render(self.text, self.release)
        self.assertEqual(output, render(output, self.release))
        linked = re.findall(r"/download/builder-1\.2\.3/([^)]+)", output)
        self.assertEqual(set(linked), {a["name"] for a in self.release["assets"]})
        self.assertNotIn(".AppImage", output)
        self.assertNotIn("actions/runs/53269587311", output)
        for key in ("downloads", "linux-install"):
            pattern = f"<!-- {key}:start -->.*?<!-- {key}:end -->"
            self.text = re.sub(pattern, "", self.text, flags=re.S)
            output = re.sub(pattern, "", output, flags=re.S)
        self.assertEqual(output, self.text)

    def test_revisions_and_commands(self):
        self.add("runnerbuilder_1.2.3-10_amd64.deb", "runnerbuilder_1.2.3-9_amd64.deb",
                 "RunnerBuilder-1.2.3-2-x86_64.AppImage", "RunnerBuilder-1.2.3-2-x86_64.tar.xz",
                 "runnerbuilder-1.2.3-2.x86_64.rpm", "runnerbuilder-1.2.3-2-x86_64.pkg.tar.zst",
                 "SHA256SUMS-linux-1.2.3-2.txt", "RunnerBuilder-1.2.3-1-macOS.dmg.sha256")
        output = render(self.text, self.release)
        self.assertIn("apt install ./runnerbuilder_1.2.3-10_amd64.deb", output)
        self.assertNotIn("runnerbuilder_1.2.3-9", output)
        for asset in self.release["assets"]:
            if not asset["name"].endswith(".deb"):
                self.assertIn(asset["name"], output)
        self.assertIn("./RunnerBuilder-1.2.3-2-x86_64/runnerbuilder", output)

    def test_late_upload_without_release_edit(self):
        published = render(self.text, self.release)
        name = "RunnerBuilder-1.2.3-2-x86_64.AppImage"
        self.add(name)
        upload = self.release["assets"][-1]
        upload["state"] = "starter"
        self.assertEqual(published, render(published, self.release))
        upload.update(state="uploaded", size=0)
        self.assertEqual(published, render(published, self.release))
        upload["size"] = 1024
        updated = render(published, self.release)
        self.assertIn(f"/download/builder-1.2.3/{name}", updated)
        self.assertIn(f"chmod +x {name}", updated)
        self.assertEqual(updated, render(updated, self.release))

    def test_preview_is_separate(self):
        previews = [dict(tag_name="builder-1.2.2", draft=False, prerelease=True),
                    dict(tag_name="builder-1.4.0", draft=True, prerelease=True),
                    dict(tag_name="builder-1.3.0-rc1", draft=False, prerelease=True)]
        result = render(self.text, self.release, previews)
        self.assertIn("Pre-release 1.3.0-rc1", result)
        self.assertIn("1.2.3 stable", result)
        self.assertNotIn("Pre-release 1.4.0", result)
        self.assertNotIn("Pre-release", render(result, self.release, previews[:1]).split("## Quick start")[0])

    def test_incomplete_upload(self):
        for asset in self.release["assets"]:
            asset["state"] = "starter"
            with self.assertRaises(ValueError):
                render(self.text, self.release)
            asset["state"] = "uploaded"

    def test_wrong_release_or_markers(self):
        for change in (dict(draft=True), dict(prerelease=True), dict(tag_name="other")):
            with self.assertRaises(ValueError):
                render(self.text, self.release | change)
        with self.assertRaises(ValueError):
            render(self.text + "<!-- downloads:start -->", self.release)

    def test_russian_downloads_track_english_and_late_uploads(self):
        ru = (ROOT / "README.ru.md").read_text(encoding="utf-8")
        previews = [dict(tag_name="builder-1.3.0", draft=False, prerelease=True)]
        first = render(ru, self.release, previews, "ru")
        self.assertIn("Тестовая версия 1.3.0", first)
        self.assertNotIn(".AppImage", first)
        self.add("RunnerBuilder-1.2.3-2-x86_64.AppImage", "SHA256SUMS-linux-1.2.3-2.txt")
        updated = render(first, self.release, previews, "ru")
        self.assertIn("Если FUSE недоступен", updated)
        self.assertEqual(updated, render(updated, self.release, previews, "ru"))
        en = render(self.text, self.release, previews)
        pattern = r"/releases/download/[^)]+"
        self.assertEqual(re.findall(pattern, en), re.findall(pattern, updated))
