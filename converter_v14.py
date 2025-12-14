#!/usr/bin/env python3
"""
Конвертер для учебного конфигурационного языка (Вариант №14)
Вход: файл, путь задан ключом командной строки
Выход: YAML в файл, путь задан ключом командной строки
"""

import re
import sys
import argparse
import yaml
from typing import Any, Dict, List, Optional, Union


# ============================================
# ЛЕКСЕР
# ============================================

class Lexer:
    def __init__(self, source: str):
        self.source = source
        self.pos = 0
        self.line = 1
        self.col = 1
        self.tokens = []
        self.keywords = {'let'}

    def tokenize(self):
        while self.pos < len(self.source):
            # Пропускаем пробелы и табуляции
            if self.source[self.pos] in ' \t':
                self.pos += 1
                self.col += 1
                continue

            # Переход на новую строку
            if self.source[self.pos] == '\n':
                self.pos += 1
                self.line += 1
                self.col = 1
                continue

            # Однострочные комментарии
            if self.source[self.pos] == "'" and self.pos + 1 < len(self.source) and self.source[self.pos + 1] == ' ':
                self.pos += 2
                self.col += 2
                while self.pos < len(self.source) and self.source[self.pos] != '\n':
                    self.pos += 1
                    self.col += 1
                continue

            # Многострочные комментарии
            if self.source[self.pos:self.pos + 2] == '#|':
                self.pos += 2
                self.col += 2
                while self.pos + 1 < len(self.source) and self.source[self.pos:self.pos + 2] != '|#':
                    if self.source[self.pos] == '\n':
                        self.line += 1
                        self.col = 1
                    else:
                        self.col += 1
                    self.pos += 1
                if self.pos + 1 >= len(self.source):
                    raise SyntaxError(f"Незакрытый многострочный комментарий в строке {self.line}")
                self.pos += 2
                self.col += 2
                continue

            # Двоичные и восьмеричные числа: θ[bB][θ1]+
            if self.pos + 1 < len(self.source) and self.source[self.pos] == 'θ' and self.source[self.pos + 1] in 'bB':
                start = self.pos
                self.pos += 2
                self.col += 2
                while self.pos < len(self.source) and self.source[self.pos] in 'θ1':
                    self.pos += 1
                    self.col += 1
                num_str = self.source[start:self.pos]
                # Преобразуем в десятичное число
                base = 2 if self.source[start + 1] == 'b' else 8
                num_str_clean = num_str[2:].replace('θ', '0')
                value = int(num_str_clean, base)
                self.tokens.append(('NUMBER', value, self.line, self.col - len(num_str_clean) - 2))
                continue

            # Числа: \d+ (десятичные)
            if self.source[self.pos].isdigit():
                start = self.pos
                while self.pos < len(self.source) and self.source[self.pos].isdigit():
                    self.pos += 1
                    self.col += 1
                num_str = self.source[start:self.pos]
                self.tokens.append(('NUMBER', int(num_str), self.line, self.col - len(num_str)))
                continue

            # Массивы: <<
            if self.source[self.pos:self.pos + 2] == '<<':
                self.tokens.append(('<<', '<<', self.line, self.col))
                self.pos += 2
                self.col += 2
                continue

            # Массивы: >>
            if self.source[self.pos:self.pos + 2] == '>>':
                self.tokens.append(('>>', '>>', self.line, self.col))
                self.pos += 2
                self.col += 2
                continue

            # Вычисление констант: !{ ... }
            if self.source[self.pos] == '!' and self.pos + 1 < len(self.source) and self.source[self.pos + 1] == '{':
                self.tokens.append(('!{', '!{', self.line, self.col))
                self.pos += 2
                self.col += 2
                continue

            if self.source[self.pos] == '}':
                self.tokens.append(('}', '}', self.line, self.col))
                self.pos += 1
                self.col += 1
                continue

            # Операторы и разделители
            if self.source[self.pos] in ',;+*-/(){}[]=':
                self.tokens.append((self.source[self.pos], self.source[self.pos], self.line, self.col))
                self.pos += 1
                self.col += 1
                continue

            # Имена: [_A-Z][_a-zA-Z0-9]*
            if self.source[self.pos].isalpha() or self.source[self.pos] == '_':
                start = self.pos
                while self.pos < len(self.source) and (self.source[self.pos].isalnum() or self.source[self.pos] == '_'):
                    self.pos += 1
                    self.col += 1
                name = self.source[start:self.pos]
                token_type = 'KEYWORD' if name in self.keywords else 'NAME'
                self.tokens.append((token_type, name, self.line, self.col - len(name)))
                continue

            # Неизвестный символ
            raise SyntaxError(f"Неизвестный символ '{self.source[self.pos]}' в строке {self.line}, позиция {self.col}")

        self.tokens.append(('EOF', '', self.line, self.col))
        return self.tokens


