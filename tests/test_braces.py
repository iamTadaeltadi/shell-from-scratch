from app.braces import expand_text
from tests.test_expand import ExpansionCase


class BraceTextTests(ExpansionCase):
    def test_comma_lists(self):
        self.assertEqual(expand_text("a{b,c,d}e"), ["abe", "ace", "ade"])
        self.assertEqual(expand_text("{x,y}"), ["x", "y"])

    def test_empty_alternatives(self):
        self.assertEqual(expand_text("file{,.bak}"), ["file", "file.bak"])

    def test_several_groups_multiply(self):
        self.assertEqual(expand_text("{a,b}{1,2}"), ["a1", "a2", "b1", "b2"])

    def test_nested_groups(self):
        self.assertEqual(expand_text("{a,b{1,2},c}"), ["a", "b1", "b2", "c"])

    def test_number_ranges(self):
        self.assertEqual(expand_text("{1..4}"), ["1", "2", "3", "4"])
        self.assertEqual(expand_text("{3..1}"), ["3", "2", "1"])
        self.assertEqual(expand_text("{-1..1}"), ["-1", "0", "1"])
        self.assertEqual(expand_text("{0..10..5}"), ["0", "5", "10"])
        self.assertEqual(expand_text("{10..0..5}"), ["10", "5", "0"])

    def test_zero_padding(self):
        self.assertEqual(expand_text("{08..10}"), ["08", "09", "10"])

    def test_letter_ranges(self):
        self.assertEqual(expand_text("{a..e}"), ["a", "b", "c", "d", "e"])
        self.assertEqual(expand_text("{e..a..2}"), ["e", "c", "a"])

    def test_text_that_is_not_a_group(self):
        for text in ("{a}", "{}", "a{b", "a}b{", "{a..}", "{1..x}"):
            with self.subTest(text=text):
                self.assertEqual(expand_text(text), [text])

    def test_parameter_and_command_braces_are_left_alone(self):
        self.assertEqual(expand_text("${a,b}"), ["${a,b}"])
        self.assertEqual(expand_text("$(echo {a,b})"), ["$(echo {a,b})"])
        self.assertEqual(expand_text("${x}{1,2}"), ["${x}1", "${x}2"])


class BraceWordTests(ExpansionCase):
    def test_words_are_multiplied(self):
        self.assertEqual(self.words("echo pre-{a,b}-post {1..3}"), ["echo", "pre-a-post", "pre-b-post", "1", "2", "3"])

    def test_quoted_braces_are_literal(self):
        self.assertEqual(self.words("echo '{a,b}' \"{a,b}\" \\{a,b}"), ["echo", "{a,b}", "{a,b}", "{a,b}"])

    def test_quoted_text_next_to_a_group(self):
        self.assertEqual(self.words("echo 'my file'.{txt,md}"), ["echo", "my file.txt", "my file.md"])

    def test_groups_on_both_sides_of_quoted_text(self):
        self.assertEqual(self.words("echo {a,b}'-'{1,2}"), ["echo", "a-1", "a-2", "b-1", "b-2"])

    def test_variables_expand_after_braces(self):
        self.shell.set("dir", "/tmp")
        self.assertEqual(self.words("echo $dir/{x,y} ${dir}{1,2}"), ["echo", "/tmp/x", "/tmp/y", "/tmp1", "/tmp2"])

    def test_patterns_expand_after_braces(self):
        self.write_file("a.txt", "")
        self.write_file("b.md", "")
        self.assertEqual(self.words("echo *.{txt,md}"), ["echo", "a.txt", "b.md"])

    def test_single_values_are_not_expanded(self):
        self.assertEqual(self.sh("echo x > {a,b}.txt")[0], 0)
        self.assertEqual(self.read_file("{a,b}.txt"), "x\n")
