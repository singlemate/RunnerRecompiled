from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import ship


class ShipTests(unittest.TestCase):
    def test_signed_input_is_pinned(self):
        with tempfile.TemporaryDirectory() as work, patch.object(ship, "ROOT", Path(work)):
            (ship.ROOT/"packaging").mkdir()
            name = "RunnerBuilder-1.2.3.apk"
            (ship.ROOT/"packaging"/(name+".sha256")).write_text("a"*64+"\n")
            ship.verify_pin(name, "a"*64)
            with self.assertRaises(ValueError):
                ship.verify_pin(name, "b"*64)

    @patch.dict("os.environ", RUNNER_BUILD_TOOLS="tools")
    @patch("ship.subprocess.run")
    @patch("ship.subprocess.check_output")
    def test_only_production_mobile_package(self, output, run):
        cert = "Signer #1 certificate SHA-256 digest: " + ship.ANDROID_CERT
        line = b"package: name='org.mirrorsedge.research.mobile' versionCode='33' versionName='0.6.0'"
        info = dict(versionCode=33, versionName="0.6.0")
        for manifest in (line.replace(b"mobile", b"mobile.preview"), line.replace(b"33", b"32"),
                         line.replace(b"0.6.0", b"0.5.4")):
            output.side_effect = [cert, manifest]
            with self.assertRaises(ValueError):
                ship.verify_apk("app.apk", info)
        output.side_effect = [cert, line]
        ship.verify_apk("app.apk", info)
        run.assert_called_once()

    def setUp(self):
        self.info = {"versionName": "1.2.3"}
        self.hashes = {n: "a"*64 for n in ship.packages("1.2.3")}
        self.assertEqual(len(self.hashes), 10)
        self.hashes.update({p+"-stable.json": "b"*64 for p in ship.assets("1.2.3")})
        self.hashes["SHA256SUMS.txt"] = "c"*64
        self.hashes["SHA256SUMS-linux-1.2.3-1.txt"] = "d"*64
        self.draft = dict(id=45, tag_name="builder-1.2.3", target_commitish="sha", draft=True,
                          prerelease=False, body="User notes", assets=[])
        self.assets = [dict(name=n, state="uploaded", size=100, digest="sha256:"+h)
                       for n, h in self.hashes.items()]

    def publish(self, draft):
        ship.publish(Path("out"), self.hashes, self.info, "sha", "stable", 42, "notes", draft)

    @patch("ship.subprocess.run")
    @patch("ship.api")
    def test_new_release(self, api, run):
        api.side_effect = [self.draft, dict(self.draft, assets=self.assets), dict(sha="sha"),
                           dict(draft=False, html_url="mock release")]
        self.publish(None)
        self.assertTrue(api.call_args_list[0].kwargs["draft"])
        self.assertEqual(set(run.call_args.args[0][6:]), {Path("out")/n for n in self.hashes})
        self.assertNotIn("--clobber", run.call_args.args[0])
        self.assertFalse(api.call_args.kwargs["draft"])
        self.assertIn("User notes", api.call_args.kwargs["body"])
        self.assertIn(".AppImage", api.call_args.kwargs["body"])

    @patch("ship.subprocess.run")
    @patch("ship.api")
    def test_resume_only_missing(self, api, run):
        api.side_effect = [dict(self.draft, assets=self.assets), dict(sha="sha"), dict(draft=False, html_url="mock release")]
        self.publish(dict(self.draft, assets=self.assets[1:]))
        self.assertEqual(run.call_args.args[0][6:], [Path("out")/self.assets[0]["name"]])

    @patch("ship.subprocess.run")
    @patch("ship.api")
    def test_mismatch_keeps_draft(self, api, run):
        for error in (dict(state="starter"), dict(digest="sha256:wrong"), dict(name="unexpected")):
            api.return_value = dict(self.draft, assets=[self.assets[0] | error])
            with self.assertRaises(ValueError):
                self.publish(self.draft)
        self.assertTrue(all(len(c.args) == 1 for c in api.call_args_list))

    @patch("ship.subprocess.run")
    def test_dont_modify_wrong_release(self, run):
        for changes in (dict(draft=False), dict(target_commitish="other"), dict(prerelease=True)):
            with self.assertRaises(ValueError):
                self.publish(self.draft | changes)
        run.assert_not_called()

    @patch("ship.api")
    def test_build_provenance(self, api):
        valid = dict(head_sha="sha", path=ship.WORKFLOW, head_repository=dict(full_name=ship.REPO),
                     event="push", conclusion="success")
        api.return_value = valid
        self.assertEqual(ship.build_run("sha", 10), 10)
        for changes in (dict(head_sha="other"), dict(event="pull_request"), dict(conclusion="failure"),
                        dict(path="other.yml"), dict(head_repository=dict(full_name="fork"))):
            api.return_value = valid | changes
            with self.assertRaises(ValueError):
                ship.build_run("sha", 10)

    @patch("ship.subprocess.run")
    @patch("ship.api")
    def test_preview_not_latest(self, api, run):
        draft = dict(self.draft, prerelease=True, assets=self.assets)
        api.side_effect = [draft, dict(sha="sha"), dict(draft=False, html_url="mock preview")]
        ship.publish(Path("out"), self.hashes, self.info, "sha", "prerelease", 42, "notes", draft)
        self.assertEqual(api.call_args.kwargs["make_latest"], "false")
        run.assert_not_called()

    @patch("ship.subprocess.run")
    @patch("ship.api")
    def test_dispatch_and_wait(self, api, run):
        api.side_effect = [dict(workflow_run_id=10, html_url="mock workflow"),
                           dict(head_sha="sha", path=ship.WORKFLOW, head_repository=dict(full_name=ship.REPO),
                                event="workflow_dispatch", conclusion="success")]
        self.assertEqual(ship.build_run("sha", None), 10)
        self.assertIn("--exit-status", run.call_args.args[0])
