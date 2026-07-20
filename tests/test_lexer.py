import unittest

from app.errors import IncompleteInput, ShellSyntaxError
from app.lexer import NEWLINE, OPERATOR, REDIRECT, WORD, Part, text_parts, tokenize, words


def parts(source):
    return [token.parts for token in tokenize(source)]


def shape(source):
    return [token.text if token.kind != WORD else "".join(part.text for part in token.parts) for token in tokenize(source)]


class PlainWordTests(unittest.TestCase):
    def test_words_are_split_on_blanks(self):
        self.assertEqual(words("echo hello\t world"), ["echo", "hello", "world"])

    def test_leading_and_trailing_blanks_are_ignored(self):
        self.assertEqual(words("   echo   hi   "), ["echo", "hi"])

    def test_empty_input_has_no_tokens(self):
        self.assertEqual(tokenize(""), [])
        self.assertEqual(tokenize("    "), [])

    def test_plain_words_are_one_unquoted_part(self):
        (token,) = tokenize("echo")
        self.assertEqual(token.kind, WORD)
        self.assertEqual(token.parts, (Part("echo"),))
        self.assertEqual(token.plain, "echo")


class SingleQuoteTests(unittest.TestCase):
    def test_blanks_are_kept(self):
        self.assertEqual(words("echo 'a  b'"), ["echo", "a  b"])

    def test_quoted_text_joins_the_surrounding_word(self):
        self.assertEqual(words("echo a'b c'd"), ["echo", "ab cd"])
        self.assertEqual(parts("a'b'")[0], (Part("a"), Part("b", quoted=True, expand=False)))

    def test_backslash_is_literal(self):
        self.assertEqual(words(r"echo 'a\b' 'x\'"), ["echo", "a\\b", "x\\"])

    def test_empty_quotes_make_an_empty_word(self):
        self.assertEqual(words("echo '' x"), ["echo", "", "x"])

    def test_quoted_words_are_not_plain(self):
        self.assertIsNone(tokenize("'if'")[0].plain)


class DoubleQuoteTests(unittest.TestCase):
    def test_blanks_and_single_quotes_are_kept(self):
        self.assertEqual(words('echo "it\'s  here"'), ["echo", "it's  here"])

    def test_adjacent_quotes_join(self):
        self.assertEqual(words("echo \"a\"'b'c"), ["echo", "abc"])

    def test_only_some_characters_can_be_escaped(self):
        self.assertEqual(words(r'echo "a\"b" "c\\d" "e\nf" "g\$h"'), ["echo", 'a"b', "c\\d", "e\\nf", "g$h"])

    def test_escaped_characters_are_not_expanded(self):
        self.assertEqual(
            parts(r'"a\$b"')[0],
            (Part("a", quoted=True), Part("$", quoted=True, expand=False), Part("b", quoted=True)),
        )

    def test_empty_quotes_make_an_empty_word(self):
        self.assertEqual(words('echo ""'), ["echo", ""])
        self.assertEqual(parts('""')[0], (Part("", quoted=True),))


class BackslashTests(unittest.TestCase):
    def test_escaped_blank_stays_in_the_word(self):
        self.assertEqual(words(r"echo a\ \ b c"), ["echo", "a  b", "c"])

    def test_escaped_quotes(self):
        self.assertEqual(words(r"""echo \'x\' \"y\""""), ["echo", "'x'", '"y"'])

    def test_escaped_ordinary_characters_lose_the_backslash(self):
        self.assertEqual(words(r"echo \a\\b"), ["echo", "a\\b"])

    def test_escaped_newline_continues_the_line(self):
        self.assertEqual(words("echo a\\\nb"), ["echo", "ab"])

    def test_trailing_backslash_is_dropped(self):
        self.assertEqual(words("echo a\\"), ["echo", "a"])


class OperatorTests(unittest.TestCase):
    def test_pipe_splits_words_without_blanks(self):
        self.assertEqual(shape("ls|wc -l"), ["ls", "|", "wc", "-l"])
        self.assertEqual(tokenize("a|b")[1].kind, OPERATOR)

    def test_two_character_operators_win(self):
        self.assertEqual(shape("a&&b||c"), ["a", "&&", "b", "||", "c"])

    def test_sequence_and_background(self):
        self.assertEqual(shape("a; b & c"), ["a", ";", "b", "&", "c"])

    def test_parentheses(self):
        self.assertEqual(shape("(a;b)"), ["(", "a", ";", "b", ")"])

    def test_quoted_operators_are_words(self):
        self.assertEqual(shape("echo 'a|b' \"c;d\" e\\&f"), ["echo", "a|b", "c;d", "e&f"])
        self.assertTrue(all(token.kind == WORD for token in tokenize("echo '|' \";\"")))


