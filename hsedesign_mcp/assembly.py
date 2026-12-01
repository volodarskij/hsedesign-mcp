"""Plan, apply and read back keyed native blocks of a portfolio draft."""

import hashlib
import json
import re
from copy import deepcopy


_KEY = "viBlockKey"
_SOURCE = "hseMcpSourceFileId"
_FILE_ID = re.compile(r"[0-9a-fA-F]{32}")
_FIELDS = {"key", "style", "text", "caption", "background", "anchor", "media"}


def _specs(blocks):
    if not isinstance(blocks, list):
        raise ValueError("blocks must be a list")
    result = {}
    for spec in blocks:
        if not isinstance(spec, dict) or spec.keys() - _FIELDS:
            raise ValueError("Unknown or invalid block fields")
        key = spec.get("key")
        if not isinstance(key, str) or not key.strip() or key in result:
            raise ValueError("Each block needs a unique, nonempty key")
        style = spec.get("style")
        if style not in ("normal", "medium", "colored", "image"):
            raise ValueError(f"Unsupported style for {key}")
        for field in ("text", "caption", "background", "anchor"):
            if field in spec and not isinstance(spec[field], str):
                raise ValueError(f"{key}.{field} must be text")
        if "media" in spec:
            m = spec["media"]
            if (style not in ("normal", "image") or not isinstance(m, dict)
                or m.get("verified_complete") is not True or not isinstance(m.get("file_id"), str)
                or not _FILE_ID.fullmatch(m["file_id"]) or not isinstance(m.get("mime"), str)
                or not re.fullmatch(r"image/[a-zA-Z0-9.+-]+", m["mime"])):
                raise ValueError(f"{key} needs a completed image upload with file_id and mime")
        result[key] = spec
    return result


def _info(block, name):
    values = [item.get("value") for item in block.get("additionalInfo") or [] if item["name"] == name]
    if len(values) > 1:
        raise ValueError(f"Duplicate {name} on a server block")
    return values[0] if values else None


def _put(block, name, value):
    items = block.get("additionalInfo") or []
    for item in items:
        if item["name"] == name:
            item["value"] = value
            return
    block["additionalInfo"] = [*items, {"name": name, "value": value}]


def _snapshot(site, project):
    posts = sorted(site.blocks(project), key=lambda p: p["position"])
    positions = [p["position"] for p in posts]
    if any(type(n) is not int for n in positions) or len(positions) != len(set(positions)):
        raise ValueError("Ambiguous native block positions")
    return posts


