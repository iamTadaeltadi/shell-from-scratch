import unittest

from app.lexer import WORD, Part, tokenize, words


def parts(source):
    return [token.parts for token in tokenize(source)]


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
