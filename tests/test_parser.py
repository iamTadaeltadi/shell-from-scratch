import unittest

from app.errors import IncompleteInput, ShellSyntaxError
from app.lexer import Part
from app.nodes import Redirect, Simple, Word
from app.parser import parse


def word(text):
    return Word((Part(text),))


def cmd(*names, redirects=()):
    return Simple([word(name) for name in names], list(redirects))


class SimpleCommandTests(unittest.TestCase):
    def test_words_become_arguments(self):
        self.assertEqual(parse("echo a b"), cmd("echo", "a", "b"))

    def test_quoting_is_kept_on_the_word(self):
        node = parse("echo 'a b'")
        self.assertEqual(node.words[1], Word((Part("a b", quoted=True, expand=False),)))

    def test_redirects_are_collected_separately(self):
        node = parse("sort < in.txt > out.txt 2>> log.txt")
        self.assertEqual(node.words, [word("sort")])
        self.assertEqual(
            node.redirects,
            [Redirect(None, "<", word("in.txt")), Redirect(None, ">", word("out.txt")), Redirect(2, ">>", word("log.txt"))],
        )

    def test_redirect_may_come_first(self):
        self.assertEqual(parse("> out.txt echo a"), cmd("echo", "a", redirects=[Redirect(None, ">", word("out.txt"))]))

    def test_redirect_without_a_target(self):
        with self.assertRaises(IncompleteInput):
            parse("echo a >")
        with self.assertRaises(ShellSyntaxError) as caught:
            parse("echo a > > b")
        self.assertEqual(caught.exception.message, "syntax error near unexpected token `>'")