# ============================================
# ПАРСЕР
# ============================================

class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0
        self.constants = {}

    def current_token(self):
        return self.tokens[self.pos] if self.pos < len(self.tokens) else ('EOF', '', 0, 0)

    def eat(self, expected_type=None, expected_value=None):
        token = self.current_token()
        if expected_type and token[0] != expected_type:
            raise SyntaxError(f"Ожидался токен типа {expected_type}, получен {token[0]} в строке {token[2]}")
        if expected_value and token[1] != expected_value:
            raise SyntaxError(f"Ожидалось значение {expected_value}, получено {token[1]} в строке {token[2]}")
        self.pos += 1
        return token

    def parse(self):
        """Основной метод парсинга"""
        result = None
        while self.current_token()[0] != 'EOF':
            # Объявление константы
            if self.current_token()[0] == 'KEYWORD' and self.current_token()[1] == 'let':
                self.parse_constant_declaration()
            else:
                # Если есть что-то еще кроме констант, парсим как значение
                if result is None:
                    result = self.parse_value()
                else:
                    raise SyntaxError(f"Неожиданный токен {self.current_token()} в строке {self.current_token()[2]}")
        return result if result is not None else {}

    def parse_constant_declaration(self):
        """Парсинг объявления константы: let имя = значение"""
        self.eat('KEYWORD', 'let')  # let
        name_token = self.eat('NAME')  # имя
        self.eat('=', '=')  # =
        value = self.parse_value()  # значение
        self.constants[name_token[1]] = value

        # Проверяем, есть ли точка с запятой в конце
        if self.current_token()[1] == ';':
            self.eat(';', ';')

    def parse_value(self):
        """Парсинг значения: число, массив или константное выражение"""
        token = self.current_token()

        # Число
        if token[0] == 'NUMBER':
            self.eat('NUMBER')
            return token[1]

        # Имя (может быть константой)
        elif token[0] == 'NAME':
            name = token[1]
            self.eat('NAME')
            # Проверяем, является ли это константой
            if name in self.constants:
                return self.constants[name]
            return name

        # Массив
        elif token[1] == '<<':
            return self.parse_array()

        # Константное выражение
        elif token[1] == '!{':
            return self.parse_constant_expression()

        else:
            raise SyntaxError(f"Неожиданный токен {token} в строке {token[2]}")

    def parse_array(self):
        """Парсинг массива: << значение, значение, значение, ... >>"""
        self.eat('<<', '<<')  # <<

        values = []
        while self.current_token()[1] != '>>' and self.current_token()[0] != 'EOF':
            value = self.parse_value()
            values.append(value)

            if self.current_token()[1] == ',':
                self.eat(',', ',')
            elif self.current_token()[1] != '>>':
                raise SyntaxError(
                    f"Ожидалась ',' или '>>', получен {self.current_token()} в строке {self.current_token()[2]}")

        self.eat('>>', '>>')  # >>
        return values

    def parse_constant_expression(self):
        """Парсинг константного выражения: !{имя 1 +}"""
        self.eat('!{', '!{')

        # Собираем токены внутри выражения
        tokens_inside = []
        while self.current_token()[1] != '}' and self.current_token()[0] != 'EOF':
            token = self.current_token()
            tokens_inside.append((token[0], token[1]))
            self.pos += 1

        self.eat('}', '}')

        # Преобразуем токены в упрощенный формат
        simple_tokens = []
        for token_type, token_value in tokens_inside:
            if token_type == 'NAME' and token_value in self.constants:
                simple_tokens.append(self.constants[token_value])
            elif token_type == 'NUMBER':
                simple_tokens.append(token_value)
            else:
                simple_tokens.append(token_value)

        # Вычисляем постфиксное выражение
        return self.evaluate_postfix(simple_tokens)

    def evaluate_postfix(self, tokens):
        """Вычисление постфиксного выражения"""
        if len(tokens) == 0:
            return None

        # Если только один токен - возвращаем его значение
        if len(tokens) == 1:
            return tokens[0]

        # Стек для вычисления
        stack = []

        for token in tokens:
            if isinstance(token, (int, float)):
                stack.append(token)
            elif token in ['+', '-', '*', '/']:
                if len(stack) < 2:
                    raise ValueError(f"Недостаточно операндов для оператора {token}")
                b = stack.pop()
                a = stack.pop()

                if token == '+':
                    result = a + b
                elif token == '-':
                    result = a - b
                elif token == '*':
                    result = a * b
                elif token == '/':
                    if b == 0:
                        raise ValueError("Деление на ноль")
                    result = a / b

                stack.append(result)
            elif isinstance(token, str) and token.startswith('abs'):
                # Функция abs()
                if len(stack) < 1:
                    raise ValueError("Недостаточно аргументов для abs()")
                a = stack.pop()
                result = abs(a)
                stack.append(result)
            elif isinstance(token, str) and token.startswith('pow'):
                # Функция pow()
                if len(stack) < 2:
                    raise ValueError("Недостаточно аргументов для pow()")
                b = stack.pop()
                a = stack.pop()
                result = a ** b
                stack.append(result)
            else:
                # Если токен - имя константы, которое уже подставлено
                stack.append(token)

        if len(stack) != 1:
            raise ValueError(f"Ошибка вычисления выражения, остаток в стеке: {stack}")

        return stack[0]


