from app.parser import parse
from tests.capture import ShellCase
from tests.test_parser import cmd


class AliasParsingTests(ShellCase):
    def one(self, source, aliases):
        ((node, _),) = parse(source, aliases).items
        return node

    def test_first_word_is_replaced(self):
        self.assertEqual(self.one("ll /tmp", {"ll": "ls -l"}), cmd("ls", "-l", "/tmp"))

    def test_only_the_command_word_is_replaced(self):
        self.assertEqual(self.one("echo ll", {"ll": "ls -l"}), cmd("echo", "ll"))

    def test_each_pipeline_stage_is_checked(self):
        node = self.one("ll | count", {"ll": "ls -l", "count": "wc -l"})
        self.assertEqual(node.commands, [cmd("ls", "-l"), cmd("wc", "-l")])

    def test_alias_can_use_another_alias(self):
        self.assertEqual(self.one("la", {"la": "ll -a", "ll": "ls -l"}), cmd("ls", "-l", "-a"))

    def test_alias_named_like_its_own_command_does_not_loop(self):
        self.assertEqual(self.one("ls x", {"ls": "ls --color"}), cmd("ls", "--color", "x"))

    def test_quoted_name_is_not_an_alias(self):
        self.assertEqual(len(self.one("'ll'", {"ll": "ls -l"}).words), 1)
        self.assertEqual(len(self.one("\\ll", {"ll": "ls -l"}).words), 1)

    def test_alias_body_may_hold_operators(self):
        tree = parse("both", {"both": "echo a; echo b"})
        self.assertEqual([node for node, _ in tree.items], [cmd("echo", "a"), cmd("echo", "b")])

    def test_source_text_uses_what_was_typed(self):
        self.assertEqual(parse("nap &", {"nap": "sleep 5"}).texts, ["nap"])


class AliasBuiltinTests(ShellCase):
    def test_define_and_use(self):
        self.assertEqual(self.sh("alias hi='echo hello'")[0], 0)
        self.assertEqual(self.sh("hi there")[1], "hello there\n")

    def test_alias_applies_from_the_next_line(self):
        self.assertEqual(self.sh("alias hi='echo hello'; hi")[2], "hi: command not found\n")

    def test_listing_is_sorted_and_quoted(self):
        self.call("alias", "b=echo it's", "a=ls -l")
        self.assertEqual(self.call("alias"), (0, "alias a='ls -l'\nalias b='echo it'\\''s'\n", ""))
        self.assertEqual(self.call("alias", "-p")[1], self.call("alias")[1])

    def test_show_one(self):
        self.call("alias", "a=ls -l")
        self.assertEqual(self.call("alias", "a"), (0, "alias a='ls -l'\n", ""))
        self.assertEqual(self.call("alias", "missing"), (1, "", "alias: missing: not found\n"))

    def test_unalias(self):
        self.call("alias", "a=ls", "b=pwd")
        self.assertEqual(self.call("unalias", "a"), (0, "", ""))
        self.assertEqual(self.sh("a")[2], "a: command not found\n")
        self.assertEqual(self.call("unalias", "a"), (1, "", "unalias: a: not found\n"))
        self.assertEqual(self.call("unalias", "-a"), (0, "", ""))
        self.assertEqual(self.shell.aliases, {})
        self.assertEqual(self.call("unalias")[0], 2)

    def test_alias_with_redirect_and_pipe(self):
        self.call("alias", "save=echo saved > out.txt")
        self.sh("save")
        self.assertEqual(self.read_file("out.txt"), "saved\n")


class AliasTypeTests(ShellCase):
    def test_type_reports_aliases_first(self):
        self.call("alias", "echo=echo -n", "ll=ls -l")
        self.assertEqual(self.call("type", "ll", "echo", "pwd")[1], "ll is aliased to `ls -l'\necho is aliased to `echo -n'\npwd is a shell builtin\n")
