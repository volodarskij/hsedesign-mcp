"""Local credential storage and optional OAuth device login for a registered client."""
import argparse
import getpass
import json
import os
import sqlite3
import tempfile
import time
from contextlib import closing, contextmanager
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, build_opener

from .site import _NoRedirect

ISSUER = "https://auth.mediiia.ru"


def token_path():
    return Path.home() / ".config" / "hsedesign-mcp" / "token"


def _store(value):
    path = token_path()
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as f:
        f.write(value if isinstance(value, str) else json.dumps(value))
    os.replace(f.name, path)


@contextmanager
def _credential_lock():
    directory = token_path().parent
    directory.mkdir(exist_ok=True, parents=True, mode=0o700)
    with closing(sqlite3.connect(directory / "auth.lock.db", timeout=60)) as db:
        db.execute("BEGIN IMMEDIATE")
        yield


def _read():
    path = token_path()
    if os.name == "posix" and path.stat().st_mode & 0o077:
        raise ValueError("Закройте доступ других пользователей к файлу токена (chmod 600).")
    value = path.read_text(encoding="utf-8").strip()
    return json.loads(value) if value.startswith("{") else value


def _oauth(endpoint, fields):
    request = Request(ISSUER + "/connect/" + endpoint, data=urlencode(fields).encode())
    try:
        response = build_opener(_NoRedirect()).open(request, timeout=30)
    except HTTPError as error:
        if error.code not in (400, 401, 403):
            error.close()
            raise RuntimeError(f"Сервис входа вернул HTTP {error.code}.") from None
        response = error
    with response:
        result = json.load(response)
    if not isinstance(result, dict):
        raise RuntimeError("Неожиданный ответ сервиса входа.")
    return result


def _record(reply, client, prior_refresh=None):
    if not reply.get("access_token"):
        raise ValueError("Сервис не выдал access token. Проверьте разрешения OAuth-клиента и выполните вход снова.")
    return {"access_token": reply["access_token"], "client_id": client,
            "expires_at": time.time() + int(reply.get("expires_in", 3600)),
            "refresh_token": reply.get("refresh_token") or prior_refresh}


def access_token():
    token = os.environ.get("HSEDESIGN_TOKEN")
    if token or not token_path().exists():
        return token or None
    value = _read()
    if isinstance(value, str):
        return value or None
    if value["expires_at"] > time.time() + 30:
        return value["access_token"]
    # Refresh tokens may rotate. Serialize refresh across concurrent MCP clients.
    with _credential_lock():
        value = _read()
        if isinstance(value, str):
            return value or None
        if value["expires_at"] <= time.time() + 30:
            if not value.get("refresh_token"):
                raise ValueError("Сессия истекла. Повторите вход через hsedesign-auth.")
            client = value["client_id"]
            reply = _oauth("token", {"grant_type":"refresh_token", "client_id":client,
                                     "refresh_token":value["refresh_token"]})
            value = _record(reply, client, value["refresh_token"])
            _store(value)
        return value["access_token"]


def device_login(client, scope):
    fields = {"client_id": client}
    if scope:
        fields["scope"] = scope
    result = _oauth("deviceauthorization", fields)
    url = result.get("verification_uri")
    if not isinstance(url, str) or urlsplit(url).scheme != "https" or not result.get("user_code") or not result.get("device_code"):
        raise ValueError("Провайдер не начал вход. Проверьте client_id, разрешённый device flow и scope.")
    deadline = time.monotonic() + int(result["expires_in"])
    interval = max(1, int(result.get("interval", 5)))
    print(f"Откройте {url} и введите одноразовый код {result['user_code']}.", flush=True)
    while time.monotonic() + interval < deadline:
        time.sleep(interval)
        reply = _oauth("token", {"grant_type": "urn:ietf:params:oauth:grant-type:device_code",
                                 "client_id": client, "device_code": result["device_code"]})
        if reply.get("error") == "authorization_pending":
            continue
        if reply.get("error") == "slow_down":
            interval += 5
            continue
        record = _record(reply, client)
        with _credential_lock():
            _store(record)
        return
    raise ValueError("Срок действия кода истёк. Начните вход заново.")


def main():
    parser = argparse.ArgumentParser(description="Вход в HSE Design для локального MCP")
    parser.add_argument("--client-id", help="Собственный public OAuth client с разрешённым device flow")
    parser.add_argument("--scope", help="Разрешённые для вашего OAuth-клиента scope через пробел")
    args = parser.parse_args()
    try:
        if args.client_id:
            device_login(args.client_id, args.scope)
        else:
            if args.scope:
                parser.error("--scope используется вместе с --client-id")
            token = getpass.getpass("Вставьте свой действующий access token DEZIIIGN (ввод скрыт): ").strip()
            if not token or not token.isascii() or any(ord(c) <= 32 or ord(c) == 127 for c in token):
                raise ValueError("Требуется одно значение access token без префикса Bearer.")
            with _credential_lock():
                _store(token)
    except (ValueError, OSError, RuntimeError) as exc:
        raise SystemExit(str(exc)) from None
    print("Вход сохранён. MCP прочитает токен при следующем запросе.")
