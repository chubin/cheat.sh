import pytest

from adapter.cheat_sheets import CheatSheets, CheatSheetsDir
from config import CONFIG
from routing import Router


@pytest.mark.parametrize("search_first", [False, True])
def test_topic_list_cache_respects_filters(monkeypatch, search_first):
    monkeypatch.setitem(CONFIG, "adapters.active", ["cheat.sheets", "cheat.sheets dir"])
    monkeypatch.setitem(CONFIG, "adapters.mandatory", [])
    monkeypatch.setattr(CheatSheets, "_get_list", lambda self: ["zypper"])
    monkeypatch.setattr(CheatSheetsDir, "_get_list", lambda self: ["python/"])
    router = Router()

    if search_first:
        assert router.get_topics_list(skip_dirs=True, skip_internal=True) == ["zypper"]

    topics = router.get_topics_list()
    assert ":list" in topics
    assert "python/" in topics
    assert router.get_topics_list(skip_dirs=True, skip_internal=True) == ["zypper"]
    assert router.get_topics_list(skip_internal=True) == ["python/", "zypper"]
    assert ":list" in router.get_topics_list(skip_dirs=True)
    assert "python/" not in router.get_topics_list(skip_dirs=True)
    assert router.get_topics_list() == topics
