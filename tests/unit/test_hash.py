import hashlib

import pytest

from nexpip.cli.main import main
from nexpip.core.hashing import ALGORITHMS, digests_match, file_hexdigest

HELLO_SHA256 = "2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824"


def make_file(tmp_path, data=b"hello"):
    path = tmp_path / "data.bin"
    path.write_bytes(data)
    return path


def test_sha256_known_value(tmp_path):
    assert file_hexdigest(make_file(tmp_path)) == HELLO_SHA256


@pytest.mark.parametrize("algorithm", ALGORITHMS)
def test_algorithms_match_hashlib(tmp_path, algorithm):
    expected = hashlib.new(algorithm, b"hello").hexdigest()
    assert file_hexdigest(make_file(tmp_path), algorithm) == expected


def test_large_file_is_hashed_in_chunks(tmp_path):
    data = b"x" * (200 * 1024 + 7)
    path = make_file(tmp_path, data)
    assert file_hexdigest(path) == hashlib.sha256(data).hexdigest()


def test_weak_algorithms_rejected(tmp_path):
    with pytest.raises(ValueError):
        file_hexdigest(make_file(tmp_path), "md5")


def test_digests_match_rules():
    assert digests_match("abcd", "ABCD")
    assert digests_match("abcd", " sha256=abcd ")
    assert not digests_match("abcd", "abce")
    assert not digests_match("abcd", "abc")
    assert not digests_match("abcd", "")


def test_command_prints_digest(tmp_path, capsys):
    path = make_file(tmp_path)
    assert main(["hash", str(path)]) == 0
    assert capsys.readouterr().out.startswith(HELLO_SHA256 + "  ")


def test_command_check_ok(tmp_path, capsys):
    path = make_file(tmp_path)
    assert main(["hash", str(path), "--check", HELLO_SHA256.upper()]) == 0
    assert "OK" in capsys.readouterr().out


def test_command_check_mismatch(tmp_path, capsys):
    path = make_file(tmp_path)
    assert main(["hash", str(path), "--check", "00" * 32]) == 1
    captured = capsys.readouterr()
    assert "FAILED" in captured.err and HELLO_SHA256 in captured.err


def test_command_sha512(tmp_path, capsys):
    path = make_file(tmp_path)
    assert main(["hash", str(path), "--algorithm", "sha512"]) == 0
    assert hashlib.sha512(b"hello").hexdigest() in capsys.readouterr().out


def test_command_missing_file(tmp_path, capsys):
    assert main(["hash", str(tmp_path / "nope")]) == 1
    assert "not a file" in capsys.readouterr().err


def test_command_rejects_directory(tmp_path, capsys):
    assert main(["hash", str(tmp_path)]) == 1
