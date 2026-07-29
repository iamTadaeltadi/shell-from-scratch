from tests.capture import ShellCase


class PrintfTests(ShellCase):
    def printf(self, *args):
        return self.call("printf", *args)

    def test_plain_text_and_escapes(self):
        self.assertEqual(self.printf("a\\tb\\n"), (0, "a\tb\n", ""))
        self.assertEqual(self.printf("no newline")[1], "no newline")
        self.assertEqual(self.printf("100%%\\n")[1], "100%\n")

    def test_strings(self):
        self.assertEqual(self.printf("%s-%s\\n", "a", "b c")[1], "a-b c\n")
        self.assertEqual(self.printf("[%5s][%-5s][%.2s]", "ab", "ab", "abcdef")[1], "[   ab][ab   ][ab]")

    def test_integers(self):
        self.assertEqual(self.printf("%d %i %5d %-5d| %05d %+d", "42", "-7", "42", "42", "42", "42")[1], "42 -7    42 42   | 00042 +42")
        self.assertEqual(self.printf("%x %X %o %#x", "255", "255", "8", "255")[1], "ff FF 10 0xff")
        self.assertEqual(self.printf("%d %d", "0x10", "010")[1], "16 8")

    def test_floats(self):
        self.assertEqual(self.printf("%.2f %5.1f %e %g", "3.14159", "2.25", "1500", "0.5")[1], "3.14   2.2 1.500000e+03 0.5")

    def test_character_and_quote_forms(self):
        self.assertEqual(self.printf("%c%c", "hello", "world")[1], "hw")
        self.assertEqual(self.printf("%d", "'A")[1], "65")
        self.assertEqual(self.printf("%q %q", "plain", "two words")[1], "plain 'two words'")

    def test_b_expands_escapes_in_the_argument(self):
        self.assertEqual(self.printf("%s|%b|", "a\\nb", "a\\nb")[1], "a\\nb|a\nb|")
        self.assertEqual(self.printf("%b after", "stop\\chere")[1], "stop")

    def test_missing_arguments_are_empty_or_zero(self):
        self.assertEqual(self.printf("[%s][%d][%c]")[1], "[][0][]")

    def test_format_is_reused_for_extra_arguments(self):
        self.assertEqual(self.printf("%s=%s\\n", "a", "1", "b", "2", "c")[1], "a=1\nb=2\nc=\n")
        self.assertEqual(self.printf("fixed\\n", "extra", "arguments")[1], "fixed\n")

    def test_width_from_arguments(self):
        self.assertEqual(self.printf("[%*d][%-*s][%.*f]", "4", "7", "3", "x", "1", "2.55")[1], "[   7][x  ][2.5]")

    def test_invalid_number(self):
        self.assertEqual(self.printf("%d\\n", "abc"), (1, "0\n", "printf: abc: invalid number\n"))

    def test_usage_error(self):
        self.assertEqual(self.printf(), (2, "", "printf: usage: printf format [arguments]"))

    def test_from_the_command_line(self):
        self.assertEqual(self.sh("printf '%s:%03d\\n' item 7 > out.txt; cat out.txt")[1], "item:007\n")
