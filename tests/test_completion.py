import os

from app.completion import Completer
from tests.capture import ShellCase


class CompletionCase(ShellCase):
    def setUp(self):
        super().setUp()
        self.write_file("bin/grepper", "#!/bin/sh\n", mode=0o755)
        self.write_file("bin/greet", "#!/bin/sh\n", mode=0o755)
        self.write_file("bin/notes.txt", "data")
        self.shell.set("PATH", self.path("bin"))
        self.completer = Completer(self.shell)

    def complete(self, line):
        begin = len(line) - len(line.split(" ")[-1])
        return self.completer.candidates(line, begin, line[begin:])


class CommandCompletionTests(CompletionCase):
    def test_builtin_gets_a_trailing_space(self):
        self.assertEqual(self.complete("ech"), ["echo "])
        self.assertEqual(self.complete("exi"), ["exit "])

    def test_programs_on_the_path(self):
        self.assertEqual(self.complete("gre"), ["greet ", "grepper "])
        self.assertEqual(self.complete("grep"), ["grepper "])

    def test_non_executable_files_are_not_commands(self):
        self.assertEqual(self.complete("not"), [])

    def test_builtins_and_programs_are_merged_in_order(self):
        self.write_file("bin/echelon", "#!/bin/sh\n", mode=0o755)
        self.assertEqual(self.complete("ech"), ["echelon ", "echo "])

    def test_command_position_after_an_operator(self):
        self.assertEqual(self.complete("ls | gree"), ["greet "])
        self.assertEqual(self.complete("ls && ty"), ["type "])
        self.assertEqual(self.complete("ls; pw"), ["pwd "])

    def test_no_match(self):
        self.assertEqual(self.complete("zzzz"), [])


class PathCompletionTests(CompletionCase):
    def setUp(self):
        super().setUp()
        self.write_file("report.txt", "")
        self.write_file("readme.md", "")
        self.write_file("reports/q1.txt", "")
        self.write_file(".hidden", "")

    def test_arguments_complete_to_files_and_directories(self):
        self.assertEqual(self.complete("cat re"), ["readme.md ", "report.txt ", "reports/"])
        self.assertEqual(self.complete("cat rea"), ["readme.md "])

    def test_inside_a_directory(self):
        self.assertEqual(self.complete("cat reports/"), ["reports/q1.txt "])
        self.assertEqual(self.complete("cat reports/q"), ["reports/q1.txt "])
        self.assertEqual(self.complete("cat " + self.path("bin/gre")), [self.path("bin/greet "), self.path("bin/grepper ")])

    def test_hidden_files_need_a_dot(self):
        self.assertNotIn(".hidden ", self.complete("cat "))
        self.assertEqual(self.complete("cat .h"), [".hidden "])

    def test_empty_argument_lists_the_directory(self):
        self.assertEqual(self.complete("cat "), ["bin/", "readme.md ", "report.txt ", "reports/"])

    def test_command_with_a_slash_completes_as_a_path(self):
        self.assertEqual(self.complete("bin/gree"), ["bin/greet "])
        self.assertEqual(self.complete("./rea"), ["./readme.md "])

    def test_tilde_directory(self):
        self.assertEqual(self.complete("cat ~/rea"), ["~/readme.md "])

    def test_missing_directory(self):
        self.assertEqual(self.complete("cat nowhere/x"), [])

    def test_readline_state_protocol(self):
        self.completer.matches = ["a ", "b "]
        self.assertEqual(self.completer.complete("", 1), "b ")
        self.assertIsNone(self.completer.complete("", 2))


class VariableCompletionTests(CompletionCase):
    def setUp(self):
        super().setUp()
        self.shell.variables = {"HOME": self.root, "HOST": "box", "PATH": self.path("bin"), "USER": "ada"}

    def test_dollar_prefix(self):
        self.assertEqual(self.complete("echo $HO"), ["$HOME", "$HOST"])
        self.assertEqual(self.complete("echo $U"), ["$USER"])

    def test_all_variables(self):
        self.assertEqual(self.complete("echo $"), ["$HOME", "$HOST", "$PATH", "$USER"])

    def test_braced_form(self):
        self.assertEqual(self.complete("echo ${HO"), ["${HOME}", "${HOST}"])

    def test_at_command_position(self):
        self.assertEqual(self.complete("$PA"), ["$PATH"])

    def test_no_match(self):
        self.assertEqual(self.complete("echo $ZZZ"), [])

    def test_variable_followed_by_a_path_completes_files(self):
        self.write_file("notes.txt", "")
        self.assertEqual(self.complete("cat $HOME/no"), [])


class NameCompletionTests(CompletionCase):
    def test_aliases_and_functions(self):
        self.shell.aliases["gst"] = "git status"
        self.sh("greeting() { echo hi; }")
        self.assertEqual(self.complete("g"), ["greet ", "greeting ", "grepper ", "gst "])

    def test_keywords(self):
        self.assertEqual(self.complete("whi"), ["while "])
        self.assertEqual(self.complete("fo"), ["for "])
