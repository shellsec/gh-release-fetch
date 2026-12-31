import unittest
from unittest.mock import patch
from tools import download_engine as engine
from tools.gui_link_converter import original_url
from tools.custom_catalog import parse_source


class CdnRouteTest(unittest.TestCase):
    def test_cdn(self):
        name = "cdn.gh-proxy.com"
        url = "https://github.com/shellsec/gh-release-fetch"
        target = "https://" + name + "/" + url
        self.assertEqual(engine.ranked_routes(url, route=name), [(name, target)])
        self.assertEqual(original_url(target), url)
        self.assertEqual(parse_source(target), parse_source(url))
        private = url + "?token=test"
        self.assertEqual(engine.ranked_routes(private, route=name), [("direct", private)])
        with patch.object(engine, "_route_cache", {}), patch.object(
            engine, "probe", side_effect=lambda u: 2 if u == target else 1
        ):
            self.assertEqual(engine.ranked_routes(url)[0], (name, target))
