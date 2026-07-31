import os

from tests.capture import ShellCase


class TestBuiltinCase(ShellCase):
    def check(self, *args):
        status, output, error = self.call("test", *args)
        self.assertEqual((output, error), ("", ""))
        return status == 0

    def assert_true(self, *cases):
        for args in cases:
            with self.subTest(args=args):
                self.assertTrue(self.check(*args))

    def assert_false(self, *cases):
        for args in cases:
            with self.subTest(args=args):
                self.assertFalse(self.check(*args))


class StringTests(TestBuiltinCase):
    def test_no_arguments_is_false(self):
        self.assertFalse(self.check())

    def test_single_argument_is_true_when_not_empty(self):
        self.assert_true(("text",), ("-n",), ("!",), ("-f",))
        self.assert_false(("",))

    def test_empty_and_non_empty(self):
        self.assert_true(("-z", ""), ("-n", "x"))
        self.assert_false(("-z", "x"), ("-n", ""))

    def test_equality(self):
        self.assert_true(("a", "=", "a"), ("a", "==", "a"), ("a", "!=", "b"), ("", "=", ""))
        self.assert_false(("a", "=", "b"), ("a", "!=", "a"))

    def test_ordering(self):
        self.assert_true(("apple", "<", "banana"), ("b", ">", "a"))
        self.assert_false(("b", "<", "a"))

    def test_operators_as_operands(self):
        self.assert_true(("-n", "=", "-n"), ("!", "=", "!"), ("(", "=", "("))


class IntegerTests(TestBuiltinCase):
    def test_comparisons(self):
        self.assert_true(("3", "-eq", "3"), ("3", "-ne", "4"), ("3", "-lt", "10"), ("3", "-le", "3"), ("10", "-gt", "9"), ("3", "-ge", "3"))
        self.assert_false(("3", "-eq", "4"), ("10", "-lt", "9"), ("2", "-gt", "2"))

    def test_numeric_not_text_order(self):
        self.assert_true(("9", "-lt", "10"), (" 7 ", "-eq", "7"), ("-5", "-lt", "0"))

    def test_non_numbers_are_an_error(self):
        self.assertEqual(self.call("test", "x", "-eq", "1"), (2, "", "test: x: integer expression expected"))


class FileTests(TestBuiltinCase):
    def setUp(self):
        super().setUp()
        self.write_file("file.txt", "data")
        self.write_file("empty.txt", "")
        self.write_file("run.sh", "#!/bin/sh\n", mode=0o755)
        os.mkdir(self.path("folder"))
        os.symlink(self.path("file.txt"), self.path("link"))

    def test_existence_and_kind(self):
        self.assert_true(("-e", "file.txt"), ("-f", "file.txt"), ("-d", "folder"), ("-e", "folder"), ("-L", "link"), ("-h", "link"), ("-f", "link"))
        self.assert_false(("-e", "missing"), ("-f", "folder"), ("-d", "file.txt"), ("-L", "file.txt"))

    def test_size_and_permissions(self):
        self.assert_true(("-s", "file.txt"), ("-r", "file.txt"), ("-w", "file.txt"), ("-x", "run.sh"))
        self.assert_false(("-s", "empty.txt"), ("-s", "missing"), ("-x", "file.txt"))

    def test_special_files(self):
        self.assert_true(("-c", "/dev/null"))
        self.assert_false(("-c", "file.txt"), ("-p", "file.txt"), ("-S", "file.txt"), ("-b", "file.txt"), ("-t", "0"), ("-t", "x"))

    def test_newer_older_and_same(self):
        os.utime(self.path("file.txt"), (1000, 1000))
        os.utime(self.path("empty.txt"), (2000, 2000))
        self.assert_true(("empty.txt", "-nt", "file.txt"), ("file.txt", "-ot", "empty.txt"), ("file.txt", "-nt", "missing"), ("file.txt", "-ef", "link"))
        self.assert_false(("file.txt", "-nt", "empty.txt"), ("missing", "-nt", "file.txt"), ("file.txt", "-ef", "empty.txt"))


class LogicTests(TestBuiltinCase):
    def test_negation(self):
        self.assert_true(("!", ""), ("!", "a", "=", "b"), ("!", "-z", "x"))
        self.assert_false(("!", "x"), ("!", "!", ""))

    def test_and_or(self):
        self.assert_true(("a", "-a", "b"), ("", "-o", "b"), ("a", "=", "a", "-a", "1", "-lt", "2"))
        self.assert_false(("a", "-a", ""), ("", "-o", ""))

    def test_and_binds_tighter_than_or(self):
        self.assert_true(("x", "-o", "", "-a", ""))
        self.assert_false(("", "-o", "x", "-a", ""))

    def test_parentheses(self):
        self.assert_false(("(", "x", "-o", "", ")", "-a", ""))
        self.assert_true(("(", "", "-o", "x", ")", "-a", "y"))

    def test_too_many_arguments(self):
        self.assertEqual(self.call("test", "a", "b"), (2, "", "test: too many arguments"))
        self.assertEqual(self.call("test", "a", "=", "a", "b"), (2, "", "test: too many arguments"))


class BracketTests(ShellCase):
    def test_closing_bracket_is_required(self):
        self.assertEqual(self.call("[", "a", "=", "a", "]"), (0, "", ""))
        self.assertEqual(self.call("[", "a", "=", "b", "]"), (1, "", ""))
        self.assertEqual(self.call("[", "a", "=", "a"), (2, "", "[: missing `]'"))
        self.assertEqual(self.call("[", "]"), (1, "", ""))

    def test_from_the_command_line(self):
        self.write_file("file.txt", "x")
        self.assertEqual(self.sh("[ -f file.txt ] && echo found; [ -d file.txt ] || echo 'not a folder'")[1], "found\nnot a folder\n")
        self.assertEqual(self.sh("name=; [ -z \"$name\" ] && echo empty; test 5 -gt 3 && echo bigger")[1], "empty\nbigger\n")
