from tests.capture import ShellCase


class EchoTests(ShellCase):
    def test_arguments_are_joined_by_spaces(self):
        self.assertEqual(self.call("echo", "a", "b  c"), (0, "a b  c\n", ""))

    def test_no_arguments(self):
        self.assertEqual(self.call("echo"), (0, "\n", ""))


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
