"""UT-FU6-04-5x: Feature Upgrade 6, Part 04, item 4.5 - the smart line-type suggestion rules and their precedence (pure; no database)."""
from __future__ import annotations

from decimal import Decimal

from app.modules.payables.suggest import ClassRef, HistoryLine, ItemRef, LineIn, inr, suggest_line_type

D = Decimal
ITEMS = [ItemRef("i1", "BOLT-M8", "Hex bolt M8"), ItemRef("i2", "LAP-STAND", "Laptop stand")]
CLASSES = [
    ClassRef("ce", "CE", "Computers", "computers_end_user", D("5000")),
    ClassRef("ff", "FF", "Furniture & fixtures", "furniture_fixtures", D("5000")),
    ClassRef("pm", "PM", "Plant & machinery", "plant_machinery_general", D("10000")),
    ClassRef("dr", "DRN", "Drones", None, D("20000")),  # no template: its name's words are the keywords
]
RENT = [HistoryLine("expense", "rent", "5200 Rent")] * 7 + [HistoryLine("advance", "adv", "1550 Advance")] * 2


def suggest(description: str, price: str = "0", qty: str = "1", history=(), **kw) -> dict:
    return suggest_line_type(LineIn(description, D(qty), D(price)), list(history), ITEMS, CLASSES, **kw)


def test_ut_fu6_04_50_inventory_item_by_sku_or_name():
    s = suggest("BOLT-M8 zinc plated, box of 100", "450")
    assert (s["line_type"], s["rule"], s["item_id"]) == ("inventory", "item", "i1")
    assert suggest("Hex bolt M8")["item_id"] == "i1"
    # an item match wins over an asset keyword ("laptop") and the supplier's history
    s = suggest("Laptop stand aluminium", "9000", history=RENT)
    assert (s["line_type"], s["item_id"]) == ("inventory", "i2")


def test_ut_fu6_04_51_asset_keyword_over_the_class_threshold():
    s = suggest("Laptop", "68000")
    assert (s["line_type"], s["rule"], s["asset_class_id"]) == ("fixed_asset", "asset_keyword", "ce")
    assert s["reason"] == "Laptop ₹68,000 - looks like a fixed asset (Computers, threshold ₹5,000)"
    assert suggest("Ergonomic office chair", "12500")["asset_class_id"] == "ff"
    assert suggest("Split AC 1.5 ton", "38000")["asset_class_id"] == "pm"  # "AC" as a word, not inside another word
    assert suggest("Accessories", "38000")["line_type"] == "expense"
    assert suggest("DJI drones for survey", "150000")["asset_class_id"] == "dr"
    # the threshold is per unit: ten chairs at 3,000 are not a fixed asset
    s = suggest("Visitor chair", "3000", qty="10")
    assert s["line_type"] == "expense" and "below the Furniture & fixtures threshold of ₹5,000" in s["reason"]


def test_ut_fu6_04_52_supplier_history_then_default():
    s = suggest("Monthly charges", "1000", history=RENT, supplier_name="Kaveri")
    assert (s["line_type"], s["rule"], s["account_id"]) == ("expense", "supplier_history", "rent")
    assert s["reason"] == "Kaveri's usual line: Expense - 5200 Rent (7 of 9 lines in their last 20 bills)"
    # an asset keyword below its threshold falls through to the history, and says why
    s = suggest("Printer cartridge chair", "200", history=RENT)
    assert s["rule"] == "supplier_history" and "below the" in s["reason"]
    s = suggest("Consulting", "1000")
    assert (s["line_type"], s["rule"]) == ("expense", "default")


def test_ut_fu6_04_53_indian_rupee_format():
    assert inr(D("68000")) == "₹68,000"
    assert inr(D("1234567.5")) == "₹12,34,567.50"
    assert inr(D("999")) == "₹999"
    assert inr(D("100000")) == "₹1,00,000"
