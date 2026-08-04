import os

from tests.capture import ShellCase


class CommandTests(ShellCase):
    def test_runs_the_named_command(self):
        self.assertEqual(self.sh("command echo direct"), (0, "direct\n", ""))
        self.assertEqual(self.sh("command sh -c 'exit 3'")[0], 3)

    def test_skips_aliases(self):
        self.call("alias", "echo=echo aliased")
        self.assertEqual(self.sh("command echo plain")[1], "plain\n")

    def test_unknown_command(self):
        self.assertEqual(self.sh("command nosuchprogram"), (127, "", "nosuchprogram: command not found\n"))

    def test_v_prints_how_a_name_resolves(self):
        self.write_file("bin/mytool", "#!/bin/sh\n", mode=0o755)
        self.shell.set("PATH", self.path("bin"))
        self.call("alias", "ll=ls -l")
        self.assertEqual(self.call("command", "-v", "cd", "mytool", "ll"), (0, "cd\n%s\nalias ll='ls -l'\n" % self.path("bin/mytool"), ""))

    def test_v_is_silent_for_unknown_names(self):
        self.shell.set("PATH", "")
        self.assertEqual(self.call("command", "-v", "nope"), (1, "", ""))
        self.assertEqual(self.sh("command -v nope || echo missing")[1], "missing\n")

    def test_capital_v_describes(self):
        self.shell.set("PATH", "")
        self.assertEqual(self.call("command", "-V", "cd", "nope"), (1, "cd is a shell builtin\n", "command: nope: not found\n"))

    def test_no_arguments(self):
        self.assertEqual(self.call("command"), (0, "", ""))
        self.assertEqual(self.call("command", "--", "echo", "x")[1], "x\n")


class BuiltinTests(ShellCase):
    def test_runs_a_builtin_directly(self):
        self.assertEqual(self.sh("builtin echo inside"), (0, "inside\n", ""))
        os.mkdir(self.path("inner"))
        self.sh("builtin cd inner")
        self.assertEqual(os.getcwd(), self.path("inner"))

    def test_rejects_programs(self):
        self.assertEqual(self.sh("builtin sh -c 'echo no'"), (1, "", "builtin: sh: not a shell builtin\n"))
        self.assertEqual(self.call("builtin"), (0, "", ""))


class EvalTests(ShellCase):
    def test_arguments_are_joined_and_run(self):
        self.assertEqual(self.sh("eval echo a ';' echo b"), (0, "a\nb\n", ""))

    def test_text_is_expanded_a_second_time(self):
        self.shell.set("NAME", "VALUE")
        self.shell.set("VALUE", "found")
        self.assertEqual(self.sh("eval echo \\$$NAME")[1], "found\n")

    def test_command_built_in_a_variable(self):
        self.sh("CMD='echo x | tr x y > out.txt'; eval \"$CMD\"")
        self.assertEqual(self.read_file("out.txt"), "y\n")

    def test_assignments_persist(self):
        self.sh("eval 'A=1; B=2'")
        self.assertEqual((self.shell.get("A"), self.shell.get("B")), ("1", "2"))

    def test_status_and_errors(self):
        self.assertEqual(self.sh("eval false")[0], 1)
        self.assertEqual(self.sh("eval")[0], 0)
        self.assertEqual(self.sh("eval 'echo a |'"), (2, "", "shell: syntax error: unexpected end of input\n"))
