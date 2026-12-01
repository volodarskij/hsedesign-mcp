"""Client for DEZIIIGN projects and longread blocks."""

import json
import re
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener


API = "https://api.mediiia.ru"
USERINFO = "https://auth.mediiia.ru/connect/userinfo"
PROJECTS = API + "/geograffee/api/project"
POSTS = API + "/longreads/api/post"
UUID = re.compile(r"[0-9a-f]{32}|[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", re.I)


class SiteError(RuntimeError):
    """A request could not be completed or the site returned unexpected data."""


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Each operation uses a fixed host. Never forward the bearer on a redirect.
        return None


def _id(value, field):
    if not isinstance(value, str) or not UUID.fullmatch(value):
        raise SiteError(f"Некорректный идентификатор {field}.")
    return value.replace("-", "").lower()


def _new_id(response, entity):
    value = response.strip()
    if value.startswith('"'):
        try:
            value = json.loads(value)
        except ValueError:
            value = None
    try:
        return _id(value, entity)
    except SiteError:
        raise SiteError(f"Сайт принял запрос, но идентификатор {entity} не распознан. "
                        "Перед повтором проверьте сохранённые данные.") from None


def _account_matches(project, account):
    for role, field in (("author", "authorId"), ("creator", "creatorId")):
        entity_id = project.get(field)
        if not entity_id:
            continue
        detail = project.get(role)
        if isinstance(detail, dict) and detail.get("accountId"):
            # Some contexts have separate designer and account identifiers.
            if detail.get("designerId") and _id(detail["designerId"], role) != _id(entity_id, field):
                continue
            candidate = detail["accountId"]
        else:
            candidate = entity_id
        if _id(candidate, field) == account:
            return True
    return False


