import unittest

from app.errors import IncompleteInput, ShellSyntaxError
from app.lexer import Part
from app.nodes import AndOr, Pipeline, Redirect, Simple, Word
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


class PipelineTests(unittest.TestCase):
    def test_two_commands(self):
        self.assertEqual(parse("ls -l | wc"), Pipeline([cmd("ls", "-l"), cmd("wc")]))

    def test_many_commands(self):
        self.assertEqual(len(parse("a | b | c | d").commands), 4)

    def test_single_command_is_not_wrapped(self):
        self.assertIsInstance(parse("ls"), Simple)

    def test_redirects_belong_to_their_own_stage(self):
        node = parse("a 2> err | b > out")
        self.assertEqual(node.commands[0].redirects, [Redirect(2, ">", word("err"))])
        self.assertEqual(node.commands[1].redirects, [Redirect(None, ">", word("out"))])

    def test_missing_command_after_pipe(self):
        with self.assertRaises(IncompleteInput):
            parse("ls |")

    def test_missing_command_before_pipe(self):
        with self.assertRaises(ShellSyntaxError) as caught:
            parse("| wc")
        self.assertEqual(caught.exception.message, "syntax error near unexpected token `|'")


class AndOrTests(unittest.TestCase):
    def test_and(self):
        self.assertEqual(parse("a && b"), AndOr(cmd("a"), [("&&", cmd("b"))]))

    def test_chain_keeps_order(self):
        node = parse("a && b || c && d")
        self.assertEqual([operator for operator, _ in node.rest], ["&&", "||", "&&"])

    def test_pipelines_bind_tighter(self):
        node = parse("a | b && c | d")
        self.assertEqual(node.first, Pipeline([cmd("a"), cmd("b")]))
        self.assertEqual(node.rest, [("&&", Pipeline([cmd("c"), cmd("d")]))])

    def test_missing_right_hand_side(self):
        with self.assertRaises(IncompleteInput):
            parse("a &&")
