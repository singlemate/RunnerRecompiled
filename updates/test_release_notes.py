import json
import unittest
from unittest.mock import patch

from release_notes import END, START, render_notes, sync


class ReleaseNotesTests(unittest.TestCase):
    def setUp(self):
        names = ["RunnerBuilder-1.0.0.apk", "RunnerBuilder.exe", "SHA256SUMS.txt",
                 "runnerbuilder_1.0.0-1_amd64.deb",
                 *(f"RunnerBuilder-1.0.0-1-macOS.{ext}" for ext in ("dmg", "pkg", "zip"))]
        self.release = dict(id=1, tag_name="builder-1.0.0-rc1", draft=False,
                            prerelease=True, body="## Changes\n\nUser notes",
                            assets=[dict(name=n, state="uploaded", size=10) for n in names])

    def test_late_upload_preserves_notes(self):
        r = self.release
        r["body"] = "Intro\n" + render_notes(r)
        self.assertIn("/builder-1.0.0-rc1/", r["body"])
        with patch("release_notes.subprocess.check_output") as fetch:
            sync([r])
            fetch.assert_not_called()
        r["assets"].append(dict(name="runnerbuilder_1.0.0-2_amd64.deb", state="uploaded", size=10))
        result = render_notes(r)
        self.assertIn("-2_amd64.deb", result)
        self.assertNotIn("-1_amd64.deb", result)
        self.assertTrue(result.startswith("Intro\n" + START))
        self.assertTrue(result.endswith(END + "\n\n## Changes\n\nUser notes"))
        self.assertEqual(result, render_notes(dict(r, body=result)))

    def test_skip(self):
        r = self.release
        for changes in (dict(draft=True), dict(assets=[]), dict(tag_name="builder-0.5.3"),
                        dict(tag_name="other")):
            self.assertEqual(render_notes(r | changes), r["body"])
        with self.assertRaises(ValueError):
            render_notes(dict(r, body=START))

    def test_patch_only_body_with_latest_notes(self):
        new = dict(self.release, body="New text")
        with patch("release_notes.subprocess.check_output", return_value=json.dumps(new)), \
                patch("release_notes.subprocess.run") as send:
            sync([self.release])
            send.assert_called_once()
            self.assertEqual(json.loads(send.call_args.kwargs["input"]), {"body": render_notes(new)})