def _revision(project, posts):
    identity = [project.get(k) for k in ("projectId", "longreadId", "authorId", "status")]
    data = json.dumps([identity, posts], sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(data.encode()).hexdigest()


def _layout(posts, specs):
    # Positive identification is required even when two native blocks have identical text.
    owned = {}
    order = []
    seen_ids = set()
    for p in posts:
        post_id = p["postId"]
        if post_id in seen_ids or not isinstance(post_id, str) or not post_id:
            raise ValueError("Invalid or duplicate native postId")
        seen_ids.add(post_id)
        key = _info(p, _KEY)
        address = "post-" + post_id
        if address in specs and key not in (None, "", address):
            raise ValueError(f"{address} is already assigned to another key")
        if not key and address in specs:
            key = address
        if key in specs:
            if key in owned:
                raise ValueError(f"Duplicate server key {key}")
            owned[key] = p
            order.append(("key", key))
        else:
            order.append(("post", post_id))
    for key in specs:
        if key.startswith("post-") and _FILE_ID.fullmatch(key[5:]):
            if key not in owned or owned[key]["postId"] != key[5:]:
                raise ValueError(f"Addressed native block {key} is missing or has changed key")
    return owned, order


def _media_state(post, media):
    """Variants can have independent UUIDs. Only a source or original ID proves identity."""
    fid = media["file_id"].lower()
    attachments = post.get("attachments") or []
    first = attachments[0] if attachments else {}
    variants = [f for f in first.get("files") or [] if not f.get("isDeleted")]
    ready = [f for f in variants if f.get("fileId") and not f.get("inProgress")]
    if not first.get("isDeleted") and any(
        str(f.get("originalFileId") or "").lower() == fid
        or str(f.get("fileId") or "").lower() in (fid, fid + "_orig") for f in ready
    ):
        return "verified"
    sent = (first.get("file") or {}).get("fileId", "")
    if _info(post, _SOURCE) == fid or str(sent).lower() == fid:
        if not ready and not first.get("isDeleted"):
            return "pending"
        return "unverified"
    return "replace"


def _attachment(media, caption):
    return {
        "text": caption, "description": caption, "isDeleted": False, "postAttachmentId": "",
        "referenceId": "", "type": 0,
        "file": {"fileId": media["file_id"], "containerId": "string", "isNew": True,
                 "type": media["mime"], "url": "string", "size": "string", "localization": "Ru"},
    }


def _caption_position(post, style, caption):
    value = _info(post, "captionPosition")
    position = json.loads(value) if value else {}
    if not isinstance(position, dict):
        raise ValueError("Unexpected native captionPosition")
    previous = deepcopy(position)
    position.setdefault("top", {"visible": False, "text": ""})
    bottom = position.setdefault("bottom", {})
    bottom.update(visible=style == "image", text=caption if style == "image" else "")
    if position != previous:
        _put(post, "captionPosition", json.dumps(position, ensure_ascii=False, separators=(",", ":")))


def _payload(project, old, spec, position):
    style = spec["style"]
    if old is None:
        new = {"postId": "string", "userId": project["authorId"], "longreadId": project["longreadId"],
               "style": style, "position": position, "text": "", "title": "", "caption": "",
               "color": "#bfd8cc" if style == "colored" else "white", "anchorText": "",
               "localization": "Ru", "attachments": [], "additionalInfo": []}
        _put(new, "projectId", project["projectId"])
    else:
        new = deepcopy(old)
        if style != old.get("style"):
            new["style"] = style
            if "colored" in (style, old.get("style")):
                new["color"] = "#bfd8cc" if style == "colored" else "white"
    _put(new, _KEY, spec["key"])
    if "text" in spec:
        new["text"] = new["title"] = spec["text"]
    for source, field in (("caption", "caption"), ("background", "color"), ("anchor", "anchorText")):
        if source in spec:
            new[field] = spec[source]
    caption = new.get("caption") or ""
    attachments = new.get("attachments") or []
    if style == "image" and "media" not in spec and not attachments:
        raise ValueError(f"{spec['key']} requires an image attachment")
    state = None
    if "media" in spec:
        media = spec["media"]
        state = _media_state(new, media)
        if state == "replace":
            new["attachments"] = [_attachment(media, caption), *attachments[1:]]
            _put(new, _SOURCE, media["file_id"].lower())
    if new.get("attachments") and "caption" in spec:
        new["attachments"][0].update(text=caption, description=caption)
    if new.get("attachments") and ("media" in spec or "caption" in spec or
                                   (old is not None and style != old.get("style"))):
        _caption_position(new, style, caption)
    return new, state


def _excerpt_pair(before, after):
    # Show where a long paragraph first changes, including the end of long common prefixes.
    start = 0
    if isinstance(before, str) and isinstance(after, str):
        limit = min(len(before), len(after))
        first = next((i for i in range(limit) if before[i] != after[i]), limit)
        start = max(0, first - 35)

    def excerpt(text):
        if not isinstance(text, str) or len(text) <= 120:
            return text
        return ("…" if start else "") + text[start:start + 116] + ("…" if len(text) > start + 116 else "")

    return {"before": excerpt(before), "after": excerpt(after)}


def _source_id(post):
    first = next(iter(post.get("attachments") or []), {})
    sent = (first.get("file") or {}).get("fileId")
    if sent:
        return sent
    for variant in first.get("files") or []:
        if variant.get("originalFileId"):
            return variant["originalFileId"]
        name = variant.get("fileId") or ""
        if name.endswith("_orig"):
            return name.removesuffix("_orig")
    return _info(post, _SOURCE)


def _changes(old, new, media_state):
    before = old or {}
    delta = {}
    for name, field in (("style", "style"), ("text", "text"), ("caption", "caption"),
                        ("background", "color"), ("anchor", "anchorText"), ("title", "title")):
        prev, following = before.get(field), new.get(field)
        if prev == following or (old is None and not following) or (field == "title" and "text" in delta):
            continue
        delta[name] = _excerpt_pair(prev, following)
    if old is not None and _info(before, _KEY) != _info(new, _KEY):
        delta["key"] = _excerpt_pair(_info(before, _KEY), _info(new, _KEY))
    if media_state == "replace":
        delta["media"] = _excerpt_pair(_source_id(before), _source_id(new))
    elif "caption" not in delta and new.get("attachments"):
        prior = next(iter(before.get("attachments") or []), {})
        for field in ("text", "description"):
            following = new["attachments"][0].get(field)
            if following != prior.get(field):
                delta["attachment." + field] = _excerpt_pair(prior.get(field), following)
    if not delta and _info(before, "captionPosition") != _info(new, "captionPosition"):
        delta["captionPosition"] = _excerpt_pair(_info(before, "captionPosition"), _info(new, "captionPosition"))
    return delta


def _moves(order, target):
    # Only move requested blocks. A foreign block can arrive in its original slot
    # by shifting the requested block in front of it to the right.
    order = order.copy()
    index = 0
    while index < len(order):
        if order[index] == target[index]:
            index += 1
            continue
        if target[index][0] == "key":
            source = order.index(target[index])
            destination = index
        else:
            source = index
            destination = max(order.index(target[index]), target.index(order[index]))
        actor = order.pop(source)
        order.insert(destination, actor)
        yield actor[1], source, destination


def _plan(project, posts, specs):
    owned, order = _layout(posts, specs)
    operations = []
    media = {"pending_media": [], "unverified_media": []}
    end = posts[-1]["position"] + 1 if posts else 0
    for key, spec in specs.items():
        old = owned.get(key)
        payload, state = _payload(project, old, spec, end)
        if old is None:
            operations.append({"action": "add", "key": key, "changes": _changes(old, payload, state)})
            order.append(("key", key))
            end += 1
        elif payload != old:
            operations.append({"action": "update", "key": key, "changes": _changes(old, payload, state)})
        if state in ("pending", "unverified"):
            media[state + "_media"].append(key)
    wanted = iter(specs)
    target = [("key", next(wanted)) if kind == "key" else (kind, value) for kind, value in order]
    for key, source, dest in _moves(order, target):
        operations.append({"action": "move", "key": key, "from_index": source, "to_index": dest})
    return operations, target, media


def _unchanged_content(post):
    # Reordering updates positions. The renderer can add variants of an upload
    # while another block is saved. Its original and any ready variants must survive.
    content = {k: v for k, v in post.items() if k not in {"position", "positionOnPage", "page", "dateLastChange"}}
    ready = set()
    source = _info(post, _SOURCE)
    attachments = post.get("attachments") or []
    if source and attachments:
        first = dict(attachments[0])
        ready = {v["fileId"] for v in first.pop("files", []) or []
                 if v.get("fileId") and not v.get("isDeleted") and not v.get("inProgress")}
        first.pop("originalImageInfo", None)
        if (first.get("file") or {}).get("fileId") in (None, source):
            first.pop("file", None)
        content["attachments"] = [first, *attachments[1:]]
    return content, ready


def _check_preserved(before, after, changed_id):
    old = {p["postId"]: p for p in before if p["postId"] != changed_id}
    new = {p["postId"]: p for p in after if p["postId"] != changed_id}
    if old.keys() != new.keys():
        raise RuntimeError("Block identities changed during assembly; read a fresh plan")
    for key in old:
        if old[key] == new[key]:
            continue
        left, ready_before = _unchanged_content(old[key])
        right, ready_after = _unchanged_content(new[key])
        if left == right and ready_before <= ready_after:
            continue
        raise RuntimeError("Other blocks changed during assembly; read a fresh plan")


def _order_guard(posts):
    return [(p["postId"], p["position"]) for p in posts]


def assemble(site, project_id, blocks, apply=False, expected_revision=None):
    """Assemble in native slots, appending capacity for new keys. No blocks are removed."""
    if type(apply) is not bool:
        raise ValueError("apply must be a boolean")
    specs = _specs(blocks)
    project = site.project(project_id)
    posts = _snapshot(site, project)
    revision = _revision(project, posts)
    if apply and expected_revision != revision:
        raise ValueError("Missing or stale revision; read a fresh plan")
    operations, target, media = _plan(project, posts, specs)
    performed = []
    if apply:
        site.write_target(project)
        for op in operations:
            if op["action"] == "move":
                continue
            key = op["key"]
            owned, _ = _layout(posts, specs)
            old = owned.get(key)
            end = posts[-1]["position"] + 1 if posts else 0
            payload, _ = _payload(project, old, specs[key], end)
            if old is None:
                post_id = site.add(project, payload, expected_order=_order_guard(posts))
            else:
                post_id = old["postId"]
                patch = {name: value for name, value in payload.items() if old.get(name) != value}
                site.update(project, {**patch, "postId": post_id}, expected=old)
            latest = _snapshot(site, project)
            _check_preserved(posts, latest, post_id)
            owned, _ = _layout(latest, specs)
            saved = owned.get(key)
            if not saved or saved["postId"] != post_id or _payload(project, saved, specs[key], end)[0] != saved:
                raise RuntimeError(f"Readback failed for {key}; read a fresh plan")
            posts = latest
            performed.append(op)
        owned, order = _layout(posts, specs)
        if set(order) != set(target):
            raise RuntimeError("Block identities changed during assembly; read a fresh plan")
        for key, source, dest in _moves(order, target):
            delta = posts[dest]["position"] - posts[source]["position"]
            site.move(project, owned[key]["postId"], delta, expected_order=_order_guard(posts))
            latest = _snapshot(site, project)
            _check_preserved(posts, latest, None)
            order.insert(dest, order.pop(source))
            if _layout(latest, specs)[1] != order:
                raise RuntimeError(f"Move readback failed for {key}; read a fresh plan")
            posts = latest
            performed.append({"action": "move", "key": key, "from_index": source, "to_index": dest})
        remaining, _, media = _plan(project, posts, specs)
        if remaining or _layout(posts, specs)[1] != target:
            raise RuntimeError("Assembly readback differs from the plan")
        revision = _revision(project, posts)
    return {
        "project_id": project_id, "preview_url": f"https://deziiign.com/preview/{project_id}",
        "revision": revision, "applied": apply, "operations": performed if apply else operations,
        "verified": (apply or not operations) and not any(media.values()), **media,
    }
