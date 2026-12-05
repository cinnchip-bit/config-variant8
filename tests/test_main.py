"""Проверки грамматики, вычислений, XML и консольного интерфейса."""

import io
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from lark.exceptions import LarkError

from src.main import FAILURE, SUCCESS, convert, main

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


@pytest.mark.parametrize("text", ["10", "-5", "+7", "0", "-0"])
def test_number(text):
    """Проверяет допустимые целые числа."""
    assert convert(text) == f"<config>{int(text)}</config>"


def test_dictionary():
    """Проверяет простые пары и допустимые имена."""
    root = ET.fromstring(convert("{ _port : 8080; C : 1; }"))
    assert root.findtext("_port") == "8080"
    assert root.findtext("C") == "1"


def test_nested_dictionary():
    """Проверяет вложенные и пустые словари."""
    root = ET.fromstring(convert("{ server : { port : 8080; }; a : {}; }"))
    assert root.findtext("server/port") == "8080"
    assert root.find("a") is not None
    assert convert("{}") == "<config />"


def test_comments():
    """Проверяет оба вида комментариев внутри словаря."""
    text = "{\n C comment\n =begin\n text\n =end\n port : 10;\n}"
    assert ET.fromstring(convert(text)).findtext("port") == "10"


def test_constant():
    """Проверяет вычисление и повторное использование константы."""
    text = "(def x 10); (def y $(+ x 5)); $(+ y x)"
    assert convert(text) == "<config>25</config>"


def test_dictionary_constant():
    """Проверяет подстановку константы-словаря."""
    text = "(def base { port : 10; }); { server : $(base); }"
    assert ET.fromstring(convert(text)).findtext("server/port") == "10"


@pytest.mark.parametrize(
    "text, expected",
    [
        ("$(+ 10 5)", "15"),
        ("$(- 10 5)", "5"),
        ("$(* 10 5)", "50"),
        ("$(/ 10 5)", "2.0"),
        ("$(/ 5 2)", "2.5"),
        ("$(min 10 5)", "5"),
        ("$(+ $(* 2 3) 4)", "10"),
        ("$(+ -5 +3)", "-2"),
    ],
)
def test_operations(text, expected):
    """Проверяет все операции, знаки и вложенные выражения."""
    assert convert(text) == f"<config>{expected}</config>"


@pytest.mark.parametrize(
    "text",
    ["", "012", "3.14", "{ port : 10 }", "{ port1 : 10; }",
     "$(unknown 1 2)", "$(+ 1)", "$(+ 1 2 3)", "=begin\ntext",
     "(def x 1) 10", "$(+ 01 2)", "{ port : 10;"],
)
def test_syntax_errors(text):
    """Проверяет выявление синтаксических ошибок."""
    with pytest.raises(LarkError):
        convert(text)


@pytest.mark.parametrize(
    "text",
    ["$(+ x 1)", "$(/ 1 0)", "(def x 1); (def x 2); 10",
     "{ a : 1; a : 2; }", "$(+ {} 1)", "$(+ 1 {})"],
)
def test_semantic_errors(text):
    """Проверяет выявление ошибок при вычислении."""
    with pytest.raises(ValueError):
        convert(text)


@pytest.mark.parametrize(
    "filename, path, expected",
    [("server.cfg", "port", "8080"),
     ("game.cfg", "player/damage", "20"),
     ("shop.cfg", "product/discount", "10")],
)
def test_examples(filename, path, expected):
    """Проверяет три предметные области."""
    text = (EXAMPLES / filename).read_text(encoding="utf-8")
    assert ET.fromstring(convert(text)).findtext(path) == expected


def test_cli_success(monkeypatch, capsys):
    """Проверяет вывод XML и успешный код завершения."""
    monkeypatch.setattr("sys.stdin", io.StringIO("10"))
    assert main() == SUCCESS
    result = capsys.readouterr()
    assert result.out == "<config>10</config>\n"
    assert not result.err


def test_cli_error(monkeypatch, capsys):
    """Проверяет поток ошибок и ненулевой код завершения."""
    monkeypatch.setattr("sys.stdin", io.StringIO("$(/ 1 0)"))
    assert main() == FAILURE
    result = capsys.readouterr()
    assert not result.out
    assert "Ошибка:" in result.err