class Site:
    def __init__(self, token: str | None = None):
        if token is not None and (not isinstance(token, str) or not token.isascii()
                                  or any(ord(char) <= 32 or ord(char) == 127 for char in token)):
            raise SiteError("Для авторизации требуется значение Bearer-токена.")
        self._token = token or None
        self._opener = build_opener(_NoRedirect())

    def _request(self, url, payload=None):
        headers = {"Accept": "application/json, text/plain"}
        if self._token:
            headers["Authorization"] = "Bearer " + self._token
        data = None
        if payload is not None:
            data = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
            headers["Content-Type"] = "application/json; charset=utf-8"
        request = Request(url, data=data, headers=headers)
        uncertain = " Перед повтором записи проверьте состояние проекта." if data is not None else ""
        try:
            with self._opener.open(request, timeout=30) as response:
                return response.read().decode("utf-8-sig")
        except HTTPError as exc:
            exc.close()
            raise SiteError(f"DEZIIIGN вернул HTTP {exc.code}." + uncertain) from None
        except (OSError, URLError, HTTPException, UnicodeError):
            raise SiteError("Не удалось получить ответ DEZIIIGN." + uncertain) from None

    def _json(self, url, kind):
        raw = self._request(url)
        try:
            result = json.loads(raw)
        except ValueError:
            raise SiteError("DEZIIIGN вернул некорректный JSON.") from None
        if not isinstance(result, kind):
            raise SiteError("Неожиданная структура ответа DEZIIIGN.")
        return result

    def _account_id(self):
        if not self._token:
            raise SiteError("Для записи необходим пользовательский Bearer-токен DEZIIIGN.")
        return _id(self._json(USERINFO, dict).get("account_id"), "account_id")

    def project(self, project_id: str) -> dict:
        key = _id(project_id, "projectId")
        result = self._json(PROJECTS + "/Get?" + urlencode({"idProject": key}), dict)
        if _id(result.get("projectId"), "projectId") != key:
            raise SiteError("Полученная карточка относится к другому проекту.")
        return result

    def blocks(self, project: dict) -> list[dict]:
        longread_id = _id(project.get("longreadId"), "longreadId")
        query = urlencode({"idUser": _id(project.get("authorId"), "authorId"), "idLongread": longread_id})
        result = self._json(POSTS + "/GetMany?" + query, list)
        for block in result:
            if not isinstance(block, dict) or type(block.get("position")) is not int:
                raise SiteError("Сайт вернул блок без позиции.")
            if _id(block.get("longreadId"), "longreadId") != longread_id:
                raise SiteError("Сайт вернул блок из другого лонгрида.")
        return sorted(result, key=lambda block: block["position"])

    @staticmethod
    def _check_draft(project, account):
        if type(project.get("status")) is not int or project["status"] != 0:
            raise SiteError("Изменять можно только проект со статусом черновика.")
        if not _account_matches(project, account):
            raise SiteError("Учётная запись не является автором или создателем черновика.")
        return project

    def write_target(self, project: dict) -> dict:
        account = self._account_id()
        current = self.project(project.get("projectId"))
        return self._check_draft(current, account)

    def create_draft(self, title: str) -> dict:
        if not isinstance(title, str) or not title.strip():
            raise SiteError("Введите название черновика.")
        account = self._account_id()
        payload = {"authorId": account, "seasonId": "", "competitionId": None, "status": 0,
                   "title": [{"lang": "En", "name": ""}, {"lang": "Ru", "name": title}], "tagsID": []}
        project_id = _new_id(self._request(PROJECTS + "/Add", payload), "projectId")
        try:
            return self._check_draft(self.project(project_id), account)
        except SiteError as exc:
            raise SiteError(f"Сайт вернул projectId {project_id}. Проверьте этот проект перед повтором. {exc}") from None

    def set_cover(self, project: dict, file_id: str) -> None:
        key = _id(file_id, "fileId")
        current = self.write_target(project)
        self._request(API + "/geograffee/api/UploadFiles/Upload", {
            "fileId": key, "profileId": current["projectId"],
            "service": "geography", "entityType": "projectimage",
        })

    @staticmethod
    def _block_payload(project, block):
        longread_id = _id(project.get("longreadId"), "longreadId")
        if "longreadId" in block and _id(block["longreadId"], "longreadId") != longread_id:
            raise SiteError("Блок относится к другому лонгриду.")
        return {**block, "longreadId": longread_id, "userId": _id(project.get("authorId"), "authorId")}

    @staticmethod
    def _check_order(blocks, expected_order):
        if expected_order is not None:
            actual = [(block["postId"], block["position"]) for block in blocks]
            if actual != expected_order:
                raise SiteError("Состав или порядок блоков изменился. Перечитайте черновик.")

    @staticmethod
    def _current_block(blocks, post_id):
        key = _id(post_id, "postId")
        for block in blocks:
            if _id(block.get("postId"), "postId") == key:
                return block
        raise SiteError("Блок отсутствует в выбранном черновике.")

    def add(self, project: dict, block: dict, *, expected_order: list[tuple[str, int]] | None = None) -> str:
        if block.get("postId", "string") != "string":
            raise SiteError("Для нового блока postId назначает сайт.")
        current = self.write_target(project)
        payload = self._block_payload(current, {**block, "postId": "string"})
        if expected_order is not None:
            self._check_order(self.blocks(current), expected_order)
        return _new_id(self._request(POSTS + "/Add", payload), "postId")

    def update(self, project: dict, block: dict, *, expected: dict | None = None) -> None:
        current = self.write_target(project)
        existing = self._current_block(self.blocks(current), block.get("postId"))
        if expected is not None and existing != expected:
            raise SiteError("Содержимое блока изменилось. Перечитайте черновик.")
        payload = self._block_payload(current, {**existing, **block, "postId": existing["postId"]})
        self._request(POSTS + "/Update", payload)

    def move(self, project: dict, post_id: str, delta: int,
             *, expected_order: list[tuple[str, int]] | None = None) -> None:
        if type(delta) is not int:
            raise SiteError("Смещение блока должно быть целым числом.")
        current = self.write_target(project)
        blocks = self.blocks(current)
        self._check_order(blocks, expected_order)
        block = self._current_block(blocks, post_id)
        if delta:
            self._request(POSTS + "/IncrementPosition", {"postId": block["postId"], "newPosition": delta})