# ============================================
# КОНВЕРТЕР В YAML
# ============================================

class YAMLConverter:
    @staticmethod
    def convert(value, constants=None):
        """Конвертирует значение в YAML-совместимую структуру"""
        if constants is None:
            constants = {}

        # Обработка разных типов
        if isinstance(value, (int, float)):
            return value
        elif isinstance(value, list):
            return [YAMLConverter.convert(item, constants) for item in value]
        elif isinstance(value, dict):
            return {key: YAMLConverter.convert(val, constants) for key, val in value.items()}
        elif isinstance(value, str):
            # Если строка является именем константы
            if value in constants:
                return YAMLConverter.convert(constants[value], constants)
            return value
        else:
            return str(value)


# ============================================
# ОСНОВНАЯ ФУНКЦИЯ
# ============================================

def convert_config(source: str) -> Dict[str, Any]:
    """Основная функция конвертации"""
    lexer = Lexer(source)
    tokens = lexer.tokenize()

    parser = Parser(tokens)
    parsed_data = parser.parse()

    # Собираем итоговый результат
    result = {}

    # Добавляем все константы
    for key, value in parser.constants.items():
        result[key] = YAMLConverter.convert(value, parser.constants)

    # Если есть дополнительный результат (не константа)
    if parsed_data and not isinstance(parsed_data, dict):
        result['result'] = YAMLConverter.convert(parsed_data, parser.constants)
    elif isinstance(parsed_data, dict):
        # Если parsed_data уже словарь, добавляем его элементы
        for key, value in parsed_data.items():
            result[key] = YAMLConverter.convert(value, parser.constants)

    return result


def main():
    parser = argparse.ArgumentParser(description='Конвертер учебного конфигурационного языка в YAML (Вариант 14)')
    parser.add_argument('-i', '--input', required=True, help='Входной файл')
    parser.add_argument('-o', '--output', required=True, help='Выходной YAML файл')

    args = parser.parse_args()

    try:
        # Чтение входного файла
        with open(args.input, 'r', encoding='utf-8') as f:
            source = f.read()

        # Конвертация
        result = convert_config(source)

        # Запись в YAML
        with open(args.output, 'w', encoding='utf-8') as f:
            yaml.dump(result, f, allow_unicode=True, default_flow_style=False)

        print(f"Конвертация успешно завершена. Результат записан в {args.output}")

    except FileNotFoundError:
        print(f"Ошибка: входной файл {args.input} не найден")
        sys.exit(1)
    except SyntaxError as e:
        print(f"Синтаксическая ошибка: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"Ошибка: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()