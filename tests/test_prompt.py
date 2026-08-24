import os
import socket

from app.prompt import continuation, primary
from app.repl import Repl
from tests.capture import ShellCase, captured
from tests.test_repl import Script


class PromptTests(ShellCase):
    def prompt(self, template):
        self.shell.set("PS1", template)
        return primary(self.shell)

    def test_defaults(self):
        self.assertEqual(primary(self.shell), "$ ")
        self.assertEqual(continuation(self.shell), "> ")

    def test_plain_text(self):
        self.assertEqual(self.prompt("shell> "), "shell> ")
        self.assertEqual(self.prompt(""), "")

    def test_user_and_host(self):
        self.shell.set("USER", "ada")
        self.assertEqual(self.prompt("\\u@\\h "), "ada@%s " % socket.gethostname().split(".")[0])
        self.assertEqual(self.prompt("\\H"), socket.gethostname())

    def test_working_directory(self):
        self.assertEqual(self.prompt("\\w \\W"), "~ ~")
        os.makedirs(self.path("projects/demo"))
        os.chdir(self.path("projects/demo"))
        self.assertEqual(self.prompt("\\w|\\W"), "~/projects/demo|demo")
        os.chdir("/")
        self.assertEqual(self.prompt("\\w|\\W"), "/|/")

    def test_dollar_or_hash(self):
        self.assertEqual(self.prompt("\\$ "), "# " if os.geteuid() == 0 else "$ ")

    def test_control_characters(self):
        self.assertEqual(self.prompt("a\\nb\\e[0m\\033[1m\\[x\\]"), "a\nb\x1b[0m\x1b[1m\x01x\x02")

    def test_counters(self):
        self.shell.history.add("one")
        self.assertEqual(self.prompt("\\! \\j"), "2 0")

    def test_time(self):
        self.assertRegex(self.prompt("\\t"), r"^\d\d:\d\d:\d\d$")

    def test_backslashes(self):
        self.assertEqual(self.prompt("a\\\\b \\q"), "a\\b \\q")

    def test_variables_and_substitutions_are_expanded_each_time(self):
        self.shell.set("PS1", "[$?] $(echo sub) ${NAME:-nobody}> ")
        self.shell.status = 3
        self.assertEqual(primary(self.shell), "[3] sub nobody> ")
        self.shell.status = 0
        self.shell.set("NAME", "ada")
        self.assertEqual(primary(self.shell), "[0] sub ada> ")

    def test_continuation_prompt(self):
        self.shell.set("PS2", "... ")
        self.assertEqual(continuation(self.shell), "... ")

    def test_repl_uses_the_prompts(self):
        script = Script("PS1='ready> '; PS2='more> '", "echo 'a", "b'")
        with captured():
            Repl(self.shell, script).run()
        self.assertEqual(script.prompts, ["$ ", "ready> ", "more> ", "ready> "])
