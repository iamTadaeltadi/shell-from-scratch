from app.errors import ExitShell
from tests.capture import ShellCase


class EchoTests(ShellCase):
    def test_arguments_are_joined_by_spaces(self):
        self.assertEqual(self.call("echo", "a", "b  c"), (0, "a b  c\n", ""))

    def test_no_arguments(self):
        self.assertEqual(self.call("echo"), (0, "\n", ""))


class EchoOptionTests(ShellCase):
    def test_no_trailing_newline(self):
        self.assertEqual(self.call("echo", "-n", "a", "b")[1], "a b")
        self.assertEqual(self.call("echo", "-n")[1], "")

    def test_escapes_are_literal_by_default(self):
        self.assertEqual(self.call("echo", "a\\nb")[1], "a\\nb\n")

    def test_escapes_with_e(self):
        self.assertEqual(self.call("echo", "-e", "a\\tb\\nc\\\\d")[1], "a\tb\nc\\d\n")
        self.assertEqual(self.call("echo", "-e", "\\x41\\0101\\e[0m")[1], "AA\x1b[0m\n")

    def test_unknown_escape_is_kept(self):
        self.assertEqual(self.call("echo", "-e", "a\\qb")[1], "a\\qb\n")

    def test_c_stops_the_output(self):
        self.assertEqual(self.call("echo", "-e", "shown\\chidden", "more")[1], "shown")

    def test_combined_and_repeated_flags(self):
        self.assertEqual(self.call("echo", "-ne", "a\\n")[1], "a\n")
        self.assertEqual(self.call("echo", "-e", "-n", "a\\n")[1], "a\n")
        self.assertEqual(self.call("echo", "-e", "-E", "a\\n")[1], "a\\n\n")

    def test_things_that_only_look_like_flags(self):
        self.assertEqual(self.call("echo", "-x", "a")[1], "-x a\n")
        self.assertEqual(self.call("echo", "-", "a")[1], "- a\n")
        self.assertEqual(self.call("echo", "a", "-n")[1], "a -n\n")


class PwdTests(ShellCase):
    def test_prints_the_working_directory(self):
        self.assertEqual(self.call("pwd"), (0, self.root + "\n", ""))


class CdTests(ShellCase):
    def setUp(self):
        super().setUp()
        self.write_file("inner/deep/file.txt", "x")

    def test_absolute_and_relative_paths(self):
        self.assertEqual(self.call("cd", self.path("inner")), (0, "", ""))
        self.assertEqual(self.call("pwd")[1], self.path("inner") + "\n")
        self.call("cd", "deep")
        self.call("cd", "..")
        self.assertEqual(self.call("pwd")[1], self.path("inner") + "\n")

    def test_no_argument_goes_home(self):
        self.call("cd", "inner")
        self.assertEqual(self.call("cd"), (0, "", ""))
        self.assertEqual(self.call("pwd")[1], self.root + "\n")

    def test_home_must_be_set(self):
        self.shell.unset("HOME")
        self.assertEqual(self.call("cd"), (1, "", "cd: HOME not set"))

    def test_dash_returns_to_the_previous_directory_and_prints_it(self):
        self.assertEqual(self.call("cd", "-"), (1, "", "cd: OLDPWD not set"))
        self.call("cd", "inner")
        self.assertEqual(self.call("cd", "-"), (0, self.root + "\n", ""))
        self.assertEqual(self.call("cd", "-"), (0, self.path("inner") + "\n", ""))

    def test_pwd_variables_are_updated(self):
        self.call("cd", "inner")
        self.assertEqual(self.shell.get("PWD"), self.path("inner"))
        self.assertEqual(self.shell.get("OLDPWD"), self.root)

    def test_errors(self):
        self.assertEqual(self.call("cd", "nope"), (1, "", "cd: nope: No such file or directory"))
        self.assertEqual(self.call("cd", "inner/deep/file.txt"), (1, "", "cd: inner/deep/file.txt: Not a directory"))
        self.assertEqual(self.call("cd", "a", "b"), (1, "", "cd: too many arguments"))
        self.assertEqual(self.call("pwd")[1], self.root + "\n")


class TypeTests(ShellCase):
    def test_builtin(self):
        self.assertEqual(self.call("type", "echo"), (0, "echo is a shell builtin\n", ""))
        self.assertEqual(self.call("type", "type", "cd"), (0, "type is a shell builtin\ncd is a shell builtin\n", ""))

    def test_program(self):
        self.write_file("bin/mytool", "#!/bin/sh\n", mode=0o755)
        self.shell.set("PATH", self.path("bin"))
        self.assertEqual(self.call("type", "mytool"), (0, "mytool is %s\n" % self.path("bin/mytool"), ""))

    def test_builtins_win_over_programs(self):
        self.write_file("bin/echo", "#!/bin/sh\n", mode=0o755)
        self.shell.set("PATH", self.path("bin"))
        self.assertEqual(self.call("type", "echo")[1], "echo is a shell builtin\n")

    def test_unknown_name_fails_but_continues(self):
        self.shell.set("PATH", "")
        self.assertEqual(self.call("type", "nope", "pwd"), (1, "pwd is a shell builtin\n", "nope: not found\n"))


class ExitTests(ShellCase):
    def exit_status(self, *args):
        with self.assertRaises(ExitShell) as caught:
            self.call("exit", *args)
        return caught.exception.status

    def test_default_is_the_last_status(self):
        self.assertEqual(self.exit_status(), 0)
        self.shell.status = 3
        self.assertEqual(self.exit_status(), 3)

    def test_explicit_status_wraps_to_a_byte(self):
        self.assertEqual(self.exit_status("7"), 7)
        self.assertEqual(self.exit_status("256"), 0)
        self.assertEqual(self.exit_status("-1"), 255)

    def test_bad_arguments_do_not_exit(self):
        self.assertEqual(self.call("exit", "abc"), (2, "", "exit: abc: numeric argument required"))
        self.assertEqual(self.call("exit", "1", "2"), (1, "", "exit: too many arguments"))


class TruthTests(ShellCase):
    def test_statuses(self):
        self.assertEqual(self.call("true"), (0, "", ""))
        self.assertEqual(self.call(":", "ignored", "arguments"), (0, "", ""))
        self.assertEqual(self.call("false"), (1, "", ""))

    def test_in_lists(self):
        self.assertEqual(self.sh("true && echo yes; false || echo no; false; echo $?")[1], "yes\nno\n1\n")

    def test_colon_still_expands_its_arguments(self):
        self.sh(": ${FILLED:=default}")
        self.assertEqual(self.shell.get("FILLED"), "default")


class HelpTests(ShellCase):
    def test_every_builtin_has_a_summary(self):
        from app.builtins import BUILTINS
        from app.builtins.info import SUMMARIES

        self.assertEqual(sorted(BUILTINS), sorted(SUMMARIES))

    def test_summaries_start_with_the_command_name(self):
        from app.builtins.info import SUMMARIES

        for name, summary in SUMMARIES.items():
            with self.subTest(name=name):
                self.assertTrue(summary == name or summary.startswith(name + " "))

    def test_listing(self):
        status, output, _ = self.call("help")
        lines = output.splitlines()
        self.assertEqual((status, lines[0]), (0, "Shell builtin commands:"))
        self.assertIn("  cd [directory | -]", lines)
        self.assertEqual(lines[1:], sorted(lines[1:]))

    def test_single_topics(self):
        self.assertEqual(self.call("help", "cd", "pwd"), (0, "cd: cd [directory | -]\npwd: pwd\n", ""))
        self.assertEqual(self.call("help", "nope"), (1, "", "help: no help topics match `nope'\n"))
