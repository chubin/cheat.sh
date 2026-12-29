import search


def test_limit_with_multiple_answers_per_topic(monkeypatch):
    monkeypatch.setitem(search.CONFIG, "search.limit", 2)
    monkeypatch.setattr(search, "get_topics_list", lambda **kwargs: ["topic"])
    answers = [{"answer": text} for text in ("hit 1", "hit 2", "miss", "hit 3", "hit 4")]
    monkeypatch.setattr(search, "get_answers", lambda topic, **kwargs: answers)

    results = search.find_answers_by_keyword("", "hit")
    assert results == answers[:2] + [search._limited_entry()]

    # An exact fit has no truncation notice, even with a nonmatching answer.
    del answers[3:]
    assert search.find_answers_by_keyword("", "hit") == answers[:2]
