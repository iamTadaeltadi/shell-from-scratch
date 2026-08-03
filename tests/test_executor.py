import os

from tests.capture import ShellCase


class ExternalCommandTests(ShellCase):
    def test_output_and_status(self):
        self.write_file("note.txt", "hello\n")
        self.assertEqual(self.sh("cat note.txt"), (0, "hello\n", ""))

    def test_failing_command_status(self):
        self.assertEqual(self.sh("sh -c 'exit 3'"), (3, "", ""))
        self.assertEqual(self.shell.status, 3)

    def test_arguments_are_passed_verbatim(self):
        self.assertEqual(self.sh("printf '%s|' 'a b' '' c")[1], "a b||c|")

    def test_only_exported_variables_reach_the_program(self):
        self.shell.set("PRIVATE", "no")
        self.shell.export("PUBLIC", "yes")
        self.assertEqual(self.sh("sh -c 'echo $PUBLIC-$PRIVATE'")[1], "yes-\n")

    def test_standard_input_is_inherited(self):
        self.assertEqual(self.sh("cat", stdin="typed\n")[1], "typed\n")

    def test_command_not_found(self):
        self.assertEqual(self.sh("nosuchprogram arg"), (127, "", "nosuchprogram: command not found\n"))

    def test_path_that_does_not_exist(self):
        self.assertEqual(self.sh("./missing"), (127, "", "./missing: No such file or directory\n"))

    def test_path_that_is_not_executable(self):
        self.write_file("data.txt", "x")
        os.mkdir(self.path("folder"))
        self.assertEqual(self.sh("./data.txt"), (126, "", "./data.txt: Permission denied\n"))
        self.assertEqual(self.sh("./folder"), (126, "", "./folder: Is a directory\n"))

    def test_program_by_relative_path(self):
        self.write_file("tool.sh", "#!/bin/sh\necho ran $1\n", mode=0o755)
        self.assertEqual(self.sh("./tool.sh now"), (0, "ran now\n", ""))

    def test_killed_program_reports_signal_status(self):
        self.assertEqual(self.sh("sh -c 'kill -TERM $$'")[0], 143)


class ExternalRedirectTests(ShellCase):
    def test_output_input_and_append(self):
        self.write_file("in.txt", "b\na\n")
        self.assertEqual(self.sh("sort < in.txt > out.txt"), (0, "", ""))
        self.sh("sort -r < in.txt >> out.txt")
        self.assertEqual(self.read_file("out.txt"), "a\nb\nb\na\n")

    def test_stderr_redirect(self):
        self.assertEqual(self.sh("cat missing.txt 2> err.txt")[1:], ("", ""))
        self.assertIn("missing.txt", self.read_file("err.txt"))

    def test_stderr_merged_into_stdout(self):
        status, output, error = self.sh("cat missing.txt 2>&1")
        self.assertIn("missing.txt", output)
        self.assertEqual(error, "")

    def test_here_string(self):
        self.assertEqual(self.sh("cat <<< 'one line'")[1], "one line\n")

    def test_redirect_failure_stops_the_command(self):
        status, output, error = self.sh("cat < missing.txt")
        self.assertEqual((status, output, error), (1, "", "missing.txt: No such file or directory\n"))


class SequenceTests(ShellCase):
    def test_commands_run_in_order(self):
        self.assertEqual(self.sh("printf a; printf b\nprintf c")[1], "abc")

    def test_status_is_the_last_one(self):
        self.assertEqual(self.sh("sh -c 'exit 2'; sh -c 'exit 0'")[0], 0)
        self.assertEqual(self.sh("sh -c 'exit 0'; sh -c 'exit 2'")[0], 2)

    def test_empty_source_keeps_the_previous_status(self):
        self.sh("sh -c 'exit 5'")
        self.assertEqual(self.sh("")[0], 5)

    def test_syntax_error(self):
        self.assertEqual(self.sh("printf a |"), (2, "", "shell: syntax error: unexpected end of input\n"))
        self.assertEqual(self.sh("; printf a"), (2, "", "shell: syntax error near unexpected token `;'\n"))


