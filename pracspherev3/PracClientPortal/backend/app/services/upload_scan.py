"""Client upload checks (spec 05 s4). A file passes only if every check passes; then it is forwarded and deleted.

1. Size: <= the firm's limit (default 25 MB, never above UPLOAD_MAX_MB); max 10 files per request.
2. Name: directory parts removed, Windows-reserved names and control characters refused, <= 150 characters.
3. Extension: allowlist, and a blocklist that always wins.
4. Magic bytes must match the extension for pdf, images and zip-based Office files.
5. Zip: no encryption, no nested archives deeper than one level, <= 200 entries, expanded size <= 200 MB.
6. Malware: the EICAR test signature is always refused; with SCAN_MODE=clamd every file goes to clamd (INSTREAM);
   clamd unreachable -> refused (never fails open).
"""
from __future__ import annotations

import io
import os
import re
import socket
import struct
import tempfile
import zipfile
from dataclasses import dataclass

from fastapi import HTTPException, UploadFile

from ..config import get_settings

ALLOWED = {"pdf", "jpg", "jpeg", "png", "webp", "xlsx", "xls", "csv", "docx", "doc", "zip", "txt", "xml", "json"}
BLOCKED = {"exe", "bat", "cmd", "com", "msi", "ps1", "vbs", "js", "jar", "scr", "dll", "html", "htm", "svg", "lnk", "iso"}
RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}
MAGIC = {
    "pdf": [b"%PDF-"], "png": [b"\x89PNG\r\n\x1a\n"], "jpg": [b"\xff\xd8\xff"], "jpeg": [b"\xff\xd8\xff"],
    "webp": [b"RIFF"], "docx": [b"PK\x03\x04"], "xlsx": [b"PK\x03\x04"], "zip": [b"PK\x03\x04", b"PK\x05\x06"],
    "doc": [b"\xd0\xcf\x11\xe0"], "xls": [b"\xd0\xcf\x11\xe0"],
}
EXECUTABLE_MAGIC = [b"MZ", b"\x7fELF", b"\xca\xfe\xba\xbe", b"#!"]
EICAR = b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"
MAX_FILES = 10


