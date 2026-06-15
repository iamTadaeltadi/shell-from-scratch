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
