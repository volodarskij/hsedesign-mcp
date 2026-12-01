import unittest
from unittest.mock import patch

from hsedesign_mcp import server

ID = "1234567890abcdef1234567890abcdef"


class ServerTests(unittest.TestCase):
    def test_accepts_project_links_and_rejects_wrong_origins(self):
        for ref in (ID, "https://hsedesign.ru/project/nazvanie-" + ID, "https://deziiign.com/edit/" + ID):
            self.assertEqual(server.project_id(ref), ID)
        for ref in ("https://example.org/project/" + ID, "https://hsedesign.ru/project/12345",
                    "https://hsedesign.ru/books/book-edit/" + ID):
            with self.assertRaises(ValueError):
                server.project_id(ref)

    def test_inspection_exposes_native_key_and_one_page(self):
        with patch.object(server, "_site") as make_site:
            make_site.return_value.project.return_value = {"projectId": ID, "title": [{"lang":"Ru","name":"Тема"}]}
            make_site.return_value.blocks.return_value = [
                {"postId": ID, "style":"image", "position": 0, "text":"", "additionalInfo":[]},
                {"postId":"0"*32, "style":"medium", "position": 1, "text":"Глава", "additionalInfo":[]}]
            result = server.inspect_project(ID, limit=1)
            self.assertEqual(result["total_blocks"], 2)
            self.assertEqual(result["next_offset"], 1)
            self.assertEqual(result["blocks"][0]["key"], "post-" + ID)

    def test_guide_includes_supported_styles(self):
        guide = server.visual_guide()
        for style in ("normal", "colored", "medium", "image"):
            self.assertIn(style, guide)
