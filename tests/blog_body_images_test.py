import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "build"))
import blog_build


class BodyImageTests(unittest.TestCase):
    def test_inline_images_and_ordinary_content(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(blog_build, "ROOT", Path(tmp)):
            folder = Path(tmp) / "images" / "blog"
            folder.mkdir(parents=True)
            for n in (1, 2):
                (folder / f"sample-0{n}.webp").touch()
            md = ('도입\n![표의 "금액" & 조건](/images/blog/sample-01.webp)\n'
                  '- 목록\n![두 번째 예시](/images/blog/sample-02.webp)\n결론')
            body = blog_build.md_to_html(md)
            self.assertEqual(body.count('<img '), 2)
            self.assertIn('alt="표의 &quot;금액&quot; &amp; 조건"', body)
            self.assertIn('</ul>\n<figure', body)
            self.assertTrue(body.endswith('</figure>\n<p>결론</p>'))
            self.assertEqual(blog_build.md_to_html('첫째\n\n둘째'), '<p>첫째</p>\n<p>둘째</p>')

    def test_missing_image_or_invalid_markup(self):
        for item in ('![](/images/blog/a.webp)', '![설명](https://example.com/a.webp)',
                     '![설명](/images/blog/../a.webp)', '![photo](/images/blog/a.webp)'):
            with self.subTest(item=item), self.assertRaises(ValueError):
                blog_build.md_to_html(item)
        with self.assertRaises(FileNotFoundError):
            blog_build.md_to_html('![그림](/images/blog/missing-test-image.webp)')
