import os

from app.errors import ShellError
from app.output import err, out
from app.redirect import redirected
from tests.capture import ShellCase, captured


class FileRedirectTests(ShellCase):
    def test_stdout_goes_to_the_file_and_is_restored(self):
        with captured() as result:
            with redirected([(None, ">", self.path("out.txt"))]):
                out("inside\n")
            out("after\n")
        self.assertEqual(self.read_file("out.txt"), "inside\n")
        self.assertEqual(result.out, "after\n")

    def test_truncate_and_append(self):
        self.write_file("out.txt", "old\n")
        with captured():
            with redirected([(None, ">>", self.path("out.txt"))]):
                out("more\n")
        self.assertEqual(self.read_file("out.txt"), "old\nmore\n")
        with captured():
            with redirected([(1, ">", self.path("out.txt"))]):
                out("new\n")
        self.assertEqual(self.read_file("out.txt"), "new\n")

    def test_stderr_only(self):
        with captured() as result:
            with redirected([(2, ">", self.path("err.txt"))]):
                out("shown\n")
                err("hidden\n")
        self.assertEqual(result.out, "shown\n")
        self.assertEqual(result.err, "")
        self.assertEqual(self.read_file("err.txt"), "hidden\n")

    def test_input_from_a_file(self):
        self.write_file("in.txt", "from file")
        with captured():
            with redirected([(None, "<", self.path("in.txt"))]):
                data = os.read(0, 100)
        self.assertEqual(data, b"from file")

    def test_both_streams(self):
        with captured():
            with redirected([(None, "&>", self.path("all.txt"))]):
                out("one\n")
                err("two\n")
            with redirected([(None, "&>>", self.path("all.txt"))]):
                err("three\n")
        self.assertEqual(self.read_file("all.txt"), "one\ntwo\nthree\n")

    def test_later_redirects_win(self):
        with captured():
            with redirected([(None, ">", self.path("first.txt")), (None, ">", self.path("second.txt"))]):
                out("text\n")
        self.assertEqual(self.read_file("first.txt"), "")
        self.assertEqual(self.read_file("second.txt"), "text\n")

    def test_unopenable_target(self):
        with captured() as result:
            with self.assertRaises(ShellError) as caught:
                with redirected([(None, ">", self.path("missing/out.txt"))]):
                    out("never\n")
            out("still works\n")
        self.assertEqual(caught.exception.message, "%s: No such file or directory" % self.path("missing/out.txt"))
        self.assertEqual(result.out, "still works\n")

    def test_earlier_redirects_are_undone_when_a_later_one_fails(self):
        with captured() as result:
            with self.assertRaises(ShellError):
                with redirected([(None, ">", self.path("ok.txt")), (None, "<", self.path("missing.txt"))]):
                    pass
            out("visible\n")
        self.assertEqual(result.out, "visible\n")


class DuplicationTests(ShellCase):
    def test_stderr_to_stdout(self):
        with captured() as result:
            with redirected([(2, ">&", "1")]):
                err("merged\n")
        self.assertEqual(result.out, "merged\n")
        self.assertEqual(result.err, "")

    def test_order_matters(self):
        with captured() as result:
            with redirected([(None, ">", self.path("out.txt")), (2, ">&", "1")]):
                err("to file\n")
            with redirected([(2, ">&", "1"), (None, ">", self.path("other.txt"))]):
                err("to old stdout\n")
        self.assertEqual(self.read_file("out.txt"), "to file\n")
        self.assertEqual(result.out, "to old stdout\n")

    def test_stdout_to_stderr(self):
        with captured() as result:
            with redirected([(None, ">&", "2")]):
                out("warning\n")
        self.assertEqual(result.err, "warning\n")

    def test_word_after_duplication_means_both_streams(self):
        with captured():
            with redirected([(None, ">&", self.path("all.txt"))]):
                out("one\n")
                err("two\n")
        self.assertEqual(self.read_file("all.txt"), "one\ntwo\n")

    def test_closing_a_descriptor(self):
        with captured() as result:
            with redirected([(None, ">&", "-")]):
                self.assertFalse(out("lost\n"))
            out("back\n")
        self.assertEqual(result.out, "back\n")

    def test_bad_descriptor(self):
        with captured():
            with self.assertRaises(ShellError) as caught:
                with redirected([(None, ">&", "97")]):
                    pass
        self.assertEqual(caught.exception.message, "97: Bad file descriptor")

    def test_ambiguous_target(self):
        with captured():
            with self.assertRaises(ShellError) as caught:
                with redirected([(2, ">&", "name")]):
                    pass
        self.assertEqual(caught.exception.message, "name: ambiguous redirect")


class HereStringTests(ShellCase):
    def test_text_becomes_stdin_with_a_newline(self):
        with captured():
            with redirected([(None, "<<<", "hello there")]):
                data = os.read(0, 100)
        self.assertEqual(data, b"hello there\n")
