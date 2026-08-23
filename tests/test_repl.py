from app.repl import Repl, is_complete
from tests.capture import ShellCase, captured


class Script:
    def __init__(self, *lines):
        self.lines = list(lines)
        self.prompts = []

    def __call__(self, prompt):
        self.prompts.append(prompt)
        if not self.lines:
            raise EOFError
        line = self.lines.pop(0)
        if isinstance(line, BaseException):
            raise line
        return line


class ReplTests(ShellCase):
    def session(self, *lines):
        script = Script(*lines)
        with captured() as result:
            status = Repl(self.shell, script).run()
        return status, result.out, result.err, script.prompts

    def test_runs_each_line_until_end_of_input(self):
        status, output, _, prompts = self.session("echo one", "echo two")
        self.assertEqual((status, output), (0, "one\ntwo\n"))
        self.assertEqual(prompts, ["$ ", "$ ", "$ "])

    def test_exit_ends_the_session_with_its_status(self):
        status, output, _, prompts = self.session("echo one", "exit 3", "echo two")
        self.assertEqual((status, output), (3, "one\n"))
        self.assertEqual(len(prompts), 2)

    def test_status_at_end_of_input_is_the_last_status(self):
        self.assertEqual(self.session("sh -c 'exit 4'")[0], 4)

    def test_lines_are_recorded_in_history(self):
        self.session("echo one", "", "history")
        self.assertEqual(self.shell.history.entries, ["echo one", "history"])

    def test_unfinished_command_continues_on_the_next_line(self):
        status, output, _, prompts = self.session("echo 'a", "b' |", "cat")
        self.assertEqual(output, "a\nb\n")
        self.assertEqual(prompts, ["$ ", "> ", "> ", "$ "])
        self.assertEqual(self.shell.history.entries, ["echo 'a\nb' |\ncat"])

    def test_syntax_error_does_not_end_the_session(self):
        status, output, error, _ = self.session("echo a ) b", "echo next")
        self.assertEqual(output, "next\n")
        self.assertEqual(error, "shell: syntax error near unexpected token `)'\n")

    def test_end_of_input_inside_an_unfinished_command(self):
        status, _, error, _ = self.session("echo 'open")
        self.assertEqual(status, 2)
        self.assertIn("unexpected end of input", error)

    def test_interrupt_starts_a_fresh_prompt(self):
        status, output, _, prompts = self.session(KeyboardInterrupt(), "echo after")
        self.assertEqual(output, "\nafter\n")

    def test_finished_jobs_are_announced_before_the_prompt(self):
        status, output, error, _ = self.session("sh -c 'exit 0' &", "sleep 0.3", "echo after")
        self.assertEqual(output, "after\n")
        self.assertEqual(error, "[1]+  Done                    sh -c 'exit 0'\n")


class CompletenessTests(ShellCase):
    def test_complete_and_incomplete_sources(self):
        self.assertTrue(is_complete("echo a"))
        self.assertTrue(is_complete("echo a ) b"))
        self.assertFalse(is_complete("echo 'a"))
        self.assertFalse(is_complete("echo a &&"))


class InterruptTests(ShellCase):
    def test_interrupted_command_returns_to_the_prompt(self):
        import os
        import signal

        self.shell.set("PARENT", str(os.getpid()))
        script = Script("sh -c 'kill -INT $PARENT; kill -INT $$; sleep 5'", "echo status $?")
        with captured() as result:
            status = Repl(self.shell, script).run()
        self.assertEqual(result.out, "status 130\n")
        self.assertEqual(signal.getsignal(signal.SIGINT), signal.default_int_handler)

    def test_interrupt_stops_a_shell_loop(self):
        import os

        self.shell.set("PARENT", str(os.getpid()))
        script = Script("n=0; while true; do n=$((n + 1)); [ $n -eq 3 ] && kill -INT $PARENT; done", "echo stopped at $n")
        with captured() as result:
            Repl(self.shell, script).run()
        self.assertEqual(result.out, "stopped at 3\n")
