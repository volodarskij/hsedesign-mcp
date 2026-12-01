"""TUS upload sessions for local portfolio images, keyed by the exact bytes sent."""
import base64
import hashlib
import re
import sqlite3
from contextlib import closing
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urljoin
from urllib.request import HTTPRedirectHandler, Request, build_opener

UPLOADER = "https://uploader.mediiia.ru/upload/"
CHUNK_SIZE = 4 * 1024 * 1024
MAX_BYTES = 64 * 1024 * 1024
SIGNATURES = {
    b"\x89PNG\r\n\x1a\n": "image/png",
    b"\xff\xd8\xff": "image/jpeg",
    b"GIF87a": "image/gif",
    b"GIF89a": "image/gif",
}


def read_image(root: Path, name: str):
    root = root.resolve(strict=True)
    file = (root / name).resolve()
    if not file.is_relative_to(root) or not file.is_file():
        raise ValueError("Укажите файл изображения внутри HSEDESIGN_MEDIA_ROOT.")
    with file.open("rb") as source:
        data = source.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("Размер изображения для этого MCP ограничен 64 МиБ.")
    for signature, mime in SIGNATURES.items():
        if data.startswith(signature):
            return file.name, mime, data
    raise ValueError("Поддерживаются изображения PNG, JPEG и GIF.")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _request(method, url, headers, data=None):
    request = Request(url, method=method, headers={"Tus-Resumable": "1.0.0", **headers}, data=data)
    with build_opener(NoRedirect()).open(request, timeout=65) as response:
        return response.headers


def _offset(url, size):
    status = _request("HEAD", url, {})
    offset = int(status["Upload-Offset"])
    if int(status["Upload-Length"]) != size or not 0 <= offset <= size:
        raise RuntimeError("Размер TUS-сессии расходится с локальным файлом.")
    return offset


def _start(filename, mime, size):
    fields = {"type": mime, "contentType": mime, "name": filename, "filetype": mime, "filename": filename}
    metadata = ",".join(f"{k} {base64.b64encode(v.encode()).decode()}" for k, v in fields.items())
    headers = _request("POST", UPLOADER, {"Upload-Length": str(size), "Upload-Metadata": metadata}, b"")
    location = headers.get("Location")
    if not location:
        raise RuntimeError("TUS не вернул адрес загрузки.")
    url = urljoin(UPLOADER, location)
    if not re.fullmatch(re.escape(UPLOADER) + r"[0-9a-fA-F]{32}", url):
        raise RuntimeError("TUS вернул неожиданный адрес загрузки.")
    return url


def upload_image_file(root: Path, name: str, state: Path):
    filename, mime, data = read_image(root, name)
    size = len(data)
    digest = hashlib.sha256(data).hexdigest()
    state.parent.mkdir(exist_ok=True, parents=True, mode=0o700)
    with closing(sqlite3.connect(state, timeout=120)) as db:
        db.execute("CREATE TABLE IF NOT EXISTS uploads (digest TEXT PRIMARY KEY, url TEXT, complete INTEGER)")
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT url, complete FROM uploads WHERE digest=?", (digest,)).fetchone()
        if row is None:
            url = _start(filename, mime, size)
            db.execute("INSERT INTO uploads VALUES (?, ?, 0)", (digest, url))
            db.commit()  # Persist the session before the first PATCH.
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT url, complete FROM uploads WHERE digest=?", (digest,)).fetchone()
        url, complete = row
        if not complete:
            try:
                offset = _offset(url, size)
            except HTTPError as exc:
                if exc.code in (404, 410):
                    db.execute("DELETE FROM uploads WHERE digest=?", (digest,))
                    db.commit()
                    raise RuntimeError("Срок TUS-сессии истёк. Повторите загрузку для новой сессии.") from exc
                raise
            stalls = 0
            while offset < size:
                chunk = data[offset:offset + CHUNK_SIZE]
                try:
                    result = _request("PATCH", url, {"Upload-Offset": str(offset),
                                      "Content-Type": "application/offset+octet-stream"}, chunk)
                    advanced = int(result["Upload-Offset"])
                except OSError:
                    advanced = _offset(url, size)
                if not offset <= advanced <= offset + len(chunk):
                    raise RuntimeError("Некорректное смещение после загрузки.")
                stalls = stalls + 1 if offset == advanced else 0
                if stalls >= 3:
                    raise RuntimeError("TUS-загрузка прервалась. При повторе она продолжится с сохранённого места.")
                offset = advanced
            if _offset(url, size) != size:
                raise RuntimeError("TUS не подтвердил завершение загрузки.")
            db.execute("UPDATE uploads SET complete=1 WHERE digest=?", (digest,))
        db.commit()
    return {"file_id": url.rsplit("/", 1)[-1], "mime": mime, "verified_complete": True}