def redirects(source):
    return [(token.fd, token.text) for token in tokenize(source) if token.kind == REDIRECT]


class RedirectTests(unittest.TestCase):
    def test_output_and_append(self):
        self.assertEqual(shape("echo a > f"), ["echo", "a", ">", "f"])
        self.assertEqual(shape("echo a>>f"), ["echo", "a", ">>", "f"])
        self.assertEqual(redirects("a > f >> g < h"), [(None, ">"), (None, ">>"), (None, "<")])

    def test_descriptor_prefix(self):
        self.assertEqual(redirects("cmd 2> err 1>> out"), [(2, ">"), (1, ">>")])
        self.assertEqual(words("cmd 2> err"), ["cmd", "err"])

    def test_number_followed_by_a_blank_is_an_argument(self):
        self.assertEqual(redirects("echo 2 > f"), [(None, ">")])
        self.assertEqual(words("echo 2 > f"), ["echo", "2", "f"])

    def test_number_inside_a_word_is_not_a_descriptor(self):
        self.assertEqual(redirects("echo a2> f"), [(None, ">")])
        self.assertEqual(words("echo a2> f"), ["echo", "a2", "f"])

    def test_duplication_and_combined_forms(self):
        self.assertEqual(redirects("cmd 2>&1"), [(2, ">&")])
        self.assertEqual(redirects("cmd &> all &>> more"), [(None, "&>"), (None, "&>>")])
        self.assertEqual(redirects("cat <<< text"), [(None, "<<<")])


class NewlineAndCommentTests(unittest.TestCase):
    def test_newlines_are_tokens(self):
        tokens = tokenize("a\nb")
        self.assertEqual([token.kind for token in tokens], [WORD, NEWLINE, WORD])

    def test_comment_runs_to_the_end_of_the_line(self):
        self.assertEqual(shape("echo a # not b\necho c"), ["echo", "a", "\n", "echo", "c"])

    def test_comment_only_line(self):
        self.assertEqual(tokenize("# nothing here"), [])

    def test_hash_inside_a_word_is_literal(self):
        self.assertEqual(words("echo a#b '#c'"), ["echo", "a#b", "#c"])

    def test_newline_inside_quotes_is_kept(self):
        self.assertEqual(words("echo 'a\nb'"), ["echo", "a\nb"])


class UnterminatedInputTests(unittest.TestCase):
    def test_open_single_quote(self):
        with self.assertRaises(IncompleteInput):
            tokenize("echo 'abc")

    def test_open_double_quote(self):
        with self.assertRaises(IncompleteInput):
            tokenize('echo "abc')

    def test_incomplete_input_is_a_syntax_error(self):
        with self.assertRaises(ShellSyntaxError) as caught:
            tokenize("'")
        self.assertEqual(caught.exception.status, 2)


