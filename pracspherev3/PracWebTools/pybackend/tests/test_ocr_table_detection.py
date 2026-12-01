from __future__ import annotations

import numpy as np

from app.utils.ocr_table_cv import (
    DetectedTable,
    _compute_confidence,
    _is_plausible_table,
    _merge_close_lines,
    _merge_overlapping_boxes,
    _normalize_cell_text,
)


def test_merge_close_lines_deduplicates_nearby_positions() -> None:
    merged = _merge_close_lines([10, 14, 15, 40, 41], tolerance=5)
    assert merged == [13, 40]


def test_merge_overlapping_boxes_combines_touching_regions() -> None:
    boxes = [(10, 10, 120, 80), (115, 12, 220, 78)]
    merged = _merge_overlapping_boxes(boxes)
    assert len(merged) == 1
    assert merged[0] == (10, 10, 220, 80)


def test_compute_confidence_rewards_populated_grid() -> None:
    high = _compute_confidence(
        horizontal_lines=6,
        vertical_lines=5,
        row_count=5,
        col_count=4,
        bbox_width=500,
        bbox_height=400,
        image_width=1000,
        image_height=1200,
        populated_ratio=0.8,
    )
    low = _compute_confidence(
        horizontal_lines=2,
        vertical_lines=2,
        row_count=2,
        col_count=2,
        bbox_width=80,
        bbox_height=40,
        image_width=1000,
        image_height=1200,
        populated_ratio=0.1,
    )
    assert high > low
    assert high >= 0.5


def test_normalize_cell_text_collapses_whitespace() -> None:
    assert _normalize_cell_text("  hello   world \n\n") == "hello world"
    assert _normalize_cell_text("1023.45") == "1023.45"


def test_merge_close_lines_empty_input() -> None:
    assert _merge_close_lines([], tolerance=5) == []


def test_rejects_full_page_borderless_false_positive() -> None:
    table = DetectedTable(
        x1=0,
        y1=0,
        x2=1000,
        y2=1400,
        rows=[["a"] * 3 for _ in range(30)],
        confidence=0.8,
        method="borderless",
    )
    assert _is_plausible_table(table, 1000, 1400) is False


def test_rejects_thin_many_column_strip() -> None:
    table = DetectedTable(
        x1=100,
        y1=200,
        x2=1900,
        y2=256,
        rows=[["x"] * 20, [""] * 20],
        confidence=0.9,
        method="grid_lines",
    )
    assert _is_plausible_table(table, 2000, 2800) is False


def test_accepts_reasonable_exhibit_table() -> None:
    rows = [["No.", "Document", "Date", "Page"]] + [["1", "Writ Petition", "2-8-2021", "P1"]] * 12
    table = DetectedTable(
        x1=100,
        y1=400,
        x2=1900,
        y2=1800,
        rows=rows,
        confidence=0.95,
        method="grid_lines",
    )
    assert _is_plausible_table(table, 2000, 2800) is True
