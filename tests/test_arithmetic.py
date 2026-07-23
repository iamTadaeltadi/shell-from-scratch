from app.arithmetic import evaluate
from app.errors import ShellError
from tests.capture import ShellCase


class ArithmeticCase(ShellCase):
    def value(self, text):
        return evaluate(self.shell, text)

    def assert_values(self, cases):
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(self.value(text), expected)

    def error(self, text):
        with self.assertRaises(ShellError) as caught:
            self.value(text)
        return caught.exception.message


class NumberTests(ArithmeticCase):
    def test_literals(self):
        self.assert_values({"42": 42, " 7 ": 7, "0x1F": 31, "010": 8, "0": 0, "": 0, "   ": 0})

    def test_invalid_octal(self):
        self.assertEqual(self.error("09"), "09: value too great for base")


class OperatorTests(ArithmeticCase):
    def test_basic_operations(self):
        self.assert_values({"1 + 2": 3, "7 - 10": -3, "6 * 7": 42, "7 / 2": 3, "7 % 3": 1, "2 ** 10": 1024})

    def test_division_truncates_toward_zero(self):
        self.assert_values({"-7 / 2": -3, "7 / -2": -3, "-7 % 3": -1, "7 % -3": 1})

    def test_precedence(self):
        self.assert_values({"2 + 3 * 4": 14, "(2 + 3) * 4": 20, "2 * 3 ** 2": 18, "10 - 4 - 3": 3, "2 ** 3 ** 2": 512})

    def test_unary(self):
        self.assert_values({"-5 + 2": -3, "- -5": 5, "+5": 5, "!0": 1, "!7": 0, "~0": -1, "-2 ** 2": 4})

    def test_comparisons(self):
        self.assert_values({"3 < 5": 1, "5 < 3": 0, "3 <= 3": 1, "3 >= 4": 0, "3 == 3": 1, "3 != 3": 0, "1 + 1 == 2": 1})

    def test_bitwise(self):
        self.assert_values({"6 & 3": 2, "6 | 3": 7, "6 ^ 3": 5, "1 << 4": 16, "256 >> 4": 16, "1 | 2 & 3": 3})

    def test_logical_operators_short_circuit(self):
        self.assert_values({"1 && 2": 1, "1 && 0": 0, "0 || 3": 1, "0 || 0": 0, "0 && 1 / 0": 0, "1 || 1 / 0": 1})

    def test_ternary(self):
        self.assert_values({"1 ? 10 : 20": 10, "0 ? 10 : 20": 20, "0 ? 1 / 0 : 5": 5, "1 ? 2 : 0 ? 3 : 4": 2})

    def test_comma_returns_the_last_value(self):
        self.assert_values({"1, 2, 3": 3})

    def test_wraps_to_64_bits(self):
        self.assert_values({"9223372036854775807 + 1": -9223372036854775808, "1 << 63": -9223372036854775808})


class VariableTests(ArithmeticCase):
    def test_variables_are_read_without_a_dollar(self):
        self.shell.set("n", "5")
        self.assert_values({"n * 2": 10, "n + n": 10})

    def test_unset_and_empty_variables_are_zero(self):
        self.shell.set("empty", "")
        self.assert_values({"missing + 1": 1, "empty + 1": 1})

    def test_variables_holding_expressions(self):
        self.shell.set("a", "b + 1")
        self.shell.set("b", "2 * 3")
        self.assertEqual(self.value("a * 2"), 14)

    def test_self_reference_is_reported(self):
        self.shell.set("loop", "loop + 1")
        self.assertEqual(self.error("loop"), "loop: expression recursion level exceeded")

    def test_assignment(self):
        self.assertEqual(self.value("x = 3 + 4"), 7)
        self.assertEqual(self.shell.get("x"), "7")
        self.assertEqual(self.value("y = x = 2"), 2)
        self.assertEqual((self.shell.get("x"), self.shell.get("y")), ("2", "2"))

    def test_compound_assignment(self):
        self.shell.set("x", "10")
        for text, expected in (("x += 5", 15), ("x -= 3", 12), ("x *= 2", 24), ("x /= 5", 4), ("x %= 3", 1), ("x <<= 3", 8), ("x |= 1", 9)):
            self.assertEqual(self.value(text), expected)
        self.assertEqual(self.shell.get("x"), "9")

    def test_increment_and_decrement(self):
        self.shell.set("i", "5")
        self.assertEqual(self.value("i++"), 5)
        self.assertEqual(self.value("++i"), 7)
        self.assertEqual(self.value("i--"), 7)
        self.assertEqual(self.value("--i"), 5)
        self.assertEqual(self.value("i++ + i"), 11)


class ErrorTests(ArithmeticCase):
    def test_division_by_zero(self):
        self.assertEqual(self.error("1 / 0"), "division by 0")
        self.assertEqual(self.error("1 % 0"), "division by 0")

    def test_negative_exponent(self):
        self.assertEqual(self.error("2 ** -1"), "exponent less than 0")

    def test_syntax_errors(self):
        for text in ("1 +", "(1 + 2", "1 2", "1 ? 2", "@", "++5", ")"):
            with self.subTest(text=text):
                self.assertEqual(self.error(text), "%s: syntax error in expression" % text)
