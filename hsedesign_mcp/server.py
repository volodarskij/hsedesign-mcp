"""Portfolio operations exposed over local MCP stdio."""
import hashlib
import json
import os
import re
import sqlite3
from contextlib import closing, contextmanager
from importlib.resources import files
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import urlsplit

from mcp.server.fastmcp import FastMCP, Image
from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field

from .assembly import assemble
from .credentials import access_token
from . import discovery
from .site import Site
from .upload import upload_image_file


BROWSER_MODE = os.environ.get("HSEDESIGN_BROWSER_MODE") == "1"
mcp = FastMCP("HSE Design Portfolio", instructions=(
    "Для поиска и композиции используй каталог и visual_guide. Для своих черновиков, загрузки "
    "изображений и сохранения правок работай через интерфейс deziiign.com инструментами "
    "hsedesign-browser. Если вход истёк, попроси пользователя снова войти через ВШЭ в открытом окне DEZIIIGN. "
    "Проверяй изменения в превью."
    if BROWSER_MODE else
    "Для сборки портфолио прочитай visual_guide и изучи материал автора. Используй ссылку на его "
    "черновик или create_draft для нового проекта. upload_image принимает путь относительно папки "
    "материалов. Передай результат в media блока. Вызови compose_chapter сначала для плана, "
    "затем с apply=true и revision из плана для сохранения согласованных правок. Проверь verified, "
    "pending_media и превью. После прерывания перечитай проект и получи свежий план."
))
READ = ToolAnnotations(readOnlyHint=True)
WRITE = ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False)
EDIT = ToolAnnotations(readOnlyHint=False, destructiveHint=True, idempotentHint=False)
ID = r"[0-9a-fA-F]{32}"
PORTFOLIO_HOSTS = {"deziiign.com", "www.deziiign.com", "hsedesign.ru", "www.hsedesign.ru"}


class Media(BaseModel):
    model_config = ConfigDict(extra="forbid")
    file_id: str = Field(pattern=r"^[a-fA-F0-9]{32}$")
    mime: Literal["image/jpeg", "image/png", "image/gif"]
    verified_complete: Literal[True]


