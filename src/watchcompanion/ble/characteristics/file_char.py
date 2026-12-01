from __future__ import annotations

from ..constants import FILE_CTRL_CHAR_UUID

ENTRY_SEP = "|"
FIELD_SEP = ":"


def uuid() -> str:
    return FILE_CTRL_CHAR_UUID


def encode_command(cmd_type: str, path: str, extra: str = "") -> bytes:
    if extra:
        raw = f"{cmd_type}:{path}:{extra}"
    else:
        raw = f"{cmd_type}:{path}"
    return raw.encode("utf-8")


def decode_response(data: bytes) -> str | None:
    raw = data.rstrip(b"\x00")
    if not raw:
        return None
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return None


def encode_list_entry(name: str, size: int, is_dir: bool) -> str:
    return f"{name}{FIELD_SEP}{size}{FIELD_SEP}{'D' if is_dir else 'F'}"


def parse_list_response(text: str) -> tuple[bool, list[dict] | str]:
    text = text.strip()
    if text.startswith("LIST:OK:"):
        entries_part = text[8:]
        entries = []
        if entries_part:
            for entry in entries_part.split(ENTRY_SEP):
                parts = entry.rsplit(FIELD_SEP, 2)
                if len(parts) == 3:
                    name, size_str, etype = parts
                    entries.append({
                        "name": name,
                        "size": int(size_str) if size_str.isdigit() else 0,
                        "is_dir": etype == "D",
                    })
        entries.sort(key=lambda e: (not e["is_dir"], e["name"].lower()))
        return True, entries
    elif text.startswith("LIST:ERR:"):
        return False, text[9:]
    return False, f"Unexpected response: {text[:100]}"


def parse_simple_response(text: str, prefix: str) -> tuple[bool, str]:
    text = text.strip()
    ok_marker = f"{prefix}:OK"
    err_marker = f"{prefix}:ERR:"
    if text.startswith(ok_marker):
        rest = text[len(ok_marker):]
        if rest.startswith(":"):
            rest = rest[1:]
        return True, rest
    elif text.startswith(err_marker):
        return False, text[len(err_marker):]
    return False, f"Unexpected format: {text[:100]}"


def parse_exists_response(text: str) -> tuple[bool, bool | str]:
    ok, rest = parse_simple_response(text, "EXISTS")
    if ok:
        return True, rest.strip().lower() == "true"
    return False, rest
