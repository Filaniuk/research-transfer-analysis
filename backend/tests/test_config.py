import os

from report_generator import config


def test_load_env_file_parses_lines_and_keeps_existing_variables(tmp_path, monkeypatch):
    for key in ("PLAIN", "QUOTED", "EXPORTED", "PRESET"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("PRESET", "from shell")
    env = tmp_path / "test.env"
    env.write_text('# comment\nPLAIN=a=b\nQUOTED = "x y"\nexport EXPORTED=1\nPRESET=from file\nno separator\n')

    config.load_env_file(env)

    assert os.environ["PLAIN"] == "a=b"
    assert os.environ["QUOTED"] == "x y"
    assert os.environ["EXPORTED"] == "1"
    assert os.environ["PRESET"] == "from shell"
