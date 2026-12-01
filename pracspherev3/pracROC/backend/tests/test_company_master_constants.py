COMPANY_TYPES = {"COMPANY", "SECTION_8", "FOREIGN_COMPANY"}


def test_company_types_include_company():
    assert "COMPANY" in COMPANY_TYPES


def test_company_types_include_section_8():
    assert "SECTION_8" in COMPANY_TYPES
