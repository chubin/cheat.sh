from config import CONFIG
from routing import Router


def test_rosetta_index_links_to_language_task_lists(tmp_path, monkeypatch):
    monkeypatch.setitem(CONFIG, "path.repositories", str(tmp_path))
    monkeypatch.setitem(CONFIG, "cache.type", "none")
    for lang in ("Python", "C"):
        metadata = tmp_path / "cheat.sheets" / "sheets" / ("_" + lang.lower())
        metadata.mkdir(parents=True)
        (metadata / "_info.yaml").write_text(f"rosetta: {lang}\n")
        task = tmp_path / "RosettaCodeData" / "Lang" / lang / "Substring"
        task.mkdir(parents=True)
        (task / "example").write_text("sample code\n")

    router = Router()
    assert "rosetta" in router.get_topics_list()
    (index,) = router.get_answers("rosetta")
    assert index["format"] == "text"
    assert index["answer"] == "c/rosetta/\npython/rosetta/\n"

    for topic in index["answer"].splitlines():
        assert topic in router.get_topics_list()
        (tasks,) = router.get_answers(topic)
        assert tasks["format"] == "text"
        assert tasks["answer"] == "Substring\n"
        assert router.get_answers(topic + ":list")[0]["answer"] == tasks["answer"]
        assert router.get_answers(topic.rstrip("/"))[0]["answer"] == tasks["answer"]
        assert router.get_answers(topic + "Substring")[0]["answer"] == "sample code\n"
