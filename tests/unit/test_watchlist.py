"""Unit tests for the trusted-name watchlist store."""

from unicode_detector.core.watchlist import Watchlist

CYRILLIC_A = "а"


def test_skeleton_index_matches_spoof(unicode_data, tmp_path) -> None:
    path = tmp_path / "wl.csv"
    path.write_text("name,source\npaypal.com,test\n", encoding="utf-8")
    wl = Watchlist(path, unicode_data.skeleton)
    wl.load()
    spoof = f"p{CYRILLIC_A}yp{CYRILLIC_A}l.com"
    assert wl.match_skeleton(unicode_data.skeleton(spoof)) == "paypal.com"
    assert wl.match_skeleton("unrelated.example") is None


def test_add_and_remove_roundtrip(unicode_data, tmp_path) -> None:
    path = tmp_path / "wl.csv"
    wl = Watchlist(path, unicode_data.skeleton)
    wl.load()
    assert wl.add("newbrand.example", "test") is True
    assert wl.add("newbrand.example", "test") is False  # duplicate rejected
    assert wl.remove("newbrand.example") is True
    assert wl.remove("newbrand.example") is False


def test_persistence(unicode_data, tmp_path) -> None:
    path = tmp_path / "wl.csv"
    wl = Watchlist(path, unicode_data.skeleton)
    wl.load()
    wl.add("persisted.example", "test")
    wl2 = Watchlist(path, unicode_data.skeleton)
    wl2.load()
    assert any(e.name == "persisted.example" for e in wl2.entries())


def test_add_rejects_blank_name(unicode_data, tmp_path) -> None:
    wl = Watchlist(tmp_path / "wl.csv", unicode_data.skeleton)
    wl.load()
    try:
        wl.add("   ")
    except ValueError:
        return
    raise AssertionError("blank name should be rejected")
