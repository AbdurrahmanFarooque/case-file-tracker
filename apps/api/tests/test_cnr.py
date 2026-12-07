import pytest

from app.core.cnr import is_valid_cnr, normalize_cnr


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("dlhc01-000123-2026", "DLHC010001232026"),
        (" DLHC01 000123 2026 ", "DLHC010001232026"),
        ("DLHC010001232026", "DLHC010001232026"),
    ],
)
def test_normalise(raw: str, expected: str) -> None:
    assert normalize_cnr(raw) == expected


def test_valid_cnr() -> None:
    assert is_valid_cnr("DLHC010001232026")


@pytest.mark.parametrize(
    "bad",
    ["", "DLHC01000123202", "DLHC0100012320266", "1234010001232026", "DLHC01-000123-2026"],
)
def test_invalid_cnr(bad: str) -> None:
    assert not is_valid_cnr(bad)