WORD_CASES = [
    (r"echo hello     world", ["echo", "hello", "world"]),
    (r"   echo   hi   ", ["echo", "hi"]),
    (r"", []),
    (r"     ", []),
    (r"echo", ["echo"]),

    (r"echo 'a  b'", ["echo", "a  b"]),
    (r"echo a'b'c", ["echo", "abc"]),
    (r"echo 'a''b'", ["echo", "ab"]),
    (r"echo 'shell     hello' 'script''example' test''world",
        ["echo", "shell     hello", "scriptexample", "testworld"]),
    (r"""echo 'say "hi"'""", ["echo", 'say "hi"']),

    (r"echo 'x\'", ["echo", "x\\"]),
    (r"echo 'a\b'", ["echo", "a\\b"]),
    (r"echo 'world\\nscript'", ["echo", "world\\\\nscript"]),
    (r"echo 'x\' 'y'", ["echo", "x\\", "y"]),
    (r"cat /tmp/pig/'no slash 97' /tmp/pig/'one slash \60' /tmp/pig/'two slashes \31\'",
        ["cat", "/tmp/pig/no slash 97", "/tmp/pig/one slash \\60", "/tmp/pig/two slashes \\31\\"]),

    (r'echo "a b" c', ["echo", "a b", "c"]),
    (r'echo "script  shell"  "test""hello"', ["echo", "script  shell", "testhello"]),
    (r'''echo "it's"''', ["echo", "it's"]),
    (r'''cat "/tmp/owl/f 32" "/tmp/owl/f   96" "/tmp/owl/f's52"''',
        ["cat", "/tmp/owl/f 32", "/tmp/owl/f   96", "/tmp/owl/f's52"]),

    (r'echo "a\"b"', ["echo", 'a"b']),
    (r'echo "a\\b"', ["echo", "a\\b"]),
    (r'echo "a\nb"', ["echo", "a\\nb"]),
    (r'''echo "a\'b"''', ["echo", "a\\'b"]),
    (r'echo "a\$b"', ["echo", "a$b"]),
    (r'echo "\"quoted\""', ["echo", '"quoted"']),

    (r"echo a\ b", ["echo", "a b"]),
    (r"echo a\ b c", ["echo", "a b", "c"]),
    (r"echo shell\ \ \ hello", ["echo", "shell   hello"]),
    (r"echo \'hi\'", ["echo", "'hi'"]),
    (r"echo \"hi\"", ["echo", '"hi"']),
    (r"echo \'\"hello\"\'", ["echo", "'\"hello\"'"]),
    (r"echo world\nscript", ["echo", "worldnscript"]),
    (r"echo a\\b", ["echo", "a\\b"]),
    (r"echo \a\b\c", ["echo", "abc"]),
    (r"cat /tmp/x/\_ignored_5 /tmp/x/ignore_\42 /tmp/x/just_one_\\_88",
        ["cat", "/tmp/x/_ignored_5", "/tmp/x/ignore_42", "/tmp/x/just_one_\\_88"]),

    (r"echo \'x\' 'y z'", ["echo", "'x'", "y z"]),
    (r'''echo \"x\" "y z"''', ["echo", '"x"', "y z"]),
    (r'''echo "a"'b'c''', ["echo", "abc"]),
    (r'''cat /tmp/'a b'/"c d"''', ["cat", "/tmp/a b/c d"]),
    (r"echo ab'c d'", ["echo", "abc d"]),

    (r"'my prog' arg", ["my prog", "arg"]),
    (r'''"exe with \"q\"" x''', ['exe with "q"', "x"]),
    (r"'exe  with  spaces' a b", ["exe  with  spaces", "a", "b"]),
]


class WordTableTests(unittest.TestCase):
    def test_words(self):
        for line, expected in WORD_CASES:
            with self.subTest(line=line):
                self.assertEqual(words(line), expected)


class PositionTests(unittest.TestCase):
    def test_tokens_know_their_source_range(self):
        source = "  echo 'a b' >> out"
        self.assertEqual([source[token.start : token.end] for token in tokenize(source)], ["echo", "'a b'", ">>", "out"])

    def test_positions_do_not_affect_equality(self):
        self.assertEqual(tokenize("a")[0], tokenize("   a")[0])


class SubstitutionTests(unittest.TestCase):
    def test_braces_keep_blanks_and_quotes_in_one_word(self):
        self.assertEqual(words("echo ${v:-a b} ${v:-'x y'}z"), ["echo", "${v:-a b}", "${v:-'x y'}z"])

    def test_command_substitution_is_one_word(self):
        self.assertEqual(words("echo $(ls -l | wc) end"), ["echo", "$(ls -l | wc)", "end"])
        self.assertEqual(parts("$(a b)")[0], (Part("$(a b)"),))

    def test_nested_substitutions(self):
        self.assertEqual(words('echo $(echo "$(echo ")")") x'), ["echo", '$(echo "$(echo ")")")', "x"])
        self.assertEqual(words("echo $((1 + (2 * 3)))"), ["echo", "$((1 + (2 * 3)))"])

    def test_backticks(self):
        self.assertEqual(words("echo `ls -l` end"), ["echo", "`ls -l`", "end"])

    def test_substitution_inside_double_quotes(self):
        self.assertEqual(words('echo "a $(echo "b c") d"'), ["echo", 'a $(echo "b c") d'])
        self.assertEqual(words('echo "${v:-"x y"}"'), ["echo", '${v:-"x y"}'])

    def test_lone_dollar(self):
        self.assertEqual(words("echo $ a$b $"), ["echo", "$", "a$b", "$"])

    def test_unterminated_substitutions(self):
        for source in ("echo $(ls", "echo ${v", "echo `ls", 'echo "$(ls"', "echo $(echo 'x)"):
            with self.subTest(source=source):
                with self.assertRaises(IncompleteInput):
                    tokenize(source)


class TextPartsTests(unittest.TestCase):
    def test_blanks_and_operators_are_ordinary_text(self):
        self.assertEqual(text_parts("a b | c"), (Part("a b | c"),))

    def test_quotes_still_apply(self):
        self.assertEqual(
            text_parts("a 'b c' \"d\""),
            (Part("a "), Part("b c", quoted=True, expand=False), Part(" "), Part("d", quoted=True)),
        )

    def test_empty_text(self):
        self.assertEqual(text_parts(""), ())
