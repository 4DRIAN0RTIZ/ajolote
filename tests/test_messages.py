"""Messages must make sense to someone who knows neither taxes nor XML."""

import re

import pytest

from fixtures import UUID_1, cfdi

from ajolote.cli import main
from test_cli import TODAY, add, env, run  # noqa: F401  (env is a fixture)

ENGLISH = re.compile(
    r"usage:|error: argument|arguments|options:|optional|required|invalid|unrecognized|"
    r"expected|not allowed|show this|choose from|No such file|Errno|syntax|line \d|Expecting"
)


@pytest.mark.parametrize(
    "argv",
    [
        [],
        ["nope"],
        ["calc"],
        ["calc", "abc"],
        ["calc", "100", "--client"],
        ["calc", "100", "--nope"],
        ["filed", "2026-05", "--undo", "--date", "2026-06-01"],
        ["--help"],
        ["calc", "--help"],
    ],
)
def test_argument_messages_are_in_spanish(env, capsys, argv):  # noqa: F811
    with pytest.raises(SystemExit):
        main(argv, today=TODAY)
    out, err = capsys.readouterr()
    assert "uso: ajolote" in out + err
    assert not ENGLISH.search(out + err), out + err


@pytest.mark.parametrize(
    "content, hint",
    [(b"<a", "XML"), (b"hello", "XML"), (b"<root/>", "factura electr")],
)
def test_bad_files_explain_what_to_do(env, capsys, content, hint):  # noqa: F811
    (env / "x.xml").write_bytes(content)
    code, _, err = run(capsys, "add", str(env / "x.xml"))
    assert code == 1 and hint in err and "Descarga" in err
    assert not ENGLISH.search(err), err


def test_missing_file_message(env, capsys):  # noqa: F811
    code, _, err = run(capsys, "add", str(env / "nope.xml"))
    assert code == 1 and "no existe" in err
    assert not ENGLISH.search(err), err


def test_broken_config_points_to_the_line(env, capsys):  # noqa: F811
    (env / "config.toml").write_text("[issuer]\nrfc = \n", encoding="utf-8")
    code, _, err = run(capsys, "month")
    assert code == 1 and "línea 2" in err
    assert not ENGLISH.search(err), err


def test_damaged_user_data_message(env, capsys):  # noqa: F811
    add(env, capsys, "a.xml", cfdi(method="PPD"))
    (env / "data" / "cobros.json").write_text("{", encoding="utf-8")
    code, _, err = run(capsys, "month")
    assert code == 1 and "respaldo" in err
    assert not ENGLISH.search(err), err


def test_unknown_uuid_says_where_to_find_it(env, capsys):  # noqa: F811
    code, _, err = run(capsys, "paid", UUID_1)
    assert code == 1 and "ajolote month" in err