class BuiltinExecutionTests(ShellCase):
    def test_builtin_runs_inside_the_shell(self):
        os.mkdir(self.path("inner"))
        self.assertEqual(self.sh("cd inner; pwd"), (0, self.path("inner") + "\n", ""))
        self.assertEqual(os.getcwd(), self.path("inner"))

    def test_builtin_errors_are_printed_with_their_status(self):
        self.assertEqual(self.sh("cd nope"), (1, "", "cd: nope: No such file or directory\n"))

    def test_builtin_wins_over_a_program_with_the_same_name(self):
        self.write_file("bin/echo", "#!/bin/sh\necho program\n", mode=0o755)
        self.shell.set("PATH", self.path("bin") + os.pathsep + self.shell.get("PATH"))
        self.assertEqual(self.sh("echo builtin")[1], "builtin\n")

    def test_exit_stops_the_rest_of_the_line(self):
        from app.errors import ExitShell

        with self.assertRaises(ExitShell) as caught:
            self.sh("echo a > out.txt; exit 4; echo b >> out.txt")
        self.assertEqual(caught.exception.status, 4)
        self.assertEqual(self.read_file("out.txt"), "a\n")


class BuiltinRedirectTests(ShellCase):
    def test_every_builtin_can_be_redirected(self):
        self.assertEqual(self.sh("echo a > out.txt; pwd >> out.txt; type cd >> out.txt")[1], "")
        self.assertEqual(self.read_file("out.txt"), "a\n%s\ncd is a shell builtin\n" % self.root)

    def test_output_returns_to_the_terminal_afterwards(self):
        self.assertEqual(self.sh("echo hidden > out.txt; echo shown")[1], "shown\n")

    def test_error_output_of_a_builtin(self):
        self.assertEqual(self.sh("cd nope 2> err.txt"), (1, "", ""))
        self.assertEqual(self.read_file("err.txt"), "cd: nope: No such file or directory\n")

    def test_command_not_found_respects_redirects(self):
        self.assertEqual(self.sh("nosuchprogram 2> err.txt"), (127, "", ""))
        self.assertEqual(self.read_file("err.txt"), "nosuchprogram: command not found\n")

    def test_redirect_failure(self):
        self.assertEqual(self.sh("echo a > missing/out.txt"), (1, "", "missing/out.txt: No such file or directory\n"))

    def test_redirect_without_a_command_creates_the_file(self):
        self.assertEqual(self.sh("> empty.txt"), (0, "", ""))
        self.assertEqual(self.read_file("empty.txt"), "")

    def test_target_is_expanded(self):
        self.sh("echo a > ~/'my file.txt'")
        self.assertEqual(self.read_file("my file.txt"), "a\n")


class PipelineTests(ShellCase):
    def test_builtin_into_program(self):
        self.assertEqual(self.sh("echo piped | cat"), (0, "piped\n", ""))

    def test_several_programs(self):
        self.write_file("lines.txt", "b\nc\na\n")
        self.assertEqual(self.sh("cat lines.txt | sort | head -n 2")[1], "a\nb\n")

    def test_builtin_at_the_end(self):
        self.assertEqual(self.sh("cat /dev/null | type cd | cat")[1], "cd is a shell builtin\n")

    def test_status_comes_from_the_last_stage(self):
        self.assertEqual(self.sh("sh -c 'exit 3' | cat")[0], 0)
        self.assertEqual(self.sh("echo a | sh -c 'cat; exit 3'")[0], 3)

    def test_stages_run_in_subshells(self):
        os.mkdir(self.path("inner"))
        self.sh("cd inner | cat")
        self.assertEqual(os.getcwd(), self.root)

    def test_exit_only_leaves_its_own_stage(self):
        self.assertEqual(self.sh("exit 3 | cat; echo still here"), (0, "still here\n", ""))

    def test_large_output_does_not_block(self):
        self.write_file("big.txt", "x" * 300000)
        self.assertEqual(self.sh("cat big.txt | cat | wc -c")[1].strip(), "300000")

    def test_reader_that_stops_early(self):
        self.write_file("big.txt", "line\n" * 100000)
        self.assertEqual(self.sh("cat big.txt | head -n 1")[1], "line\n")

    def test_redirect_inside_a_stage(self):
        self.assertEqual(self.sh("echo a | cat > out.txt; cat missing 2> err.txt | cat")[1], "")
        self.assertEqual(self.read_file("out.txt"), "a\n")
        self.assertIn("missing", self.read_file("err.txt"))

    def test_unknown_command_in_a_stage(self):
        status, output, error = self.sh("nosuchprogram | cat")
        self.assertEqual((status, output), (0, ""))
        self.assertEqual(error, "nosuchprogram: command not found\n")

    def test_no_descriptors_leak(self):
        before = len(os.listdir("/dev/fd"))
        self.sh("echo a | cat | cat | cat")
        self.assertEqual(len(os.listdir("/dev/fd")), before)


