import os
import tempfile
import unittest

from app.paths import find_program, list_programs


class PathTestCase(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = os.path.realpath(self.directory.name)

    def make(self, relative, mode=0o755):
        path = os.path.join(self.root, relative)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as handle:
            handle.write("#!/bin/sh\n")
        os.chmod(path, mode)
        return path

    def search_path(self, *names):
        return os.pathsep.join(os.path.join(self.root, name) for name in names)


class FindProgramTests(PathTestCase):
    def test_first_match_wins(self):
        first = self.make("one/tool")
        self.make("two/tool")
        self.assertEqual(find_program("tool", self.search_path("one", "two")), first)

    def test_non_executable_files_are_skipped(self):
        self.make("one/tool", mode=0o644)
        second = self.make("two/tool")
        self.assertEqual(find_program("tool", self.search_path("one", "two")), second)

    def test_directories_are_not_programs(self):
        os.makedirs(os.path.join(self.root, "one/tool"))
        self.assertIsNone(find_program("tool", self.search_path("one")))

    def test_missing_program_and_missing_directories(self):
        self.assertIsNone(find_program("tool", self.search_path("nowhere")))
        self.assertIsNone(find_program("tool", ""))
        self.assertIsNone(find_program("", self.search_path("one")))

    def test_names_with_a_slash_skip_the_search(self):
        path = self.make("one/tool")
        self.assertEqual(find_program(path, ""), path)
        self.assertIsNone(find_program(os.path.join(self.root, "one/other"), self.search_path("one")))


class ListProgramsTests(PathTestCase):
    def test_lists_unique_sorted_names(self):
        self.make("one/zeta")
        self.make("one/alpha")
        self.make("two/alpha")
        self.make("two/data", mode=0o644)
        self.assertEqual(list_programs(self.search_path("one", "missing", "two")), ["alpha", "zeta"])
