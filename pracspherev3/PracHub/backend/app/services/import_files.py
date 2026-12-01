"""Reading uploaded import files (CSV or XLSX) into header + rows of text (gap1 P2-08).

Limits (fail closed): 5 MB per file, 5,000 data rows, 60 columns, 2,000 characters per cell; an XLSX whose unpacked size is
over 50 MB (a zip bomb) is refused before it is parsed. Only the first sheet of an XLSX is read, values only (formulas are
never evaluated: openpyxl `data_only` returns the value Excel cached, or nothing; a text cell that starts with `=` stays text).
"""
from __future__ import annotations

import csv
import io
import zipfile
from datetime import date, datetime

MAX_BYTES = 5 * 1024 * 1024
MAX_ROWS = 5000
MAX_COLS = 60
MAX_CELL = 2000
MAX_UNZIPPED = 50 * 1024 * 1024


class FileError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code, self.message = code, message


def _cell(v: object) -> str:
    if v is None:
        return ""
    if isinstance(v, datetime):
        return v.date().isoformat() if (v.hour, v.minute, v.second) == (0, 0, 0) else v.isoformat()
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, float):
        return str(int(v)) if v.is_integer() else repr(v)
    return " ".join(str(v).replace("\u00a0", " ").split())[:MAX_CELL]


def _headers(raw: list[str]) -> list[str]:
    out: list[str] = []
    for i, h in enumerate(raw):
        h = _cell(h) or f"Column {i + 1}"
        base, n = h[:80], 2
        while h in out:
            h = f"{base} ({n})"
            n += 1
        out.append(h[:90])
    return out


def _rows(header: list[str], body: list[list[object]], first_row_no: int) -> list[tuple[int, dict[str, str]]]:
    rows: list[tuple[int, dict[str, str]]] = []
    for i, r in enumerate(body):
        vals = [_cell(v) for v in r]
        if not any(vals):
            continue  # blank lines are not rows
        if len(rows) >= MAX_ROWS:
            raise FileError("too_many_rows", f"The file has more than {MAX_ROWS} rows; split it")
        rows.append((first_row_no + i, {h: (vals[j] if j < len(vals) else "") for j, h in enumerate(header)}))
    return rows


def read_csv(content: bytes) -> tuple[list[str], list[tuple[int, dict[str, str]]]]:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = content.decode("cp1252", errors="replace")
    sample = text[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample.splitlines()[0] if sample else ",", delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    all_rows = list(csv.reader(io.StringIO(text), dialect))
    while all_rows and not any(c.strip() for c in all_rows[0]):
        all_rows.pop(0)
    if not all_rows:
        raise FileError("empty_file", "The file has no header row")
    if len(all_rows[0]) > MAX_COLS:
        raise FileError("too_many_columns", f"The file has more than {MAX_COLS} columns")
    header = _headers(all_rows[0])
    return header, _rows(header, all_rows[1:], 2)


def read_xlsx(content: bytes) -> tuple[list[str], list[tuple[int, dict[str, str]]]]:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as z:
            if sum(i.file_size for i in z.infolist()) > MAX_UNZIPPED:
                raise FileError("file_too_large", "The workbook is too large when unpacked")
    except zipfile.BadZipFile:
        raise FileError("unreadable_file", "This is not an .xlsx workbook") from None
    from openpyxl import load_workbook

    try:
        wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    except Exception:  # noqa: BLE001  (any parse failure: refuse the file, never crash)
        raise FileError("unreadable_file", "The workbook could not be read") from None
    try:
        ws = wb.worksheets[0]
        it = ws.iter_rows(values_only=True)
        header_raw: list | None = None
        start = 1
        for header_raw_row in it:
            if any(_cell(v) for v in header_raw_row):
                header_raw = list(header_raw_row)
                break
            start += 1
        if header_raw is None:
            raise FileError("empty_file", "The first sheet has no header row")
        while header_raw and not _cell(header_raw[-1]):
            header_raw.pop()
        if len(header_raw) > MAX_COLS:
            raise FileError("too_many_columns", f"The sheet has more than {MAX_COLS} columns")
        header = _headers([_cell(v) for v in header_raw])
        body = []
        for r in it:
            body.append(list(r)[: len(header)])
            if len(body) > MAX_ROWS + 1000:  # blank rows are dropped later; stop reading runaway sheets
                break
        return header, _rows(header, body, start + 1)
    finally:
        wb.close()


def read_upload(filename: str, content: bytes) -> tuple[str, list[str], list[tuple[int, dict[str, str]]]]:
    """(format, header, [(row_no, {header: text})])"""
    if not content:
        raise FileError("empty_file", "The file is empty")
    if len(content) > MAX_BYTES:
        raise FileError("file_too_large", "Files up to 5 MB can be imported")
    name = (filename or "").lower()
    if name.endswith(".xlsx") or content[:2] == b"PK":
        return ("xlsx",) + read_xlsx(content)
    if name.endswith((".xls", ".xlsm", ".ods")):
        raise FileError("unsupported_format", "Save the sheet as .xlsx or .csv first")
    return ("csv",) + read_csv(content)
