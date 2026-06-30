import os

from app.expand import expand_single, expand_words
from app.parser import parse
from tests.capture import ShellCase


class ExpansionCase(ShellCase):
    def words(self, source):
        ((node, _),) = parse(source).items
        return expand_words(self.shell, node.words)


class QuoteRemovalTests(ExpansionCase):
    def test_parts_are_joined(self):
        self.assertEqual(self.words("echo a'b c'\"d\"\\ e"), ["echo", "ab cd e"])

    def test_empty_quotes_stay_as_an_empty_argument(self):
        self.assertEqual(self.words("echo '' \"\""), ["echo", "", ""])

    def test_single_word(self):
        ((node, _),) = parse("'a b'c").items
        self.assertEqual(expand_single(self.shell, node.words[0]), "a bc")


class TildeTests(ExpansionCase):
    def test_tilde_alone_and_with_a_path(self):
        self.assertEqual(self.words("cd ~ ~/docs"), ["cd", self.root, self.root + "/docs"])

    def test_quoted_tilde_is_literal(self):
        self.assertEqual(self.words("echo '~' \"~/x\" \\~"), ["echo", "~", "~/x", "~"])

    def test_tilde_in_the_middle_is_literal(self):
        self.assertEqual(self.words("echo a~ a/~"), ["echo", "a~", "a/~"])

    def test_tilde_without_home_is_literal(self):
        self.shell.unset("HOME")
        self.assertEqual(self.words("echo ~"), ["echo", "~"])

    def test_named_user(self):
        self.assertEqual(self.words("echo ~root"), ["echo", os.path.expanduser("~root")])
        self.assertEqual(self.words("echo ~no_such_user_here/x"), ["echo", "~no_such_user_here/x"])
