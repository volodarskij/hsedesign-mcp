import io
import json
import unittest
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch

from hsedesign_mcp.site import Site, SiteError


PROJECT = "a" * 32
LONGREAD = "b" * 32
AUTHOR = "c" * 32
ACCOUNT = "d" * 32
POST = "e" * 32
OTHER = "f" * 32
CARD = {
    "projectId": PROJECT, "longreadId": LONGREAD, "status": 0,
    "authorId": AUTHOR, "author": {"designerId": AUTHOR, "accountId": ACCOUNT},
}
BLOCK = {"postId": POST, "longreadId": LONGREAD, "position": 0, "style": "normal",
         "text": "Было", "additionalInfo": [{"name": "canonical", "value": "yes"}]}


class SiteTest(unittest.TestCase):
    def setUp(self):
        self.card = dict(CARD)
        self.account = ACCOUNT
        self.posts = [dict(BLOCK)]
        self.add_result = POST
        self.draft_result = PROJECT
        self.urls = []
        self.writes = []
        patcher = patch("hsedesign_mcp.site.build_opener")
        self.opener = patcher.start().return_value
        self.addCleanup(patcher.stop)
        self.opener.open.side_effect = self.server

    def server(self, request, timeout):
        url = urlsplit(request.full_url)
        path = url.path
        self.urls.append((url.hostname, path, parse_qs(url.query), request.get_header("Authorization")))
        if request.get_method() == "GET":
            result = {"/geograffee/api/project/Get": self.card, "/connect/userinfo": {"account_id": self.account},
                      "/longreads/api/post/GetMany": self.posts}[path]
            return io.BytesIO(json.dumps(result).encode())
        self.writes.append((path, json.loads(request.data)))
        if path == "/geograffee/api/project/Add":
            return io.BytesIO(self.draft_result.encode())
        return io.BytesIO((self.add_result if path.endswith("/Add") else "").encode())

    def test_reads_use_author_and_longread_returning_blocks_in_order(self):
        self.posts = [dict(BLOCK, position=1), dict(BLOCK, postId=OTHER, position=0)]
        s = Site(None)
        self.assertEqual([p["postId"] for p in s.blocks(s.project(PROJECT))], [OTHER, POST])
        self.assertEqual(self.urls, [
            ("api.mediiia.ru", "/geograffee/api/project/Get", {"idProject": [PROJECT]}, None),
            ("api.mediiia.ru", "/longreads/api/post/GetMany", {"idUser": [AUTHOR], "idLongread": [LONGREAD]}, None),
        ])

    def test_owner_can_add_with_canonical_target_and_plain_uuid_response(self):
        s = Site("fixture-token")
        result = s.add(CARD, {"text": "Новое", "style": "normal"})
        self.assertEqual(result, POST)
        self.assertIn(("auth.mediiia.ru", "/connect/userinfo", {}, "Bearer fixture-token"), self.urls)
        self.assertEqual(self.writes, [("/longreads/api/post/Add", {
            "text": "Новое", "style": "normal", "postId": "string", "longreadId": LONGREAD, "userId": AUTHOR,
        })])

    def test_unknown_add_response_is_not_retried(self):
        self.add_result = "<html>ok</html>"
        with self.assertRaises(SiteError):
            Site("fixture").add(CARD, {"text": "Новое"})
        self.assertEqual(len(self.writes), 1)

    def test_cover_is_bound_to_the_verified_draft(self):
        s = Site("fixture")
        s.set_cover(CARD, OTHER)
        self.assertEqual(self.writes, [("/geograffee/api/UploadFiles/Upload", {
            "fileId": OTHER, "profileId": PROJECT, "service": "geography", "entityType": "projectimage",
        })])
        self.card["status"] = 1
        with self.assertRaises(SiteError):
            s.set_cover(CARD, OTHER)
        self.assertEqual(len(self.writes), 1)

    def test_create_owned_draft_with_russian_title_and_verify_saved_project(self):
        self.draft_result = json.dumps(PROJECT)
        s = Site("fixture")
        result = s.create_draft("Новый проект")
        self.assertEqual(result["projectId"], PROJECT)
        self.assertEqual(self.writes, [("/geograffee/api/project/Add", {
            "authorId": ACCOUNT, "seasonId": "", "competitionId": None, "tagsID": [],
            "title": [{"lang": "En", "name": ""}, {"lang": "Ru", "name": "Новый проект"}], "status": 0,
        })])
        self.assertIn(("api.mediiia.ru", "/geograffee/api/project/Get", {"idProject": [PROJECT]}, "Bearer fixture"), self.urls)

    def test_uncertain_create_and_invalid_draft_title_cannot_trigger_a_second_post(self):
        self.draft_result = "unexpected"
        for title in ["", "    ", "Новый проект"]:
            with self.assertRaises(SiteError):
                Site("fixture").create_draft(title)
        self.assertEqual(len(self.writes), 1)

    def test_published_or_unrecognized_status_fails_even_if_caller_supplies_stale_draft(self):
        for value in [1, None, False, "0"]:
            with self.subTest(value=value):
                self.card["status"] = value
                with self.assertRaises(SiteError):
                    Site("fixture").add(CARD, {"text": "test"})
        self.assertFalse(self.writes)

    def test_write_requires_token_and_identity_from_same_project(self):
        self.account = OTHER
        for token in [None, "fixture"]:
            with self.assertRaises(SiteError):
                Site(token).add(CARD, {})
        self.assertFalse(self.writes)

    def test_update_preserves_fields_from_target_and_move_sends_relative_displacement(self):
        s = Site("fixture")
        s.update(CARD, {"postId": POST, "text": "Стало"})
        s.move(CARD, POST, -2)
        self.assertEqual(self.writes[0], ("/longreads/api/post/Update",
                         {**BLOCK, "text": "Стало", "userId": AUTHOR}))
        self.assertEqual(self.writes[1], ("/longreads/api/post/IncrementPosition", {"postId": POST, "newPosition": -2}))

    def test_block_from_another_project_cannot_be_written_or_moved(self):
        s = Site("fixture")
        with self.assertRaises(SiteError):
            s.update(CARD, {"postId": OTHER, "text": "Changed"})
        with self.assertRaises(SiteError):
            s.move(CARD, OTHER, 1)
        with self.assertRaises(SiteError):
            s.add(CARD, {"longreadId": OTHER})
        self.assertFalse(self.writes)

    def test_update_aborts_after_manual_edit_and_preserves_server_values(self):
        s = Site("fixture")
        expected = dict(BLOCK)
        self.posts = [dict(BLOCK, text="Ручная правка")]
        with self.assertRaises(SiteError):
            s.update(CARD, {"postId": POST, "text": "Новая версия"}, expected=expected)
        self.assertFalse(self.writes)
        s.update(CARD, {"postId": POST, "text": "Новая версия"}, expected=self.posts[0])
        self.assertEqual(self.writes[0][1]["text"], "Новая версия")

    def test_concurrent_addition_or_position_change_conflicts_before_write(self):
        s = Site("fixture")
        before = [(POST, 0)]
        self.posts.append(dict(BLOCK, postId=OTHER, position=1))
        with self.assertRaises(SiteError):
            s.add(CARD, {"text": "Ещё один"}, expected_order=before)
        with self.assertRaises(SiteError):
            s.move(CARD, POST, 1, expected_order=before)
        self.posts = [dict(BLOCK, position=3)]
        with self.assertRaises(SiteError):
            s.move(CARD, POST, 1, expected_order=before)
        self.assertFalse(self.writes)
        s.move(CARD, POST, -1, expected_order=[(POST, 3)])
        self.assertEqual(len(self.writes), 1)

    def test_conflicting_project_identity_and_error_bodies_are_not_exposed(self):
        self.card["projectId"] = OTHER
        with self.assertRaises(SiteError):
            Site(None).project(PROJECT)
        self.opener.open.side_effect = HTTPError("https://api.mediiia.ru", 403, "sensitive", {}, io.BytesIO(b"sensitive"))
        with self.assertRaises(SiteError) as error:
            Site("fixture").project(PROJECT)
        self.assertIn("403", str(error.exception))
        self.assertNotIn("sensitive", str(error.exception))
