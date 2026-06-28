import os
import unittest

from app.output import err, out, write
from tests.capture import captured


class OutputTests(unittest.TestCase):
    def test_out_and_err_use_separate_descriptors(self):
        with captured() as result:
            out("to stdout\n")
            err("to stderr\n")
        self.assertEqual(result.out, "to stdout\n")
        self.assertEqual(result.err, "to stderr\n")

    def test_text_is_written_as_utf8(self):
        with captured() as result:
            out("café ✓\n")
        self.assertEqual(result.out, "café ✓\n")

    def test_closed_pipe_is_reported_not_raised(self):
        read_end, write_end = os.pipe()
        os.close(read_end)
        os.close(write_end)
        self.assertFalse(write(write_end, "lost"))