class AndOrTests(ShellCase):
    def test_and_runs_the_right_side_on_success(self):
        self.assertEqual(self.sh("sh -c 'exit 0' && echo yes"), (0, "yes\n", ""))
        self.assertEqual(self.sh("sh -c 'exit 2' && echo no"), (2, "", ""))

    def test_or_runs_the_right_side_on_failure(self):
        self.assertEqual(self.sh("sh -c 'exit 2' || echo recovered"), (0, "recovered\n", ""))
        self.assertEqual(self.sh("sh -c 'exit 0' || echo no"), (0, "", ""))

    def test_chains_are_evaluated_left_to_right(self):
        self.assertEqual(self.sh("sh -c 'exit 1' && echo a || echo b")[1], "b\n")
        self.assertEqual(self.sh("sh -c 'exit 0' || echo a && echo b")[1], "b\n")
        self.assertEqual(self.sh("sh -c 'exit 1' || sh -c 'exit 1' || echo c")[1], "c\n")

    def test_pipeline_status_feeds_the_list(self):
        self.assertEqual(self.sh("echo a | sh -c 'cat >/dev/null; exit 1' || echo failed")[1], "failed\n")


class BackgroundTests(ShellCase):
    def finish(self, number=1):
        job = self.shell.jobs.jobs[number]
        return self.shell.jobs.wait(job)

    def test_background_command_becomes_a_job(self):
        self.assertEqual(self.sh("sleep 0.05 &"), (0, "", ""))
        job = self.shell.jobs.jobs[1]
        self.assertEqual(job.command, "sleep 0.05")
        self.assertEqual(self.shell.last_background, job.pid)
        self.assertEqual(self.finish(), 0)

    def test_the_shell_does_not_wait(self):
        self.assertEqual(self.sh("sleep 5 & echo next")[1], "next\n")
        job = self.shell.jobs.jobs[1]
        self.assertTrue(job.running)
        os.kill(job.pid, 15)
        self.assertEqual(self.finish(), 143)

    def test_job_number_and_pid_are_announced_when_interactive(self):
        self.shell.interactive = True
        status, output, error = self.sh("sleep 0.05 &")
        self.assertEqual(error, "[1] %d\n" % self.shell.jobs.jobs[1].pid)
        self.finish()

    def test_background_output_and_status(self):
        self.sh("sh -c 'echo done > out.txt; exit 3' &")
        self.assertEqual(self.finish(), 3)
        self.assertEqual(self.read_file("out.txt"), "done\n")

    def test_background_pipeline_and_list(self):
        self.sh("echo a | cat > one.txt & sh -c 'exit 1' || echo b > two.txt &")
        self.assertEqual((self.finish(1), self.finish(2)), (0, 0))
        self.assertEqual((self.read_file("one.txt"), self.read_file("two.txt")), ("a\n", "b\n"))

    def test_background_builtin_runs_in_a_subshell(self):
        os.mkdir(self.path("inner"))
        self.sh("cd inner &")
        self.finish()
        self.assertEqual(os.getcwd(), self.root)

    def test_stdin_is_detached_when_not_interactive(self):
        self.sh("cat > out.txt &", stdin="secret\n")
        self.finish()
        self.assertEqual(self.read_file("out.txt"), "")

    def test_jobs_lists_background_commands(self):
        self.sh("sleep 5 &")
        self.assertEqual(self.sh("jobs")[1], "[1]+  Running                 sleep 5 &\n")
        os.kill(self.shell.jobs.jobs[1].pid, 15)
        self.finish()


class VariableExecutionTests(ShellCase):
    def test_variables_reach_commands_and_redirect_targets(self):
        self.shell.set("WHO", "there")
        self.shell.set("TARGET", "out.txt")
        self.assertEqual(self.sh("echo hi $WHO > $TARGET")[1], "")
        self.assertEqual(self.read_file("out.txt"), "hi there\n")

    def test_command_name_can_come_from_a_variable(self):
        self.shell.set("CMD", "echo")
        self.assertEqual(self.sh("$CMD works")[1], "works\n")

    def test_expansion_errors_stop_the_command(self):
        self.assertEqual(self.sh("echo ${a.b}; echo next"), (0, "next\n", "${a.b}: bad substitution\n"))


class StatusParameterTests(ShellCase):
    def test_status_of_the_previous_command(self):
        self.assertEqual(self.sh("sh -c 'exit 3'; echo $?; echo $?")[1], "3\n0\n")

    def test_status_inside_and_or_lists(self):
        self.assertEqual(self.sh("sh -c 'exit 2' || echo failed with $?")[1], "failed with 2\n")

    def test_pid_stays_the_same_in_a_pipeline(self):
        self.assertEqual(self.sh("echo $$ | cat")[1], "%d\n" % os.getpid())

    def test_background_pid(self):
        self.sh("sleep 0.05 &")
        self.assertEqual(self.sh("echo $!")[1], "%d\n" % self.shell.jobs.jobs[1].pid)
        self.shell.jobs.wait(self.shell.jobs.jobs[1])


