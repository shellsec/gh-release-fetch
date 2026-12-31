import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock
from tools.download_engine import download_url
from types import SimpleNamespace
from unittest.mock import patch

from tools import mcp_models as models
from tools.gui_mcp import DesktopMCP


class ModelTests(unittest.TestCase):
    def test_single_byte_probe_returning_200(self):
        def request(url, headers, **kwargs):
            response = MagicMock()
            response.__enter__.return_value = response
            response.status_code = 200
            response.headers = {"Content-Length": "1", "Content-Range": "bytes 0-0/4"} if "Range" in headers else {"Content-Length": "4"}
            response.iter_content.return_value = [b"test"]
            return response

        with TemporaryDirectory() as folder:
            result = download_url("https://example.org/file", Path(folder)/"file",
                                  request=request, report=lambda *_: None)
            self.assertEqual(result.read_bytes(), b"test")

    def setUp(self):
        self.mcp = object.__new__(DesktopMCP)
        self.mcp.config = {"downloads": True}

    def test_catalog(self):
        rows = {}
        for ident in ('a', 'b', 'c'):
            for platform in ('windows', 'linux'):
                rows[len(rows)] = dict(group='models', platform=platform, category='AI', subcategory='LLM',
                                       app=dict(id=ident, open_page_only=True, open_page_url='https://example.org/'+ident))
        self.mcp.app = SimpleNamespace(entries=rows)
        search = lambda **kw: self.mcp.on_gui('catalog_search', kw)
        self.assertEqual(len(search()), 3)
        first = search(page_size=2, subcategory='LLM')
        self.assertEqual(first['items'][0]['platforms'], ['windows', 'linux'])
        self.assertTrue(first['has_more'])
        self.assertEqual(search(page=2, page_size=2)['items'][0]['id'], 'c')
        self.assertEqual(search(page=1, platform='linux')['total'], 3)
        self.assertEqual(search(page=1, subcategory='unknown')['total'], 0)
        for args in (dict(page=False), dict(page=0), dict(page_size=101)):
            with self.assertRaises(ValueError):
                search(**args)

    @patch('tools.gui_mcp.choose_route')
    @patch('tools.mcp_models.metadata')
    def test_sensitive(self, metadata, choose):
        for url in ('https://github.com/a/b?token=test', 'https://u:secret@github.com/a/b',
                    'https://huggingface.co/a/b/resolve/main/file?X-Amz-Signature=test',
                    'https://hf-mirror.com/a/b/blob/main/../file',
                    'https://github.com/a/b%3Ftoken=test', 'https://objects.githubusercontent.com/x'):
            for name, args in [('convert_link', dict(url=url)), ('download', dict(urls=[url]))]:
                with self.assertRaises(ValueError) as raised:
                    self.mcp.invoke(name, args)
                self.assertNotIn('secret', str(raised.exception))
        metadata.assert_not_called()
        choose.assert_not_called()

    @patch('tools.mcp_models.metadata')
    def test_preview(self, meta):
        meta.return_value = dict(sha='1234', siblings=[dict(rfilename='a/model-Q4_K_M.gguf', size=52,
                                                            lfs=dict(sha256='a'*64))])
        item = models.preview(dict(model_id='org/repo', filter='GGUF'))['items'][0]
        self.assertEqual(item['quantization'], 'Q4_K_M')
        self.assertEqual(item['size_bytes'], 52)
        self.assertEqual(models.model_target(item['url'], 'direct', {})['url'], item['url'])
        self.assertEqual(models.model_target(item['url'], 'auto', {})['route'], 'hf-mirror.com')
        meta.return_value = dict(gated='manual')
        with self.assertRaises(ValueError):
            models.model_target(item['url'], 'auto', {})
        self.mcp.config['downloads'] = False
        with self.assertRaisesRegex(ValueError, 'disabled'):
            self.mcp.invoke('download', dict(urls=[item['url']]))

    @patch('tools.mcp_models.metadata')
    def test_modelscope(self, meta):
        meta.return_value = dict(TotalCount=2, Models=[dict(Path='org', Name='model')])
        row = models.search(dict(provider='modelscope', query='model', page_size=1))
        self.assertTrue(row['has_more'])
        self.assertEqual(row['items'][0]['id'], 'org/model')
        meta.return_value = dict(Files=[dict(Type='tree'), dict(Type='blob', Path='test file', Size=2)])
        item = models.preview(dict(provider='modelscope', model_id='org/model'))['items'][0]
        self.assertTrue(item['url'].endswith('/resolve/master/test%20file'))
        self.assertEqual(models.model_target(item['url'], 'auto', {})['route'], 'direct')

