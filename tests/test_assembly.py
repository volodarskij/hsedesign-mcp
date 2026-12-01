import json
import unittest
from copy import deepcopy

from hsedesign_mcp.assembly import assemble


PROJECT = "a" * 32
LONGREAD = "b" * 32
AUTHOR = "c" * 32
PHOTO = "d" * 32
REPLACEMENT = "e" * 32


def post(number, key=None, **fields):
    info = [{"name": "viBlockKey", "value": key}] if key else []
    return dict({"postId": f"{number:032x}", "longreadId": LONGREAD, "userId": AUTHOR,
                 "position": number, "style": "normal", "text": "old", "title": "old",
                 "color": "white", "attachments": [], "caption": "", "anchorText": "",
                 "additionalInfo": info}, **fields)


def picture(file_id, style="image", **fields):
    return dict({"key": "photo", "style": style, "caption": "Фото",
                 "media": {"file_id": file_id, "mime": "image/jpeg", "verified_complete": True}}, **fields)


class MemorySite:
    def __init__(self, posts=()):
        self.posts = deepcopy(list(posts))
        self.calls = []
        self.fail_after_add = False
        self.image_processing = "complete"

    def project(self, project_id):
        assert project_id == PROJECT
        return {"projectId": PROJECT, "longreadId": LONGREAD, "authorId": AUTHOR, "status": 0}

    def write_target(self, project):
        return project

    def blocks(self, project):
        return [dict(deepcopy(p), position=i) for i, p in enumerate(self.posts)]

    def saved(self, block):
        p = deepcopy(block)
        for attachment in p.get("attachments", []):
            file = attachment.get("file")
            if file:
                fid = file["fileId"] if self.image_processing != "opaque" else "9" * 32
                attachment["files"] = [] if self.image_processing == "pending" else [
                    {"size": "original", "fileId": fid + "_orig", "inProgress": False}]
                attachment["file"] = None
        return p

    def add(self, project, block, *, expected_order=None):
        self.calls.append("add")
        post_id = f"{len(self.posts) + 200:032x}"
        self.posts.append(dict(self.saved(block), postId=post_id))
        if self.fail_after_add:
            self.fail_after_add = False
            raise OSError("response lost")
        return post_id

    def update(self, project, block, *, expected=None):
        self.calls.append("update")
        i = next(i for i, p in enumerate(self.posts) if p["postId"] == block["postId"])
        if expected is not None and self.blocks(project)[i] != expected:
            raise RuntimeError("concurrent edit")
        self.posts[i] = self.saved(dict(self.posts[i], **block))

    def move(self, project, post_id, delta, *, expected_order=None):
        self.calls.append("move")
        i = next(i for i, p in enumerate(self.posts) if p["postId"] == post_id)
        self.posts.insert(i + delta, self.posts.pop(i))


