import os

from tests.helpers import ShellProcessCase


class CdTests(ShellProcessCase):
    def test_cd_to_an_absolute_path(self):
        os.mkdir(self.path("inner"))
        self.assertEqual(self.lines("cd %s" % self.path("inner"), "pwd"), [self.path("inner")])

    def test_cd_to_a_relative_path(self):
        os.makedirs(self.path("a/b"))
        self.assertEqual(self.lines("cd a/b", "pwd", "cd ..", "pwd"), [self.path("a/b"), self.path("a")])

    def test_cd_home(self):
        os.mkdir(self.path("inner"))
        self.assertEqual(self.lines("cd inner", "cd ~", "pwd"), [self.cwd])

    def test_cd_to_a_missing_directory(self):
        self.assertEqual(self.lines("cd /no/such/dir", "pwd"), ["cd: /no/such/dir: No such file or directory", self.cwd])


class TypeTests(ShellProcessCase):
    def test_builtins(self):
        for name in ("echo", "exit", "type", "pwd", "history", "jobs"):
            with self.subTest(name=name):
                self.assertEqual(self.lines("type " + name), ["%s is a shell builtin" % name])

    def test_program_on_the_path(self):
        os.mkdir(self.path("bin"))
        self.write_file("bin/mytool", "#!/bin/sh\necho tool\n")
        os.chmod(self.path("bin/mytool"), 0o755)
        env = {"PATH": self.path("bin") + os.pathsep + self.env["PATH"]}
        self.assertEqual(self.lines("type mytool", "mytool", env=env), ["mytool is " + self.path("bin/mytool"), "tool"])

    def test_files_that_are_not_executable_are_skipped(self):
        os.mkdir(self.path("bin"))
        self.write_file("bin/mytool", "data\n")
        env = {"PATH": self.path("bin")}
        self.assertEqual(self.lines("type mytool", env=env), ["mytool: not found"])

    def test_unknown_name(self):
        self.assertEqual(self.lines("type nosuchprogram"), ["nosuchprogram: not found"])
