"""Unit tests for Lua script loader."""

from aethon_resilience._lua import load_script


class TestLoadScript:
    def test_loads_token_bucket(self) -> None:
        script = load_script("token_bucket")
        assert "KEYS[1]" in script
        assert "ARGV[1]" in script
        assert "tokens" in script

    def test_returns_string(self) -> None:
        script = load_script("token_bucket")
        assert isinstance(script, str)
        assert len(script) > 0

    def test_missing_script_raises(self) -> None:
        import pytest

        with pytest.raises(FileNotFoundError):
            load_script("nonexistent")
