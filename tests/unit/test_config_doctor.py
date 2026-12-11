import pytest

from nexpip.cli.main import main
from nexpip.config.settings import ConfigError, load_config
from nexpip.core.doctor import FAIL, run_checks


@pytest.fixture(autouse=True)
def isolated_dirs(tmp_path, monkeypatch):
    monkeypatch.setenv("NEXPIP_CONFIG_DIR", str(tmp_path / "cfg"))
    monkeypatch.setenv("NEXPIP_CACHE_DIR", str(tmp_path / "cache"))


def test_defaults_loaded():
    config = load_config()
    assert config["registry"]["default"] == "pypi"
    assert config["network"]["timeout"] == 15


def test_user_config_overrides_defaults(tmp_path):
    cfg = tmp_path / "cfg"
    cfg.mkdir()
    (cfg / "config.toml").write_text("[network]\ntimeout = 30\n")
    config = load_config()
    assert config["network"]["timeout"] == 30
    assert config["registry"]["default"] == "pypi"


def test_invalid_config_raises(tmp_path):
    cfg = tmp_path / "cfg"
    cfg.mkdir()
    (cfg / "config.toml").write_text("this is [not valid")
    with pytest.raises(ConfigError):
        load_config()


def test_doctor_checks_have_no_failures():
    assert all(c.status != FAIL for c in run_checks())


def test_config_command_output(capsys):
    assert main(["config"]) == 0
    assert "[registry]" in capsys.readouterr().out


def test_doctor_command_exit_code(capsys):
    assert main(["doctor"]) == 0
    assert "Python version" in capsys.readouterr().out
