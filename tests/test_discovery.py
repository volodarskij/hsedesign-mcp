import io
import json
import unittest
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch

from hsedesign_mcp.discovery import list_my_projects, projects_by_tag, search_projects, search_tags
from hsedesign_mcp.site import Site, SiteError


TAG = "1" * 32
PROJECT = "a" * 32
AUTHOR = "c" * 32
ACCOUNT = "d" * 32


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.row = {"projectId": PROJECT, "status": 1, "tagsID": [TAG], "authorId": AUTHOR,
                    "tags": [{"tagId": TAG, "title": "Графика", "metadata": "unused"}],
                    "author": {"accountId": ACCOUNT, "designerId": AUTHOR, "email": "private@example.invalid"},
                    "title": [{"lang": "en", "name": "Design"}, {"lang": "ru", "name": "Дизайн"}]}
        self.paging = {"count": 8, "pages": 4, "page": 2, "limit": 2, "offset": 2}
        self.calls = []
        patcher = patch("hsedesign_mcp.site.build_opener")
        patcher.start().return_value.open.side_effect = self.respond
        self.addCleanup(patcher.stop)

    def respond(self, request, timeout):
        url = urlsplit(request.full_url)
        query = parse_qs(url.query)
        self.calls.append((url.hostname, url.path, query, request.get_header("Authorization")))
        if url.hostname == "auth.mediiia.ru":
            data = {"account_id": ACCOUNT}
        elif url.path == "/tags/api/tags/GetTagsTree":
            leaf = {"tagId": TAG, "entityTypes": ["project_geograffee"], "title": "Типографика",
                    "name": [{"lang": "ru", "name": "Типографика"}, {"lang": "en", "name": "Typography"}]}
            alternate = dict(leaf, tagId="e" * 32, name=[], title=[
                {"lang": "Ru", "name": "Шрифт"}, {"lang": "En", "name": "Lettering"},
            ])
            data = [{"tagId": "b" * 32, "title": "Категория", "entityTypes": ["project_geograffee"],
                     "additionalTags": [leaf, dict(leaf), dict(leaf, tagId="f" * 32, entityTypes=["team"]), alternate]}]
        else:
            data = {"paging": self.paging, "data": [self.row]}
        return io.BytesIO(json.dumps(data).encode())

    def test_title_search_is_anonymous_paginated_and_returns_only_catalogue_fields(self):
        result = search_projects("á & я", page=2, limit=2)
        self.assertEqual(self.calls, [("api.mediiia.ru", "/geograffee/api/project/AutoCompletePaging",
                                      {"key": ["á & я"], "page": ["2"], "limit": ["2"], "projectStatus": ["1"]}, None)])
        self.assertEqual(result, {"paging": self.paging, "projects": [{
            "project_id": PROJECT, "title": "Дизайн", "status": 1, "url": "https://deziiign.com/project/" + PROJECT,
            "tags": [{"tag_id": TAG, "title": "Графика"}],
        }]})

    def test_tag_filter_requires_requested_tag_on_returned_cards(self):
        self.assertEqual(projects_by_tag(TAG)["projects"][0]["project_id"], PROJECT)
        self.assertEqual(self.calls[0][1], "/geograffee/api/project/GetList")
        self.assertEqual(self.calls[0][2]["tagIds"], [TAG])
        self.assertIsNone(self.calls[0][3])
        self.row["tagsID"] = []
        with self.assertRaises(SiteError):
            projects_by_tag(TAG)

    def test_suggestions_with_ids_only_can_feed_tag_lookup(self):
        self.row["tags"] = []
        self.assertEqual(search_projects("дизайн")["projects"][0]["tags"], [{"tag_id": TAG, "title": ""}])

    def test_tag_search_reads_nested_project_tags_matches_other_languages_and_deduplicates(self):
        self.assertEqual(search_tags("typography"), {"tags": [{"tag_id": TAG, "title": "Типографика"}]})
        self.assertEqual(self.calls, [("api.mediiia.ru", "/tags/api/tags/GetTagsTree", {
            "search": ["typography"], "lang": ["ru"], "status": ["0"], "isHeaderIgnored": ["true"],
        }, None)])
        self.assertEqual(search_tags("lettering"), {"tags": [{"tag_id": "e" * 32, "title": "Шрифт"}]})

    def test_private_list_checks_owner_via_userinfo_and_status(self):
        self.row["status"] = 0
        site = Site("fixture")
        result = list_my_projects(site)
        self.assertEqual(result["projects"][0]["url"], "https://deziiign.com/edit/" + PROJECT)
        self.assertEqual(self.calls[0], ("auth.mediiia.ru", "/connect/userinfo", {}, "Bearer fixture"))
        self.assertEqual(self.calls[1][2]["authorIds"], [ACCOUNT])
        self.assertEqual(self.calls[1][2]["projectStatus"], ["0"])
        self.row["author"]["accountId"] = "f" * 32
        with self.assertRaises(SiteError):
            list_my_projects(site)
        self.row["author"]["accountId"] = ACCOUNT
        self.row["status"] = 1
        with self.assertRaises(SiteError):
            list_my_projects(site, status=0)

    def test_public_search_rejects_drafts_and_invalid_input_before_lookup(self):
        with self.assertRaises(SiteError):
            search_projects("  ")
        with self.assertRaises(SiteError):
            projects_by_tag("bad")
        with self.assertRaises(SiteError):
            list_my_projects(Site("fixture"), page=0)
        with self.assertRaises(SiteError):
            search_projects("test", limit=999)
        self.assertFalse(self.calls)
        self.row["status"] = 0
        with self.assertRaises(SiteError):
            search_projects("test")
