"""Paginated project discovery on DEZIIIGN."""

from urllib.parse import urlencode

from .site import API, PROJECTS, Site, SiteError, _account_matches, _id


def _pagination(page, limit):
    if type(page) is not int or page < 1:
        raise SiteError("Номер страницы должен быть положительным целым числом.")
    if type(limit) is not int or not 1 <= limit <= 35:
        raise SiteError("Количество проектов на странице должно быть от 1 до 35.")
    return {"page": page, "limit": limit}


def _titles(value):
    if isinstance(value, str):
        return [value] if value.strip() else []
    if not isinstance(value, list):
        return []
    variants = [v for v in value if isinstance(v, dict) and isinstance(v.get("name"), str) and v["name"].strip()]
    variants.sort(key=lambda v: str(v.get("lang", "")).lower() != "ru")
    return [variant["name"] for variant in variants]


def localized_title(value):
    names = _titles(value)
    return names[0] if names else ""


def _results(site, endpoint, params, *, account=None, tag=None):
    response = site._json(PROJECTS + endpoint + "?" + urlencode(params), dict)
    paging = response.get("paging")
    rows = response.get("data")
    if not isinstance(paging, dict) or not isinstance(rows, list) or len(rows) > params["limit"]:
        raise SiteError("Неожиданная структура страницы каталога DEZIIIGN.")
    public_paging = {}
    for key in ("page", "pages", "count", "limit", "offset"):
        value = paging.get(key)
        if type(value) is not int or value < 0:
            raise SiteError("Сайт вернул некорректные данные о страницах каталога.")
        public_paging[key] = value
    projects = []
    status = params["projectStatus"]
    for row in rows:
        if not isinstance(row, dict) or type(row.get("status")) is not int or row["status"] != status:
            raise SiteError("Статус карточки не соответствует запросу.")
        if account and not _account_matches({"authorId": row.get("authorId"), "author": row.get("author")}, account):
            raise SiteError("В результате поиска есть проект другого автора.")
        if tag and tag not in (row.get("tagsID") or []):
            raise SiteError("В результате поиска есть проект без указанного тега.")
        project_id = _id(row.get("projectId"), "projectId")
        section = "edit" if status == 0 else "project"
        tag_names = {_id(tag_id, "tagId"): "" for tag_id in row.get("tagsID") or []}
        for item in row.get("tags") or []:
            if isinstance(item, dict) and item.get("tagId"):
                tag_names[_id(item["tagId"], "tagId")] = localized_title(item.get("title"))
        tags = [{"tag_id": key, "title": name} for key, name in tag_names.items()]
        projects.append({"project_id": project_id, "title": localized_title(row.get("title")), "status": status,
                         "url": f"https://deziiign.com/{section}/{project_id}", "tags": tags})
    return {"projects": projects, "paging": public_paging}


def search_projects(query: str, page: int = 1, limit: int = 10) -> dict:
    """Search published project titles, without authentication."""
    paging = _pagination(page, limit)
    if not isinstance(query, str) or not query.strip():
        raise SiteError("Введите название или часть названия проекта.")
    return _results(Site(None), "/AutoCompletePaging", {**paging, "key": query.strip(), "projectStatus": 1})


def search_tags(query: str, limit: int = 10) -> dict:
    """Find project tags by a substring in any of their names."""
    _pagination(1, limit)
    if not isinstance(query, str) or not query.strip():
        raise SiteError("Введите название или часть названия тега.")
    query = query.strip()
    params = {"search": query, "lang": "ru", "status": 0, "isHeaderIgnored": "true"}
    roots = Site(None)._json(API + "/tags/api/tags/GetTagsTree?" + urlencode(params), list)
    pending = list(reversed(roots))
    matches = {}
    needle = query.casefold()
    while pending and len(matches) < limit:
        item = pending.pop()
        if not isinstance(item, dict):
            raise SiteError("Неожиданная структура дерева тегов DEZIIIGN.")
        pending.extend(reversed(item.get("additionalTags") or []))
        if "project_geograffee" not in (item.get("entityTypes") or []):
            continue
        names = _titles(item.get("name")) + _titles(item.get("title"))
        if any(needle in name.casefold() for name in names):
            tag_id = _id(item.get("tagId"), "tagId")
            matches[tag_id] = names[0]
    return {"tags": [{"tag_id": key, "title": name} for key, name in matches.items()]}


def _list_params(status, page, limit):
    return {**_pagination(page, limit), "projectStatus": status, "projectFilter": 1,
            "isContextIgnored": "true", "onlyAuthors": "false"}


def projects_by_tag(tag_id: str, page: int = 1, limit: int = 10) -> dict:
    """List published projects with a given catalogue tag."""
    tag = _id(tag_id, "tagId")
    params = {**_list_params(1, page, limit), "tagIds": tag}
    return _results(Site(None), "/GetList", params, tag=tag)


def list_my_projects(site: Site, status: int = 0, page: int = 1, limit: int = 10) -> dict:
    """List one's own drafts (0) or published projects (1)."""
    if type(status) is not int or status not in (0, 1):
        raise SiteError("Выберите статус 0 для черновиков или 1 для опубликованных проектов.")
    params = _list_params(status, page, limit)
    account = site._account_id()
    return _results(site, "/GetList", {**params, "authorIds": account}, account=account)