class CommandSubstitutionExecutionTests(ShellCase):
    def test_substitution_in_arguments_and_redirect_targets(self):
        self.assertEqual(self.sh("echo today is $(echo fine) > $(echo out).txt")[1], "")
        self.assertEqual(self.read_file("out.txt"), "today is fine\n")

    def test_error_output_is_not_captured(self):
        self.assertEqual(self.sh("echo [$(cd nope)]"), (0, "[]\n", "cd: nope: No such file or directory\n"))

    def test_status_parameter_is_not_changed_by_a_substitution(self):
        self.assertEqual(self.sh("sh -c 'exit 4'; echo $(echo x) $?")[1], "x 4\n")


class AssignmentTests(ShellCase):
    def test_assignment_sets_a_shell_variable(self):
        self.assertEqual(self.sh("GREETING=hello; echo $GREETING"), (0, "hello\n", ""))
        self.assertNotIn("GREETING", self.shell.environment())

    def test_value_is_expanded_but_not_split(self):
        self.shell.set("LIST", "a  b")
        self.sh("COPY=$LIST; HOME_DIR=~; BOTH=\"$LIST\"/'$x'; STAR=*")
        self.assertEqual(self.shell.get("COPY"), "a  b")
        self.assertEqual(self.shell.get("HOME_DIR"), self.root)
        self.assertEqual(self.shell.get("BOTH"), "a  b/$x")
        self.assertEqual(self.shell.get("STAR"), "*")

    def test_later_assignments_see_earlier_ones(self):
        self.sh("A=1 B=${A}2")
        self.assertEqual(self.shell.get("B"), "12")

    def test_empty_assignment(self):
        self.sh("EMPTY=")
        self.assertEqual(self.shell.get("EMPTY"), "")

    def test_assignment_from_command_substitution(self):
        self.assertEqual(self.sh("NOW=$(echo captured); echo [$NOW]")[1], "[captured]\n")

    def test_status_is_the_substitution_status(self):
        self.assertEqual(self.sh("X=$(sh -c 'exit 3')")[0], 3)
        self.assertEqual(self.sh("X=plain")[0], 0)

    def test_exported_variable_keeps_its_export(self):
        self.shell.export("SHARED", "old")
        self.sh("SHARED=new")
        self.assertEqual(self.shell.environment()["SHARED"], "new")

    def test_temporary_assignment_for_a_program(self):
        self.assertEqual(self.sh("TEMP=only sh -c 'echo $TEMP'; echo [$TEMP]")[1], "only\n[]\n")

    def test_temporary_assignment_does_not_change_existing_value(self):
        self.shell.set("KEEP", "original")
        self.assertEqual(self.sh("KEEP=changed sh -c 'echo $KEEP'; echo $KEEP")[1], "changed\noriginal\n")
        self.assertNotIn("KEEP", self.shell.environment())

    def test_temporary_assignment_for_a_builtin(self):
        self.assertEqual(self.sh("HOME=/ cd; pwd; echo $HOME")[1], "/\n%s\n" % self.root)

    def test_arguments_are_expanded_before_the_temporary_value(self):
        self.shell.set("V", "old")
        self.assertEqual(self.sh("V=new echo $V")[1], "old\n")

    def test_assignment_with_redirect_only(self):
        self.assertEqual(self.sh("X=1 > made.txt"), (0, "", ""))
        self.assertEqual((self.shell.get("X"), self.read_file("made.txt")), ("1", ""))

    def test_path_assignment_affects_lookup(self):
        self.write_file("bin/hello", "#!/bin/sh\necho hi\n", mode=0o755)
        self.assertEqual(self.sh("PATH=%s:$PATH; hello" % self.path("bin"))[1], "hi\n")


class RunArgvTests(ShellCase):
    def test_runs_builtins_and_programs_from_a_list(self):
        from tests.capture import captured

        with captured() as result:
            first = self.shell.executor.run_argv(["echo", "a b"])
            second = self.shell.executor.run_argv(["sh", "-c", "echo $0; exit 2", "name"])
        self.assertEqual((first, second, result.out), (0, 2, "a b\nname\n"))

    def test_executor_is_created_once(self):
        self.assertIs(self.shell.executor, self.shell.executor)