class Block(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: str = Field(min_length=1, description="Стабильный ключ, для правки готового блока возьмите key из inspect_project.")
    style: Literal["normal", "medium", "colored", "image"]
    text: str | None = Field(default=None, description="Текст, допустимы ссылки и переносы, как в гайде.")
    caption: str | None = None
    background: str | None = Field(default=None, description="Цвет фона, например #bfd8cc.")
    media: Media | None = Field(default=None, description="Результат upload_image, при редактировании можно опустить.")
    anchor: str | None = None


def project_id(ref: str) -> str:
    ref = ref.strip()
    if re.fullmatch(ID, ref):
        return ref.lower()
    parsed = urlsplit(ref)
    if parsed.scheme == "https" and parsed.netloc.lower() in PORTFOLIO_HOSTS:
        match = re.fullmatch(r"/(?:project|edit|preview)/(?:[^/]+-)?(" + ID + r")/?", parsed.path, re.I)
        if match:
            return match.group(1).lower()
    raise ValueError("Нужна ссылка project/edit/preview HSE Design или DEZIIIGN либо 32-значный ID проекта или главы.")


def _site():
    return Site(None if BROWSER_MODE else access_token())


def _state():
    return Path(os.getenv("XDG_STATE_HOME") or Path.home() / ".local/state") / "hsedesign-mcp"


@contextmanager
def _write_lock(key):
    directory = _state()
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    with closing(sqlite3.connect(directory / (key + ".lock.db"), timeout=90)) as db:
        db.execute("BEGIN IMMEDIATE")
        yield


def _card(project):
    key = project["projectId"]
    cover = [project.get("titleImageContainerId"),
             [(v.get("fileId"), v.get("url")) for v in project.get("titleImages") or []]]
    cover_revision = hashlib.sha256(json.dumps(cover, sort_keys=True).encode()).hexdigest()
    return {"project_id": key, "title": discovery.localized_title(project.get("title")), "status": project.get("status"),
            "tags": [{"tag_id": tag.get("tagId"), "title": discovery.localized_title(tag.get("title"))} for tag in project.get("tags") or []],
            "cover_revision": cover_revision,
            "cover_container": project.get("titleImageContainerId"), "preview_url": f"https://deziiign.com/preview/{key}",
            "edit_url": f"https://deziiign.com/edit/{key}"}


@mcp.resource("hsedesign://guide/visual")
@mcp.tool(annotations=READ)
def visual_guide() -> str:
    """Прочитать руководство по визуальным приёмам HSE Design с примерами и проверкой превью."""
    return files("hsedesign_mcp").joinpath("visual-guide.md").read_text(encoding="utf-8")


@mcp.tool(annotations=READ)
def visual_example(example: Literal["care-opener", "care-cover", "signals-diagram"]) -> Image:
    """Посмотреть иллюстрацию из руководства: заставку-диптих, обложку главы или четырёхколоночную схему."""
    asset = files("hsedesign_mcp").joinpath("assets", f"preview-{example}.jpg")
    return Image(data=asset.read_bytes(), format="jpeg")


def _display_block(block):
    info = {x["name"]: x.get("value") for x in block.get("additionalInfo") or [] if isinstance(x, dict) and "name" in x}
    attachments = []
    for attachment in block.get("attachments") or []:
        variants = attachment.get("files") or []
        original = next((v for v in variants if v.get("size") == "original"), None)
        if original is None:
            original = next(iter(variants), {})
        path = original.get("url") or ""
        attachments.append({"caption": attachment.get("text"), "ready": bool(variants),
                            "url": "https://files.mediiia.ru/" + path.lstrip("/") if path and not urlsplit(path).scheme else path,
                            "dimensions": attachment.get("originalImageInfo")})
    return {"key": info.get("viBlockKey") or "post-" + block["postId"], "position": block["position"],
            "style": block.get("style"), "text": block.get("text"), "caption": block.get("caption"),
            "background": block.get("color"), "attachments": attachments}


@mcp.tool(annotations=READ)
def search_projects(query: str, page: int = 1, limit: int = 10) -> dict[str, object]:
    """Найти референсы по словам в названии. Результаты содержат ссылки и доступные идентификаторы тегов."""
    return discovery.search_projects(query, page, limit)


@mcp.tool(annotations=READ)
def search_tags(query: str, limit: int = 10) -> dict[str, object]:
    """Найти каталожный тег по названию и получить tag_id для projects_by_tag."""
    return discovery.search_tags(query, limit)


@mcp.tool(annotations=READ)
def projects_by_tag(tag_id: str, page: int = 1, limit: int = 10) -> dict[str, object]:
    """Подобрать опубликованные портфолио по tag_id из карточки проекта или результатов поиска."""
    return discovery.projects_by_tag(tag_id, page, limit)


@mcp.tool(annotations=READ)
def list_my_projects(status: Literal[0, 1] = 0, page: int = 1, limit: int = 10) -> dict[str, object]:
    """Найти свои черновики (0) или опубликованные проекты (1) через текущую учётную запись."""
    return discovery.list_my_projects(_site(), status, page, limit)


@mcp.tool(annotations=READ, description=(
    "Прочитать карточку и блоки публичного портфолио. Свои черновики открывай через hsedesign-browser."
    if BROWSER_MODE else None
))
def inspect_project(project: str, offset: Annotated[int, Field(ge=0)] = 0,
                    limit: Annotated[int, Field(ge=1, le=100)] = 20) -> dict[str, object]:
    """Открыть публичное портфолио или свой черновик. Вернуть карточку и страницу блоков с ключами для правки."""
    site = _site()
    target = site.project(project_id(project))
    blocks = site.blocks(target)
    end = offset + limit
    return {**_card(target), "total_blocks": len(blocks), "next_offset": end if end < len(blocks) else None,
            "blocks": [_display_block(b) for b in blocks[offset:end]]}


@mcp.tool(annotations=WRITE)
def create_draft(title: Annotated[str, Field(min_length=1)]) -> dict[str, object]:
    """Создать новый отдельный проект-черновик в своём аккаунте. При потере ответа проверить портфолио до повтора."""
    return _card(_site().create_draft(title))


@mcp.tool(annotations=WRITE)
def upload_image(project: str, path: str) -> Media:
    """Загрузить JPEG, PNG или GIF из HSEDESIGN_MEDIA_ROOT для своего черновика. Результат передать в media блока."""
    root = os.environ.get("HSEDESIGN_MEDIA_ROOT")
    if not root:
        raise ValueError("Задайте HSEDESIGN_MEDIA_ROOT при подключении сервера.")
    site = _site()
    site.write_target(site.project(project_id(project)))
    return Media(**upload_image_file(Path(root), path, _state() / "uploads.sqlite"))


@mcp.tool(annotations=EDIT)
def compose_chapter(project: str, blocks: list[Block], apply: bool = False, revision: str | None = None) -> dict[str, object]:
    """Спланировать или сохранить последовательность блоков одной главы. Перед записью передай те же blocks и revision плана."""
    key = project_id(project)
    site = _site()
    spec = [item.model_dump(exclude_none=True) for item in blocks]
    with _write_lock(key):
        plan = assemble(site, key, spec)
        signature = json.dumps([key, plan["revision"], spec], ensure_ascii=False, sort_keys=True).encode()
        stamp = hashlib.sha256(signature).hexdigest()
        if not apply:
            return {**plan, "revision": stamp}
        if revision != stamp:
            raise ValueError("План изменился. Вызовите compose_chapter с apply=false и проверьте актуальные изменения.")
        return assemble(site, key, spec, apply=True, expected_revision=plan["revision"])


@mcp.tool(annotations=EDIT)
def set_cover(project: str, media: Media, cover_revision: str) -> dict[str, object]:
    """Установить загруженную обложку черновика. Возьми cover_revision из create_draft или inspect_project."""
    key = project_id(project)
    site = _site()
    with _write_lock(key):
        target = site.write_target(site.project(key))
        current = target.get("titleImageContainerId")
        if _card(target)["cover_revision"] != cover_revision:
            raise ValueError("Обложка изменилась. Перечитайте карточку проекта.")
        def has_original(card):
            return any(item.get("size") == "original" and (
                item.get("originalFileId") == media.file_id or
                item.get("fileId") in {media.file_id, media.file_id + "_orig"})
                for item in card.get("titleImages") or [])
        if not has_original(target):
            site.set_cover(target, media.file_id)
            target = site.project(key)
        return {**_card(target), "verified": has_original(target),
                "container_changed": target.get("titleImageContainerId") != current}


def main():
    if BROWSER_MODE:
        for name in ("list_my_projects", "create_draft", "upload_image", "compose_chapter", "set_cover"):
            mcp.remove_tool(name)
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
