"""Трансляция учебного конфигурационного языка в XML."""

import operator
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from lark import Lark, Transformer
from lark.exceptions import LarkError, VisitError

OPERATIONS = {
    "+": operator.add,
    "-": operator.sub,
    "*": operator.mul,
    "/": operator.truediv,
    "min": min,
}
GRAMMAR_PATH = Path(__file__).with_name("grammar.lark")
ROOT_NAME = "config"
SUCCESS = 0
FAILURE = 1


class ConfigTransformer(Transformer):
    """Вычисляет значения узлов дерева разбора."""

    def __init__(self):
        """Создаёт независимую таблицу констант."""
        super().__init__()
        self.constants = {}

    def number(self, items):
        """Преобразует токен числа в int."""
        return int(items[0])

    def declaration(self, items):
        """Сохраняет константу и запрещает повторное объявление."""
        name, value = items
        name = str(name)
        if name in self.constants:
            raise ValueError(f"Константа {name} уже существует")
        self.constants[name] = value

    def reference(self, items):
        """Возвращает значение ранее объявленной константы."""
        name = str(items[0])
        if name not in self.constants:
            raise ValueError(f"Неизвестная константа: {name}")
        return self.constants[name]

    def pair(self, items):
        """Возвращает пару ключа и вычисленного значения."""
        name, value = items
        return str(name), value

    def dictionary(self, items):
        """Собирает словарь и проверяет уникальность ключей."""
        result = {}
        for name, value in items:
            if name in result:
                raise ValueError(f"Повторяющийся ключ: {name}")
            result[name] = value
        return result

    def expression(self, items):
        """Выполняет указанную арифметическую операцию."""
        operation, left, right = items
        if not isinstance(left, (int, float)):
            raise ValueError("Левый операнд должен быть числом")
        if not isinstance(right, (int, float)):
            raise ValueError("Правый операнд должен быть числом")
        return OPERATIONS[str(operation)](left, right)

    def start(self, items):
        """Возвращает итоговое значение без объявлений констант."""
        return items[-1]


def add_xml(parent, value):
    """Рекурсивно записывает словарь или число в XML-элемент."""
    if isinstance(value, dict):
        for key, item in value.items():
            element = ET.SubElement(parent, key)
            add_xml(element, item)
    else:
        parent.text = str(value)


def convert(text):
    """Разбирает исходный текст и возвращает строку XML."""
    parser = Lark.open(str(GRAMMAR_PATH), parser="lalr")
    tree = parser.parse(text)
    try:
        data = ConfigTransformer().transform(tree)
    except VisitError as error:
        raise ValueError(str(error.orig_exc)) from error
    root = ET.Element(ROOT_NAME)
    add_xml(root, data)
    ET.indent(root, space="    ")
    return ET.tostring(root, encoding="unicode")


def main():
    """Читает stdin, пишет XML в stdout, а ошибки в stderr."""
    try:
        print(convert(sys.stdin.read()))
    except (LarkError, ValueError, ArithmeticError, OSError) as error:
        print(f"Ошибка: {error}", file=sys.stderr)
        return FAILURE
    return SUCCESS


if __name__ == "__main__":
    sys.exit(main())
