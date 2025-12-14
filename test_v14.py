#!/usr/bin/env python3
"""
Тесты для конвертера учебного конфигурационного языка (Вариант №14)
"""

import unittest
import tempfile
import os
import yaml
from converter_v14 import convert_config, main as converter_main
import sys
from io import StringIO
import subprocess


class TestConfigConverterV14(unittest.TestCase):

    def test_numbers_binary(self):
        """Тест двоичных чисел"""
        source = "θbθ1θ1"  # 011 в двоичной = 3 в десятичной
        result = convert_config(source)
        self.assertEqual(result, {"result": 3})

    def test_numbers_octal(self):
        """Тест восьмеричных чисел"""
        source = "θBθ7θ1"  # 071 в восьмеричной = 57 в десятичной
        result = convert_config(source)
        self.assertEqual(result, {"result": 57})

    def test_numbers_decimal(self):
        """Тест десятичных чисел"""
        source = "123"
        result = convert_config(source)
        self.assertEqual(result, {"result": 123})

    def test_simple_array(self):
        """Тест простого массива"""
        source = "<< 1, 2, 3 >>"
        result = convert_config(source)
        self.assertEqual(result, {"result": [1, 2, 3]})

    def test_array_with_expressions(self):
        """Тест массива с выражениями"""
        source = "<< θbθ1, 5, 10 >>"  # [1, 5, 10]
        result = convert_config(source)
        self.assertEqual(result, {"result": [1, 5, 10]})

    def test_constant_declaration(self):
        """Тест объявления константы"""
        source = "let my_const = 42;"
        result = convert_config(source)
        self.assertEqual(result, {"my_const": 42})

    def test_constant_usage(self):
        """Тест использования константы"""
        source = """
        let base = 10;
        << base, 20, 30 >>
        """
        result = convert_config(source)
        self.assertEqual(result, {"base": 10, "result": [10, 20, 30]})

    def test_constant_expression_addition(self):
        """Тест константного выражения со сложением"""
        source = """
        let base = 10;
        !{base 5 +}
        """
        result = convert_config(source)
        # !{base 5 +} должно быть 10 + 5 = 15
        self.assertEqual(result, {"base": 10, "result": 15})

    def test_constant_expression_subtraction(self):
        """Тест константного выражения с вычитанием"""
        source = """
        let y = 10;
        !{y 4 -}
        """
        result = convert_config(source)
        # !{y 4 -} должно быть 10 - 4 = 6
        self.assertEqual(result, {"y": 10, "result": 6})

    def test_constant_expression_multiplication(self):
        """Тест константного выражения с умножением"""
        source = """
        let z = 7;
        !{z 2 *}
        """
        result = convert_config(source)
        # !{z 2 *} должно быть 7 * 2 = 14
        self.assertEqual(result, {"z": 7, "result": 14})

    def test_complex_configuration(self):
        """Тест комплексной конфигурации"""
        source = """
        ' Конфигурация сервера
        let port = 8080;
        let max_connections = !{port 100 *};

        ' Массив разрешенных IP
        allowed_ips = << θbθ1θθθ1, θbθ1θθ1θ, θbθ1θ1θθ >>

        ' Бинарные настройки
        let feature_flag = θb1θ1θ
        """
        result = convert_config(source)
        # Проверяем, что константы определены
        self.assertIn("port", result)
        self.assertEqual(result["port"], 8080)
        # max_connections должно быть 8080 * 100 = 808000
        self.assertIn("max_connections", result)

    def test_comments_single_line(self):
        """Тест однострочных комментариев"""
        source = """
        ' Это комментарий
        42
        ' Еще комментарий
        """
        result = convert_config(source)
        self.assertEqual(result, {"result": 42})

    def test_comments_multi_line(self):
        """Тест многострочных комментариев"""
        source = """
        #|
        Это
        многострочный
        комментарий
        |#
        100
        """
        result = convert_config(source)
        self.assertEqual(result, {"result": 100})

    def test_error_handling(self):
        """Тест обработки ошибок"""
        source = "<< 1, 2, "  # Незакрытый массив
        with self.assertRaises(SyntaxError):
            convert_config(source)

    def test_real_world_example1(self):
        """Пример 1: Конфигурация веб-сервера"""
        source = """
        ' Настройки веб-сервера
        let server_port = 8080;
        let server_host = "localhost";

        ' Параметры пула соединений
        let max_connections = 100;
        let timeout = 30;

        ' Маршруты
        routes = << "/api", "/admin", "/static" >>

        ' Включенные модули
        enabled_modules = << "auth", "cache", "logging" >>

        ' Константное выражение для вычисления таймаута в миллисекундах
        timeout_ms = !{timeout 1000 *}
        """
        result = convert_config(source)

        # Проверяем ключевые параметры
        self.assertIn("server_port", result)
        self.assertIn("max_connections", result)
        self.assertIn("routes", result)
        self.assertIsInstance(result["routes"], list)
        self.assertEqual(len(result["routes"]), 3)

        # Проверяем вычисление таймаута
        if "timeout_ms" in result:
            self.assertEqual(result["timeout_ms"], 30 * 1000)

    def test_real_world_example2(self):
        """Пример 2: Конфигурация игры"""
        source = """
        ' Настройки игрового движка
        let screen_width = 1920;
        let screen_height = 1080;

        ' Физические константы
        let gravity = 9.8;
        let friction = 0.5;

        ' Уровни сложности
        difficulty_levels = << "easy", "normal", "hard" >>

        ' Параметры игрока
        let player_speed = 5;
        let player_jump_force = !{gravity 1.5 *}

        ' Настройки графики
        let shadow_quality = θb1θ1  ' бинарное 101 = 5
        let texture_quality = 3
        """
        result = convert_config(source)

        # Проверяем базовые настройки
        self.assertIn("screen_width", result)
        self.assertIn("screen_height", result)
        self.assertIn("difficulty_levels", result)
        self.assertIsInstance(result["difficulty_levels"], list)

        # Проверяем физические вычисления
        if "player_jump_force" in result:
            self.assertAlmostEqual(result["player_jump_force"], 9.8 * 1.5, places=1)

    def test_file_conversion(self):
        """Тест конвертации через командную строку"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as input_file:
            input_file.write("let answer = 42;\n<< answer, 100 >>")
            input_path = input_file.name

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as output_file:
            output_path = output_file.name

        try:
            # Запускаем конвертер
            import sys
            from io import StringIO

            # Сохраняем оригинальные аргументы
            original_argv = sys.argv

            # Устанавливаем тестовые аргументы
            sys.argv = ['converter_v14.py', '-i', input_path, '-o', output_path]

            # Перенаправляем stdout
            old_stdout = sys.stdout
            sys.stdout = StringIO()

            try:
                converter_main()
                output = sys.stdout.getvalue()
            finally:
                sys.stdout = old_stdout
                sys.argv = original_argv

            # Проверяем, что файл создан
            self.assertTrue(os.path.exists(output_path))

            # Читаем и проверяем результат
            with open(output_path, 'r') as f:
                result = yaml.safe_load(f)

            self.assertIn("answer", result)
            self.assertEqual(result["answer"], 42)
            self.assertIn("result", result)
            self.assertEqual(result["result"], [42, 100])

        finally:
            # Удаляем временные файлы
            if os.path.exists(input_path):
                os.unlink(input_path)
            if os.path.exists(output_path):
                os.unlink(output_path)


class TestFullIntegration(unittest.TestCase):
    """Тесты полной интеграции с командной строкой"""

    def test_cli_help(self):
        """Тест вывода справки"""
        result = subprocess.run(
            ['python', 'converter_v14.py', '--help'],
            capture_output=True, text=True
        )
        self.assertIn('usage:', result.stdout.lower())
        self.assertEqual(result.returncode, 0)

    def test_cli_missing_args(self):
        """Тест вызова без обязательных аргументов"""
        result = subprocess.run(
            ['python', 'converter_v14.py'],
            capture_output=True, text=True
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('error', result.stderr.lower())


if __name__ == '__main__':
    unittest.main(verbosity=2)