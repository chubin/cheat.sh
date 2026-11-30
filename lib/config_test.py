def test_integer_config_can_be_set_from_environment(monkeypatch):
    monkeypatch.setenv("HOME", "/tmp")
    import config

    monkeypatch.setenv("CHEATSH_SERVER_PORT", "9001")
    monkeypatch.setenv("CHEATSH_SEARCH_LIMIT", "nope")
    assert config._load_config_from_environ({"server.port": 8002}) == {"server.port": 9001}
    assert config._load_config_from_environ({"search.limit": 20}) == {}
