import unittest
from pathlib import Path
from unittest.mock import patch
from tools import weekly_catalog as w


def asset(name):
    return dict(name=name,state="uploaded",size=12,browser_download_url="https://github.com/org/app/releases/download/v1/"+name)


class MobileTests(unittest.TestCase):
    def test_apk(self):
        entry=w.mobile_entry("org/app","android",list(map(asset,["arm64.apk","universal.apk","debug.apk"])),"")
        self.assertFalse(entry["open_page_only"])
        self.assertIn("universal",entry["installer_filename_regex"])

    def test_ambiguity(self):
        self.assertTrue(w.mobile_entry("org/app","android",[asset("a.apk"),asset("b.apk")],"")["open_page_only"])
        self.assertIsNone(w.mobile_entry("org/app","android",[asset("app-debug.apk")],""))

    def test_ios(self):
        url="https://apps.apple.com/cn/app/sample/id1234567"
        self.assertEqual(w.mobile_entry("org/app","ios",[asset("a.ipa")],url)["open_page_url"],url)
        self.assertEqual(w.store_id(url),w.store_id(url.replace("cn/app/sample","us/app/name")))
        self.assertTrue(w.mobile_entry("org/app","ios",[asset("a.ipa")],"")["open_page_only"])
        self.assertIsNone(w.mobile_entry("org/app","ios",[],""))

    def test_repeated(self):
        shards={Path("apps-mobile")/k/"11-工具.json":[] for k in w.MOBILE}
        shards[Path("apps/windows/11-工具.json")]=[dict(repo_path="org/app")]
        data={"":dict(full_name="org/app",description="mobile app",language="Swift",topics=[],fork=False,
                       archived=False,disabled=False,stargazers_count=120,license=dict(spdx_id="MIT"),pushed_at="2099"),
              "/releases/latest":{"assets":[asset("a.ipa"),asset("a.apk")]},"/readme":{}}
        with patch.object(w,"get",side_effect=lambda repo,suffix="":data[suffix]),patch.object(w,"classify",return_value={"org/app":["工具","移动端日程管理工具",[]]}):
            self.assertEqual(w.mobile_review(shards,["org/app","ORG/APP"],set(),[],set()),{"org/app"})
            self.assertFalse(w.mobile_review(shards,["org/app"],set(),[],set()))
            self.assertEqual([len(x) for x in shards.values()],[1,1,1])

    def test_mobile_fallback(self):
        import base64
        shards={Path("apps-mobile")/k/"11-工具.json":[] for k in w.MOBILE}
        url="https://apps.apple.com/app/id1586449703"
        data={"":dict(full_name="org/app",description="server monitor",language="Rust",topics=[],fork=False,
                       archived=False,disabled=False,stargazers_count=120,license=dict(spdx_id="MIT"),pushed_at="2099"),
              "/releases/latest":{"assets":[asset("a-unsigned.ipa")]},"/readme":{"encoding":"base64","content":base64.b64encode(url.encode()).decode()}}
        with patch.object(w,"get",side_effect=lambda repo,suffix="":data[suffix]),patch.object(w,"classify",side_effect=ValueError):
            self.assertEqual(w.mobile_review(shards,["org/app"],set(),[],set()),{"org/app"})
            self.assertEqual(shards[Path("apps-mobile/ios/11-工具.json")][0]["open_page_url"],url)
            self.assertEqual(w.store_id(url),"store:1586449703")
