from app.errors import IncompleteInput
from app.lexer import Part, tokenize
from app.parser import parse
from app.repl import is_complete
from tests.capture import ShellCase


class HereDocumentLexerTests(ShellCase):
    def body(self, source, index=2):
        return tokenize(source)[index].parts

    def test_body_replaces_the_delimiter(self):
        self.assertEqual(self.body("cat <<END\none\ntwo\nEND\n"), (Part("one\ntwo\n", quoted=True),))

    def test_quoted_delimiter_makes_the_body_literal(self):
        for source in ("cat <<'END'\n$x\nEND\n", 'cat <<"END"\n$x\nEND\n', "cat <<\\END\n$x\nEND\n"):
            with self.subTest(source=source):
                self.assertEqual(self.body(source), (Part("$x\n", quoted=True, expand=False),))

    def test_escapes_in_an_expanding_body(self):
        self.assertEqual(
            self.body("cat <<END\na\\$b\\q\nEND\n"),
            (Part("a", quoted=True), Part("$", quoted=True, expand=False), Part("b\\q\n", quoted=True)),
        )

    def test_dash_strips_leading_tabs(self):
        self.assertEqual(self.body("cat <<-END\n\tone\n\t\ttwo\n\tEND\n"), (Part("one\ntwo\n", quoted=True),))

    def test_rest_of_the_line_is_parsed_normally(self):
        tree = parse("cat <<END | sort; echo after\nb\na\nEND\necho next\n")
        self.assertEqual(len(tree.items), 3)

    def test_two_documents_on_one_line(self):
        tokens = tokenize("cat <<A <<B\nfirst\nA\nsecond\nB\n")
        self.assertEqual((tokens[2].parts[0].text, tokens[4].parts[0].text), ("first\n", "second\n"))

    def test_unfinished_document_is_incomplete(self):
        for source in ("cat <<END", "cat <<END\n", "cat <<END\nline\n", "cat <<END\nENDING\n"):
            with self.subTest(source=source):
                with self.assertRaises(IncompleteInput):
                    tokenize(source)
                self.assertFalse(is_complete(source))
        self.assertTrue(is_complete("cat <<END\nline\nEND"))


class HereDocumentTests(ShellCase):
    def test_body_is_standard_input(self):
        self.assertEqual(self.sh("cat <<END\nline one\nline two\nEND\n"), (0, "line one\nline two\n", ""))

    def test_variables_and_substitutions_expand(self):
        self.shell.set("NAME", "world")
        self.assertEqual(self.sh("cat <<END\nhello $NAME\nsum $((2 + 3)) and $(echo sub)\nEND\n")[1], "hello world\nsum 5 and sub\n")

    def test_body_is_not_split_or_globbed(self):
        self.shell.set("SPACED", "a   b")
        self.write_file("x.txt", "")
        self.assertEqual(self.sh("cat <<END\n$SPACED *.txt 'quoted' \"double\"\nEND\n")[1], "a   b *.txt 'quoted' \"double\"\n")

    def test_literal_body(self):
        self.assertEqual(self.sh("cat <<'END'\n$HOME $(nothing) \\n\nEND\n")[1], "$HOME $(nothing) \\n\n")

    def test_escaped_dollar_and_line_joining(self):
        self.assertEqual(self.sh("cat <<END\ncost: \\$5\njoined \\\nline\nEND\n")[1], "cost: $5\njoined line\n")

    def test_empty_body(self):
        self.assertEqual(self.sh("cat <<END\nEND\n"), (0, "", ""))

    def test_with_other_redirects_and_pipelines(self):
        self.sh("sort <<END > out.txt\nb\na\nEND\n")
        self.assertEqual(self.read_file("out.txt"), "a\nb\n")
        self.assertEqual(self.sh("cat <<END | tr a-z A-Z\nshout\nEND\n")[1], "SHOUT\n")

    def test_feeding_a_loop_and_read(self):
        self.assertEqual(self.sh("while read a b; do echo $b $a; done <<END\n1 one\n2 two\nEND\n")[1], "one 1\ntwo 2\n")

    def test_inside_a_function(self):
        self.assertEqual(self.sh("usage() {\n  cat <<-END\n\tusage: tool [file]\n\tEND\n}\nusage\n")[1], "usage: tool [file]\n")

    def test_commands_after_the_document_still_run(self):
        self.assertEqual(self.sh("cat <<END\nbody\nEND\necho after\n")[1], "body\nafter\n")
