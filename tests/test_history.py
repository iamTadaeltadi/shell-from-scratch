from tests.helpers import ShellProcessCase


def entries(lines):
    return [tuple(line.split(None, 1)) for line in lines]


class HistoryListTests(ShellProcessCase):
    def test_history_lists_numbered_commands(self):
        lines = self.lines("echo a > out.txt", "echo b > out.txt", "history")
        self.assertEqual(entries(lines), [("1", "echo a > out.txt"), ("2", "echo b > out.txt"), ("3", "history")])

    def test_history_with_a_limit(self):
        lines = self.lines("echo a > out.txt", "echo b > out.txt", "echo c > out.txt", "history 2")
        self.assertEqual(entries(lines), [("3", "echo c > out.txt"), ("4", "history 2")])


class HistoryFileTests(ShellProcessCase):
    def test_write(self):
        self.output("echo a > out.txt", "history -w saved.txt")
        self.assertEqual(self.read_file("saved.txt"), "echo a > out.txt\nhistory -w saved.txt\n")

    def test_read(self):
        self.write_file("old.txt", "echo old one\necho old two\n")
        lines = self.lines("history -r old.txt", "history")
        self.assertEqual(
            entries(lines),
            [("1", "history -r old.txt"), ("2", "echo old one"), ("3", "echo old two"), ("4", "history")],
        )

    def test_append_only_adds_new_commands(self):
        self.write_file("log.txt", "echo earlier\n")
        self.output("echo a > out.txt", "history -a log.txt", "echo b > out.txt", "history -a log.txt")
        self.assertEqual(
            self.read_file("log.txt"),
            "echo earlier\necho a > out.txt\nhistory -a log.txt\necho b > out.txt\nhistory -a log.txt\n",
        )


class HistoryEnvironmentTests(ShellProcessCase):
    def test_histfile_is_loaded_at_startup(self):
        self.write_file("hist.txt", "echo before\n")
        lines = self.lines("history", env={"HISTFILE": self.path("hist.txt")})
        self.assertEqual(entries(lines), [("1", "echo before"), ("2", "history")])

    def test_histfile_is_updated_on_exit(self):
        self.write_file("hist.txt", "echo before\n")
        self.output("echo now > out.txt", "exit", env={"HISTFILE": self.path("hist.txt")})
        self.assertEqual(self.read_file("hist.txt"), "echo before\necho now > out.txt\nexit\n")

    def test_missing_histfile_is_created_on_exit(self):
        lines = self.lines("echo started", "exit", env={"HISTFILE": self.path("new.txt")})
        self.assertEqual(lines, ["started"])
        self.assertEqual(self.read_file("new.txt"), "echo started\nexit\n")
