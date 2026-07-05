from app.history import History
from tests.capture import ShellCase


class HistoryRecordTests(ShellCase):
    def test_blank_lines_are_not_recorded(self):
        record = History()
        for line in ("echo a", "", "   ", "echo b\n"):
            record.add(line)
        self.assertEqual(record.entries, ["echo a", "echo b"])

    def test_listing_is_numbered_from_one(self):
        record = History()
        for line in ("a", "b", "c"):
            record.add(line)
        self.assertEqual(record.listing(), [(1, "a"), (2, "b"), (3, "c")])
        self.assertEqual(record.listing(2), [(2, "b"), (3, "c")])
        self.assertEqual(record.listing(10), [(1, "a"), (2, "b"), (3, "c")])
        self.assertEqual(record.listing(0), [])

    def test_load_marks_entries_as_saved(self):
        self.write_file("hist", "one\n\ntwo\n")
        record = History()
        record.load(self.path("hist"))
        record.add("three")
        record.append(self.path("hist"))
        self.assertEqual(self.read_file("hist"), "one\n\ntwo\nthree\n")

    def test_append_twice_writes_nothing_new(self):
        record = History()
        record.add("one")
        record.append(self.path("hist"))
        record.append(self.path("hist"))
        self.assertEqual(self.read_file("hist"), "one\n")


class HistoryBuiltinTests(ShellCase):
    def setUp(self):
        super().setUp()
        for line in ("echo a", "echo b", "history"):
            self.shell.history.add(line)

    def test_list_all(self):
        self.assertEqual(self.call("history"), (0, "    1  echo a\n    2  echo b\n    3  history\n", ""))

    def test_list_last_entries(self):
        self.assertEqual(self.call("history", "2"), (0, "    2  echo b\n    3  history\n", ""))

    def test_write_read_and_append(self):
        self.assertEqual(self.call("history", "-w", self.path("h")), (0, "", ""))
        self.assertEqual(self.read_file("h"), "echo a\necho b\nhistory\n")
        self.shell.history.add("echo c")
        self.call("history", "-a", self.path("h"))
        self.assertEqual(self.read_file("h"), "echo a\necho b\nhistory\necho c\n")
        self.write_file("other", "from file\n")
        self.call("history", "-r", self.path("other"))
        self.assertEqual(self.shell.history.entries[-1], "from file")

    def test_histfile_is_the_default_file(self):
        self.shell.set("HISTFILE", self.path("default"))
        self.call("history", "-w")
        self.assertEqual(self.read_file("default"), "echo a\necho b\nhistory\n")

    def test_clear(self):
        self.assertEqual(self.call("history", "-c"), (0, "", ""))
        self.assertEqual(self.call("history"), (0, "", ""))

    def test_errors(self):
        self.assertEqual(self.call("history", "abc"), (1, "", "history: abc: numeric argument required"))
        self.assertEqual(self.call("history", "-z"), (2, "", "history: -z: invalid option"))
        self.assertEqual(self.call("history", "1", "2"), (1, "", "history: too many arguments"))
        self.assertEqual(self.call("history", "-w"), (1, "", "history: no history file"))
        missing = self.path("missing/dir/h")
        self.assertEqual(self.call("history", "-r", missing), (1, "", "history: %s: No such file or directory" % missing))