class AssemblyTest(unittest.TestCase):
    def apply(self, site, desired):
        plan = assemble(site, PROJECT, desired)
        return assemble(site, PROJECT, desired, True, plan["revision"])

    def test_uncertain_add_recovers_on_new_plan_and_never_duplicates(self):
        site = MemorySite()
        desired = [{"key": "first", "style": "normal", "text": "Исходный текст"},
                   picture(PHOTO)]
        first_plan = assemble(site, PROJECT, desired)
        self.assertFalse(site.calls)
        site.fail_after_add = True
        with self.assertRaises(OSError):
            assemble(site, PROJECT, desired, True, first_plan["revision"])
        confirmed = self.apply(site, desired)
        self.assertTrue(confirmed["verified"])
        self.assertEqual([p["style"] for p in site.posts], ["normal", "image"])
        self.assertEqual(site.calls, ["add", "add"])
        self.assertEqual(assemble(site, PROJECT, desired)["operations"], [])
        self.assertTrue(self.apply(site, desired)["verified"])
        self.assertEqual(site.calls, ["add", "add"])

    def test_same_caption_replaces_media_and_confirms_original_variant(self):
        site = MemorySite()
        self.apply(site, [picture(PHOTO)])
        self.apply(site, [picture(REPLACEMENT)])
        self.assertEqual(site.calls, ["add", "update"])
        attachment = site.posts[0]["attachments"][0]
        self.assertEqual(attachment["files"][0]["fileId"], REPLACEMENT + "_orig")
        info = {a["name"]: a["value"] for a in site.posts[0]["additionalInfo"]}
        self.assertEqual(json.loads(info["captionPosition"])["bottom"], {"text": "Фото", "visible": True})
        self.assertEqual(self.apply(site, [picture(REPLACEMENT)])["operations"], [])

    def test_stale_or_absent_revision_blocks_every_write(self):
        site = MemorySite([post(1, "x")])
        desired = [{"key": "x", "style": "normal", "text": "Новое"}]
        revision = assemble(site, PROJECT, desired)["revision"]
        site.posts[0]["text"] = "Правка автора"
        for token in [revision, None]:
            with self.assertRaises(ValueError):
                assemble(site, PROJECT, desired, True, token)
        self.assertEqual(site.posts[0]["text"], "Правка автора")
        self.assertEqual(site.calls, [])

    def test_pending_and_unidentified_processed_media_are_reported_without_reposting(self):
        for mode, field in [("pending", "pending_media"), ("opaque", "unverified_media")]:
            with self.subTest(mode=mode):
                site = MemorySite()
                site.image_processing = mode
                for _ in range(2):
                    result = self.apply(site, [picture(PHOTO)])
                    self.assertFalse(result["verified"])
                    self.assertEqual(result[field], ["photo"])
                self.assertEqual(site.calls, ["add"])

    def test_keeps_other_posts_in_slots_and_preserves_unknown_fields(self):
        site = MemorySite([post(1), post(2, "b"), post(3), post(4, "a", buttons=["button"],
                    attachments=[{"file": None, "files": [{"fileId": "original"}]}])])
        original = deepcopy(site.posts)
        desired = [{"key": k, "style": "normal", "text": "edited"} for k in ["a", "new", "b"]]
        self.assertTrue(self.apply(site, desired)["verified"])
        self.assertEqual([p["postId"] for p in (site.posts[0], site.posts[2])],
                         [original[0]["postId"], original[2]["postId"]])
        self.assertEqual(site.posts[1]["attachments"], original[3]["attachments"])
        self.assertEqual(site.posts[1]["buttons"], ["button"])
        self.assertEqual(site.posts[4]["postId"], original[1]["postId"])
        self.assertEqual(self.apply(site, desired)["operations"], [])

    def test_native_post_updates_only_by_address_and_does_not_adopt_equal_text(self):
        native = post(10)
        site = MemorySite([native])
        desired = [{"key": "new", "text": "old", "style": "normal"}]
        self.apply(site, desired)
        self.assertEqual(site.calls, ["add"])
        addressed = [{"key": "post-" + native["postId"], "text": "fixed", "style": "normal"}]
        self.apply(site, addressed)
        self.assertEqual(site.posts[0]["text"], "fixed")
        for missing in [site.posts[1]["postId"], "f" * 32]:
            with self.assertRaises(ValueError):
                assemble(site, PROJECT, [dict(addressed[0], key="post-" + missing)])
        self.assertEqual(site.calls, ["add", "update"])

    def test_rejects_duplicates_incomplete_media_or_image_without_attachment_before_writing(self):
        duplicate = {"key": "new", "style": "normal", "text": "T"}
        site = MemorySite()
        for invalid in [[duplicate, duplicate], [duplicate, {"key": "no-photo", "style": "image"}],
                        [duplicate, picture(PHOTO, media={"file_id": PHOTO, "mime": "image/jpeg",
                                                         "verified_complete": False})]]:
            with self.assertRaises(ValueError):
                self.apply(site, invalid)
        self.assertEqual(site.calls, [])

    def test_native_caption_edit_updates_attachment_and_explains_diff(self):
        site = MemorySite()
        self.apply(site, [picture(PHOTO)])
        edited = [{"key": "photo", "style": "image", "caption": "Подпись редактора"}]
        plan = assemble(site, PROJECT, edited)
        self.assertEqual(plan["operations"][0]["changes"]["caption"],
                         {"before": "Фото", "after": "Подпись редактора"})
        self.apply(site, edited)
        attachment = site.posts[0]["attachments"][0]
        self.assertEqual([attachment[field] for field in ["text", "description"]],
                         ["Подпись редактора", "Подпись редактора"])
        self.assertEqual(attachment["files"][0]["fileId"], PHOTO + "_orig")
        media_diff = assemble(site, PROJECT, [picture(REPLACEMENT)])["operations"][0]["changes"]["media"]
        self.assertEqual(media_diff, {"before": PHOTO, "after": REPLACEMENT})

    def test_a_late_native_edit_is_not_overwritten(self):
        class ConcurrentSite(MemorySite):
            def update(self, project, block, *, expected=None):
                self.posts[0]["text"] = "Правка одновременно в редакторе"
                return super().update(project, block, expected=expected)
        site = ConcurrentSite([post(1, "x")])
        with self.assertRaisesRegex(RuntimeError, "concurrent edit"):
            self.apply(site, [{"key": "x", "style": "normal", "text": "Запрошенный текст"}])
        self.assertEqual(site.posts[0]["text"], "Правка одновременно в редакторе")

    def test_long_diffs_include_the_changed_phrase_without_returning_the_full_block(self):
        shared = "Предыдущая строка. " * 100
        site = MemorySite([post(1, "x", text=shared + "Было", title=shared + "Было")])
        desired = [{"key": "x", "style": "normal", "text": shared + "Стало"}]
        delta = assemble(site, PROJECT, desired)["operations"][0]["changes"]["text"]
        self.assertIn("Было", delta["before"])
        self.assertIn("Стало", delta["after"])
        self.assertLess(len(delta["after"]), 140)

    def test_server_finishing_a_previous_photo_during_assembly_is_allowed(self):
        class FinishingSite(MemorySite):
            def add(self, project, block, *, expected_order=None):
                if self.posts:
                    attachment = self.posts[0]["attachments"][0]
                    attachment.update(files=[{"fileId": PHOTO + "_orig", "size": "original"}],
                                      originalImageInfo={"width": 100, "height": 50})
                return super().add(project, block, expected_order=expected_order)

        site = FinishingSite()
        site.image_processing = "pending"
        desired = [picture(PHOTO), {"key": "end", "style": "medium", "text": "В итоге"}]
        self.assertTrue(self.apply(site, desired)["verified"])
        self.assertEqual(site.calls, ["add", "add"])
