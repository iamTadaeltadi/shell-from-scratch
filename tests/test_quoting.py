from tests.helpers import ShellProcessCase


class QuotingTests(ShellProcessCase):
    def test_single_quotes_keep_spaces(self):
        self.assertEqual(self.lines("echo 'a   b'  c"), ["a   b c"])

    def test_double_quotes_keep_single_quotes(self):
        self.assertEqual(self.lines('echo "it\'s  here"'), ["it's  here"])

    def test_backslash_outside_quotes(self):
        self.assertEqual(self.lines(r"echo three\ \ \ spaces"), ["three   spaces"])

    def test_backslash_inside_double_quotes(self):
        self.assertEqual(self.lines(r'echo "a\"b" "c\\d" "e\nf"'), ['a"b c\\d e\\nf'])

    def test_adjacent_quoted_parts_form_one_word(self):
        self.assertEqual(self.lines("""echo "a"'b'c"""), ["abc"])

    def test_quoted_file_names(self):
        self.write_file("two words.txt", "spaced\n")
        self.write_file("it's.txt", "quoted\n")
        self.assertEqual(self.lines("cat 'two words.txt' \"it's.txt\""), ["spaced", "quoted"])

    def test_quoted_program_name(self):
        self.assertEqual(self.lines("'echo' quoted"), ["quoted"])
