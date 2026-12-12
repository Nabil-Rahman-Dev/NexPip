import pytest

from nexpip.core.requirements_file import RequirementsFileError, parse_requirements_file


def write(tmp_path, text, name="requirements.txt"):
    path = tmp_path / name
    path.write_text(text)
    return path


def names(reqs):
    return [str(r) for r in reqs]


def test_basic_file_with_comments_and_blank_lines(tmp_path):
    path = write(tmp_path, "# header\n\nrequests>=2.0  # inline\npytest==8.0\n")
    assert names(parse_requirements_file(path)) == ["requests>=2.0", "pytest==8.0"]


def test_line_continuation(tmp_path):
    path = write(tmp_path, "requests\\\n>=2.0\nflask\n")
    assert names(parse_requirements_file(path)) == ["requests>=2.0", "flask"]


def test_nested_include_relative_to_file(tmp_path):
    (tmp_path / "sub").mkdir()
    write(tmp_path / "sub", "idna\n", "base.txt")
    path = write(tmp_path, "-r sub/base.txt\nrequests\n")
    assert names(parse_requirements_file(path)) == ["idna", "requests"]


def test_include_long_form(tmp_path):
    write(tmp_path, "idna\n", "base.txt")
    path = write(tmp_path, "--requirement=base.txt\n")
    assert names(parse_requirements_file(path)) == ["idna"]


def test_circular_include_rejected(tmp_path):
    write(tmp_path, "-r b.txt\n", "a.txt")
    write(tmp_path, "-r a.txt\n", "b.txt")
    with pytest.raises(RequirementsFileError) as exc:
        parse_requirements_file(tmp_path / "a.txt")
    assert "circular" in str(exc.value)


def test_markers_are_evaluated(tmp_path):
    path = write(
        tmp_path,
        'colorama; sys_platform == "no-such-platform"\nrequests; python_version >= "3.0"\n',
    )
    assert [r.name for r in parse_requirements_file(path)] == ["requests"]


@pytest.mark.parametrize(
    "line",
    ["-e .", "--index-url https://example.com/simple", "-c constraints.txt"],
)
def test_unsupported_options_are_errors(tmp_path, line):
    path = write(tmp_path, f"requests\n{line}\n")
    with pytest.raises(RequirementsFileError) as exc:
        parse_requirements_file(path)
    assert "unsupported option" in str(exc.value)
    assert ":2:" in str(exc.value)


def test_hash_options_rejected(tmp_path):
    path = write(tmp_path, "requests==2.0 --hash=sha256:abc\n")
    with pytest.raises(RequirementsFileError) as exc:
        parse_requirements_file(path)
    assert "--hash" in str(exc.value)


def test_url_requirement_rejected(tmp_path):
    path = write(tmp_path, "pkg @ https://example.com/pkg.whl\n")
    with pytest.raises(RequirementsFileError) as exc:
        parse_requirements_file(path)
    assert "URL" in str(exc.value)


def test_invalid_requirement_reports_line(tmp_path):
    path = write(tmp_path, "requests\n???\n")
    with pytest.raises(RequirementsFileError) as exc:
        parse_requirements_file(path)
    assert ":2:" in str(exc.value) and "invalid requirement" in str(exc.value)


def test_missing_file(tmp_path):
    with pytest.raises(RequirementsFileError):
        parse_requirements_file(tmp_path / "nope.txt")


def test_empty_file(tmp_path):
    assert parse_requirements_file(write(tmp_path, "# nothing\n")) == []
