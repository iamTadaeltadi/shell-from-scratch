from app.errors import ShellError
from app.history import History
from app.repl import Repl
from tests.capture import ShellCase, captured
from tests.test_repl import Script


class ExpandTests(ShellCase):
    def setUp(self):
        super().setUp()
        self.record = History()
        for line in ("echo one", "ls -l", "echo two", "git status"):
            self.record.add(line)

    def expand(self, line):
        return self.record.expand(line)

    def test_previous_command(self):
        self.assertEqual(self.expand("!!"), ("git status", True))
        self.assertEqual(self.expand("sudo !! --short"), ("sudo git status --short", True))

    def test_by_number(self):
        self.assertEqual(self.expand("!2"), ("ls -l", True))
        self.assertEqual(self.expand("!-2"), ("echo two", True))

    def test_by_prefix_picks_the_most_recent(self):
        self.assertEqual(self.expand("!echo"), ("echo two", True))
        self.assertEqual(self.expand("!l"), ("ls -l", True))

    def test_several_events_in_one_line(self):
        self.assertEqual(self.expand("!1; !2"), ("echo one; ls -l", True))

    def test_line_without_events_is_unchanged(self):
        self.assertEqual(self.expand("echo plain"), ("echo plain", False))

    def test_bang_that_is_not_an_event(self):
        for line in ("echo hi !", "! true", "[ a != b ]", "echo !=x", 'echo "wow!"'):
            with self.subTest(line=line):
                self.assertEqual(self.expand(line), (line, False))

    def test_single_quotes_and_backslash_protect(self):
        self.assertEqual(self.expand("echo '!!' !!"), ("echo '!!' git status", True))
        self.assertEqual(self.expand("echo \\!!"), ("echo !!", True))
        self.assertEqual(self.expand("echo a\\ b"), ("echo a\\ b", False))

    def test_missing_events(self):
        for line, name in (("!99", "99"), ("!-9", "-9"), ("!nothing", "nothing"), ("!0", "0")):
            with self.subTest(line=line):
                with self.assertRaises(ShellError) as caught:
                    self.expand(line)
                self.assertEqual(caught.exception.message, "!%s: event not found" % name)

    def test_empty_history(self):
        with self.assertRaises(ShellError):
            History().expand("!!")


class ReplExpansionTests(ShellCase):
    def session(self, *lines):
        with captured() as result:
            Repl(self.shell, Script(*lines)).run()
        return result.out, result.err

    def test_expanded_line_is_shown_run_and_recorded(self):
        output, _ = self.session("echo first", "!!", "!echo again")
        self.assertEqual(output, "first\necho first\nfirst\necho first again\nfirst again\n")
        self.assertEqual(self.shell.history.entries, ["echo first", "echo first", "echo first again"])

    def test_unknown_event_is_reported_and_not_recorded(self):
        output, error = self.session("!nope", "echo after")
        self.assertEqual((output, error), ("after\n", "!nope: event not found\n"))
        self.assertEqual(self.shell.history.entries, ["echo after"])

    def test_scripts_do_not_expand_history(self):
        self.assertEqual(self.sh("echo 'a' !!")[1], "a !!\n")