def _err(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(status, {"code": code, "message": message})


@dataclass
class Checked:
    path: str  # temp file, delete after forwarding
    filename: str
    size: int
    content_type: str

    def open(self):  # noqa: ANN201
        return open(self.path, "rb")

    def discard(self) -> None:
        try:
            os.unlink(self.path)
        except OSError:
            pass


def safe_name(name: str | None) -> str:
    n = (name or "").replace("\\", "/").split("/")[-1].strip().strip(".")
    n = re.sub(r"[\x00-\x1f<>:\"|?*]", "", n)
    if not n or "." not in n:
        raise _err(422, "invalid_file_name", "The file needs a name with an extension")
    stem = n.rsplit(".", 1)[0].split(".")[0].lower()
    if stem in RESERVED:
        raise _err(422, "invalid_file_name", "This file name is not allowed")
    if len(n) > 150:
        stem, ext = n.rsplit(".", 1)
        n = stem[: 150 - len(ext) - 1] + "." + ext
    return n


def _ext_ok(name: str) -> str:
    parts = name.lower().split(".")
    ext = parts[-1]
    if ext in BLOCKED or any(p in BLOCKED for p in parts[1:-1]):  # "invoice.exe.pdf" style names too
        raise _err(415, "file_type_blocked", "This type of file cannot be uploaded")
    if ext not in ALLOWED:
        raise _err(415, "file_type_blocked", "This type of file cannot be uploaded")
    return ext


def _magic_ok(ext: str, head: bytes) -> None:
    if any(head.startswith(m) for m in EXECUTABLE_MAGIC):
        raise _err(415, "file_type_blocked", "This file is a program, not a document")
    want = MAGIC.get(ext)
    if want and not any(head.startswith(m) for m in want):
        raise _err(415, "file_type_blocked", "The file content does not match its type")
    if ext == "webp" and head[8:12] != b"WEBP":
        raise _err(415, "file_type_blocked", "The file content does not match its type")


def _zip_ok(path: str, depth: int = 0) -> None:
    try:
        with zipfile.ZipFile(path) as z:
            infos = z.infolist()
            if len(infos) > 200:
                raise _err(422, "scan_failed", "The zip file has too many entries")
            if sum(i.file_size for i in infos) > 200 * 1024 * 1024:
                raise _err(422, "scan_failed", "The zip file expands too large")
            for i in infos:
                if i.flag_bits & 0x1:
                    raise _err(422, "scan_failed", "Encrypted zip files cannot be checked")
                inner = i.filename.lower()
                if inner.endswith(".zip"):
                    if depth >= 1:
                        raise _err(422, "scan_failed", "Zip files nested more than one level are not accepted")
                    with tempfile.NamedTemporaryFile(delete=False, suffix=".zip") as t:
                        t.write(z.read(i))
                    try:
                        _zip_ok(t.name, depth + 1)
                    finally:
                        os.unlink(t.name)
                ext = inner.rsplit(".", 1)[-1] if "." in inner else ""
                if ext in BLOCKED:
                    raise _err(415, "file_type_blocked", "The zip file contains a blocked file type")
                if i.file_size and i.file_size < 50 * 1024 * 1024 and EICAR in z.read(i):
                    raise _err(422, "scan_failed", "The file did not pass the virus check")
    except zipfile.BadZipFile:
        raise _err(415, "file_type_blocked", "The zip file is damaged")


def _clamd(path: str) -> None:
    s = get_settings()
    try:
        with socket.create_connection((s.clamd_host, s.clamd_port), timeout=30) as sock, open(path, "rb") as f:
            sock.sendall(b"zINSTREAM\0")
            while chunk := f.read(64 * 1024):
                sock.sendall(struct.pack(">I", len(chunk)) + chunk)
            sock.sendall(struct.pack(">I", 0))
            answer = b""
            while not answer.endswith(b"\0"):
                part = sock.recv(4096)
                if not part:
                    break
                answer += part
    except OSError:
        raise _err(422, "scan_failed", "The virus check is not available; please try again later")
    if not answer.rstrip(b"\0").endswith(b"OK"):
        raise _err(422, "scan_failed", "The file did not pass the virus check")


async def check(upload: UploadFile, max_mb: int) -> Checked:
    s = get_settings()
    limit = min(max_mb, s.upload_max_mb) * 1024 * 1024
    name = safe_name(upload.filename)
    ext = _ext_ok(name)
    fd, path = tempfile.mkstemp(prefix="upl-", suffix="." + ext)  # never a path derived from user input
    size, head, tail = 0, b"", b""
    try:
        with os.fdopen(fd, "wb") as out:
            while chunk := await upload.read(256 * 1024):
                size += len(chunk)
                if size > limit:
                    raise _err(413, "file_too_large", f"Files can be at most {limit // (1024 * 1024)} MB")
                if len(head) < 64:
                    head += chunk[: 64 - len(head)]
                window = tail + chunk
                if EICAR in window:
                    raise _err(422, "scan_failed", "The file did not pass the virus check")
                tail = window[-len(EICAR):]
                out.write(chunk)
        if size == 0:
            raise _err(422, "empty_file", "The file is empty")
        _magic_ok(ext, head)
        if ext in ("zip", "docx", "xlsx"):
            _zip_ok(path)
        if s.scan_mode == "clamd":
            _clamd(path)
    except HTTPException:
        os.unlink(path)
        raise
    ctype = {"pdf": "application/pdf", "png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp"}.get(
        ext, "application/octet-stream")
    return Checked(path=path, filename=name, size=size, content_type=ctype)


def eicar_bytes() -> bytes:
    return io.BytesIO(EICAR).getvalue()
