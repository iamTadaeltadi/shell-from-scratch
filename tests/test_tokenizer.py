import unittest

from app.shell_tokenizer import tokenize

CASES = [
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


class TokenizeTests(unittest.TestCase):
    def test_cases(self):
        for line, expected in CASES:
            with self.subTest(line=line):
                self.assertEqual(tokenize(line), expected)
