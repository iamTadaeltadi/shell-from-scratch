from tests.capture import ShellCase


class ReadTests(ShellCase):
    def read(self, stdin, *args):
        status, _, error = self.call("read", *args, stdin=stdin)
        return status, error

    def test_whole_line_goes_to_reply(self):
        self.assertEqual(self.read("  spaced  line  \nnext\n"), (0, ""))
        self.assertEqual(self.shell.get("REPLY"), "  spaced  line  ")

    def test_single_name_is_trimmed(self):
        self.read("  spaced  line  \n", "line")
        self.assertEqual(self.shell.get("line"), "spaced  line")

    def test_fields_go_to_names_and_the_last_takes_the_rest(self):
        self.read("one two three four\n", "a", "b", "c")
        self.assertEqual([self.shell.get(name) for name in "abc"], ["one", "two", "three four"])

    def test_missing_fields_are_empty(self):
        self.shell.set("c", "stale")
        self.read("one\n", "a", "b", "c")
        self.assertEqual([self.shell.get(name) for name in "abc"], ["one", "", ""])

    def test_custom_separator(self):
        self.shell.set("IFS", ":")
        self.read("root:x:0:0:Super User\n", "user", "password", "rest")
        self.assertEqual((self.shell.get("user"), self.shell.get("password"), self.shell.get("rest")), ("root", "x", "0:0:Super User"))

    def test_end_of_input_fails_but_keeps_partial_text(self):
        self.assertEqual(self.read("no newline", "line"), (1, ""))
        self.assertEqual(self.shell.get("line"), "no newline")
        self.assertEqual(self.read("", "line"), (1, ""))
        self.assertEqual(self.shell.get("line"), "")

    def test_backslash_continues_the_line(self):
        self.read("first \\\nsecond\n", "line")
        self.assertEqual(self.shell.get("line"), "first second")

    def test_backslash_escapes_the_next_character(self):
        self.read("a\\tb\\\\c\n", "line")
        self.assertEqual(self.shell.get("line"), "atb\\c")

    def test_raw_mode_keeps_backslashes(self):
        self.read("a\\tb\\\n", "-r", "line")
        self.assertEqual(self.shell.get("line"), "a\\tb\\")

    def test_only_one_line_is_consumed(self):
        status, output, _ = self.sh("read first; cat", stdin="one\ntwo\nthree\n")
        self.assertEqual((self.shell.get("first"), output), ("one", "two\nthree\n"))

    def test_reading_from_a_pipe_and_a_here_string(self):
        self.sh("read a b <<< 'x y z'")
        self.assertEqual((self.shell.get("a"), self.shell.get("b")), ("x", "y z"))
        self.assertEqual(self.sh("echo piped | read value; echo [$value]")[1], "[]\n")

    def test_errors(self):
        self.assertEqual(self.read("x\n", "1bad"), (1, "read: `1bad': not a valid identifier"))
        self.assertEqual(self.read("x\n", "-z"), (2, "read: -z: invalid option"))
