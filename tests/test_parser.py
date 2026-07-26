import unittest

from app.errors import IncompleteInput, ShellSyntaxError
from app.lexer import Part
from app.nodes import AndOr, Pipeline, Redirect, Sequence, Simple, Word
from app.parser import parse


def word(text):
    return Word((Part(text),))


def cmd(*names, redirects=()):
    return Simple([word(name) for name in names], list(redirects))


def one(source):
    ((node, _),) = parse(source).items
    return node


class SimpleCommandTests(unittest.TestCase):
    def test_words_become_arguments(self):
        self.assertEqual(one("echo a b"), cmd("echo", "a", "b"))

    def test_quoting_is_kept_on_the_word(self):
        node = one("echo 'a b'")
        self.assertEqual(node.words[1], Word((Part("a b", quoted=True, expand=False),)))

    def test_redirects_are_collected_separately(self):
        node = one("sort < in.txt > out.txt 2>> log.txt")
        self.assertEqual(node.words, [word("sort")])
        self.assertEqual(
            node.redirects,
            [Redirect(None, "<", word("in.txt")), Redirect(None, ">", word("out.txt")), Redirect(2, ">>", word("log.txt"))],
        )

    def test_redirect_may_come_first(self):
        self.assertEqual(one("> out.txt echo a"), cmd("echo", "a", redirects=[Redirect(None, ">", word("out.txt"))]))

    def test_redirect_without_a_target(self):
        with self.assertRaises(IncompleteInput):
            one("echo a >")
        with self.assertRaises(ShellSyntaxError) as caught:
            one("echo a > > b")
        self.assertEqual(caught.exception.message, "syntax error near unexpected token `>'")


class PipelineTests(unittest.TestCase):
    def test_two_commands(self):
        self.assertEqual(one("ls -l | wc"), Pipeline([cmd("ls", "-l"), cmd("wc")]))

    def test_many_commands(self):
        self.assertEqual(len(one("a | b | c | d").commands), 4)

    def test_single_command_is_not_wrapped(self):
        self.assertIsInstance(one("ls"), Simple)

    def test_redirects_belong_to_their_own_stage(self):
        node = one("a 2> err | b > out")
        self.assertEqual(node.commands[0].redirects, [Redirect(2, ">", word("err"))])
        self.assertEqual(node.commands[1].redirects, [Redirect(None, ">", word("out"))])

    def test_missing_command_after_pipe(self):
        with self.assertRaises(IncompleteInput):
            one("ls |")

    def test_missing_command_before_pipe(self):
        with self.assertRaises(ShellSyntaxError) as caught:
            one("| wc")
        self.assertEqual(caught.exception.message, "syntax error near unexpected token `|'")


class AndOrTests(unittest.TestCase):
    def test_and(self):
        self.assertEqual(one("a && b"), AndOr(cmd("a"), [("&&", cmd("b"))]))

    def test_chain_keeps_order(self):
        node = one("a && b || c && d")
        self.assertEqual([operator for operator, _ in node.rest], ["&&", "||", "&&"])

    def test_pipelines_bind_tighter(self):
        node = one("a | b && c | d")
        self.assertEqual(node.first, Pipeline([cmd("a"), cmd("b")]))
        self.assertEqual(node.rest, [("&&", Pipeline([cmd("c"), cmd("d")]))])

    def test_missing_right_hand_side(self):
        with self.assertRaises(IncompleteInput):
            one("a &&")


class SequenceTests(unittest.TestCase):
    def test_empty_input(self):
        self.assertEqual(parse(""), Sequence([]))
        self.assertEqual(parse("\n\n  # only a comment\n"), Sequence([]))

    def test_semicolons_separate_commands(self):
        self.assertEqual(parse("a; b ; c"), Sequence([(cmd("a"), False), (cmd("b"), False), (cmd("c"), False)]))

    def test_trailing_semicolon(self):
        self.assertEqual(parse("a;"), Sequence([(cmd("a"), False)]))

    def test_newlines_separate_commands(self):
        self.assertEqual(parse("a\n\nb\n"), Sequence([(cmd("a"), False), (cmd("b"), False)]))

    def test_ampersand_marks_the_command_as_background(self):
        self.assertEqual(parse("a & b"), Sequence([(cmd("a"), True), (cmd("b"), False)]))
        self.assertEqual(parse("sleep 1 &"), Sequence([(cmd("sleep", "1"), True)]))

    def test_background_applies_to_the_whole_and_or_list(self):
        ((node, background),) = parse("a && b &").items
        self.assertIsInstance(node, AndOr)
        self.assertTrue(background)

    def test_line_may_continue_after_an_operator(self):
        self.assertEqual(one("a |\n b"), Pipeline([cmd("a"), cmd("b")]))
        self.assertEqual(one("a &&\n\n b"), AndOr(cmd("a"), [("&&", cmd("b"))]))


class SyntaxErrorTests(unittest.TestCase):
    def assert_error(self, source, token):
        with self.assertRaises(ShellSyntaxError) as caught:
            parse(source)
        self.assertNotIsInstance(caught.exception, IncompleteInput)
        self.assertEqual(caught.exception.message, "syntax error near unexpected token `%s'" % token)

    def test_double_semicolon(self):
        self.assert_error("a ;; b", ";;")

    def test_leading_operator(self):
        self.assert_error("&& a", "&&")
        self.assert_error("; a", ";")

    def test_empty_pipeline_stage(self):
        self.assert_error("a | | b", "|")

    def test_stray_parenthesis(self):
        self.assert_error("a )", ")")

    def test_redirect_to_a_newline(self):
        self.assert_error("a >\nb", "newline")


class SourceTextTests(unittest.TestCase):
    def test_each_item_keeps_its_source_text(self):
        tree = parse("sleep 10 &  echo 'a  b' | cat ; ls")
        self.assertEqual(tree.texts, ["sleep 10", "echo 'a  b' | cat", "ls"])

    def test_text_spans_and_or_lists(self):
        self.assertEqual(parse("a && b || c\n").texts, ["a && b || c"])


class AssignmentTests(unittest.TestCase):
    def test_assignment_only(self):
        node = one("NAME=value")
        self.assertEqual(node.words, [])
        self.assertEqual(node.assignments, [("NAME", word("value"))])

    def test_several_assignments_before_a_command(self):
        node = one("A=1 B=2 env")
        self.assertEqual(node.assignments, [("A", word("1")), ("B", word("2"))])
        self.assertEqual(node.words, [word("env")])

    def test_assignment_after_the_command_name_is_an_argument(self):
        node = one("echo A=1")
        self.assertEqual(node.assignments, [])
        self.assertEqual(node.words, [word("echo"), word("A=1")])

    def test_empty_value(self):
        self.assertEqual(one("A=").assignments, [("A", Word(()))])

    def test_quoted_value_keeps_its_parts(self):
        node = one("A='x y'z")
        self.assertEqual(node.assignments, [("A", Word((Part("x y", quoted=True, expand=False), Part("z"))))])

    def test_value_may_contain_equals(self):
        self.assertEqual(one("A=b=c").assignments, [("A", word("b=c"))])

    def test_quoted_or_invalid_names_are_commands(self):
        for source in ("'A'=1", "1A=1", "A-B=1", "=1", "\\A=1"):
            with self.subTest(source=source):
                self.assertEqual(one(source).assignments, [])
