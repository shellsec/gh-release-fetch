import unittest
from tools.gui_link_converter import model_file


class ModelLinkTest(unittest.TestCase):
    def test_file(self):
        base = "https://huggingface.co/Qwen/Qwen3-ASR-0.6B/"
        link = base + "blob/main/sub/model.safetensors?download=true"
        result = model_file(link)
        self.assertEqual(result, "https://hf-mirror.com/Qwen/Qwen3-ASR-0.6B/resolve/main/sub/model.safetensors?download=true")
        self.assertEqual(model_file(result), result)
        self.assertEqual(model_file(result, False), link.replace("/blob/", "/resolve/"))

    def test_reject(self):
        for path in ("", "/blob/main", "/resolve/main/..", "/resolve/main/%2e%2e/f",
                     "/resolve/main/f?token=a", "/resolve/main/f#secret", "/resolve/main/f?X-Amz-Signature=a"):
            with self.assertRaises(ValueError):
                model_file("https://huggingface.co/org/model" + path)
        with self.assertRaises(ValueError):
            model_file("https://name@huggingface.co/org/model/resolve/main/f")
        self.assertEqual(model_file("https://huggingface.co/org/model", allow_page=True), "")
        self.assertIsNone(model_file("https://github.com/org/repo"))
        self.assertIsNone(model_file("https://huggingface.co.example.org/org/model/resolve/main/f"))
