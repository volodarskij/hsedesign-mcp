import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from hsedesign_mcp.upload import upload_image_file, read_image, UPLOADER


class UploadTests(unittest.TestCase):
    def test_offset_recovery_and_content_cache(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            image = root / "picture.png"
            image.write_bytes(b"\x89PNG\r\n\x1a\nfirst")
            state = root / "uploads.db"
            offset, starts = 0, 0

            def request(method, url, headers, data=None):
                nonlocal offset, starts
                if method == "POST":
                    starts += 1
                    offset = 0
                    return {"Location": UPLOADER + str(starts) * 32}
                if method == "PATCH":
                    self.assertEqual(int(headers["Upload-Offset"]), offset)
                    offset += len(data)
                    if starts == 1:
                        raise OSError("lost acknowledgement")
                return {"Upload-Offset": str(offset), "Upload-Length": str(image.stat().st_size)}

            with patch("hsedesign_mcp.upload._request", side_effect=request):
                result = upload_image_file(root, "picture.png", state)
                self.assertTrue(result["verified_complete"])
                self.assertEqual(upload_image_file(root, "picture.png", state), result)
                image.write_bytes(b"\x89PNG\r\n\x1a\nother")
                self.assertNotEqual(upload_image_file(root, "picture.png", state)["file_id"], result["file_id"])
                self.assertEqual(starts, 2)

    def test_rejects_escaped_path_and_nonimage(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaises(ValueError):
                read_image(root, "../elsewhere")
            (root / "key.jpg").write_text("a private config")
            with self.assertRaises(ValueError):
                read_image(root, "key.jpg")
