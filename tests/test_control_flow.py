from app.errors import IncompleteInput
from app.nodes import Negated, Pipeline
from app.parser import parse
from tests.capture import ShellCase
from tests.test_parser import cmd, one


class NegationTests(ShellCase):
    def test_parse(self):
        self.assertEqual(one("! a"), Negated(cmd("a")))
        self.assertEqual(one("! a | b"), Negated(Pipeline([cmd("a"), cmd("b")])))
        self.assertEqual(one("echo !"), cmd("echo", "!"))
        with self.assertRaises(IncompleteInput):
            parse("!")

    def test_status_is_inverted(self):
        self.assertEqual(self.sh("! true")[0], 1)
        self.assertEqual(self.sh("! false")[0], 0)
        self.assertEqual(self.sh("! sh -c 'exit 7'")[0], 0)

    def test_applies_to_the_whole_pipeline(self):
        self.assertEqual(self.sh("! echo a | sh -c 'cat > /dev/null; exit 1'")[0], 0)

    def test_in_lists(self):
        self.assertEqual(self.sh("! false && echo yes; ! true || echo no")[1], "yes\nno\n")

    def test_double_negation(self):
        self.assertEqual(self.sh("! ! false")[0], 1)


class GroupTests(ShellCase):
    def test_parse(self):
        from app.nodes import Group, Sequence

        self.assertEqual(one("{ a; b; }"), Group(Sequence([(cmd("a"), False), (cmd("b"), False)])))
        self.assertEqual(one("{\n a\n}"), Group(Sequence([(cmd("a"), False)])))
        self.assertEqual(one("echo { }"), cmd("echo", "{", "}"))

    def test_incomplete_and_invalid(self):
        from app.errors import ShellSyntaxError

        for source in ("{ a;", "{", "{ a; b"):
            with self.subTest(source=source):
                with self.assertRaises(IncompleteInput):
                    parse(source)
        with self.assertRaises(ShellSyntaxError) as caught:
            parse("{ }")
        self.assertEqual(caught.exception.message, "syntax error near unexpected token `}'")

    def test_commands_run_in_the_current_shell(self):
        self.assertEqual(self.sh("{ X=inside; echo a; }; echo $X"), (0, "a\ninside\n", ""))

    def test_redirect_applies_to_every_command(self):
        self.assertEqual(self.sh("{ echo one; echo two; cat missing; } > out.txt 2> err.txt")[1], "")
        self.assertEqual(self.read_file("out.txt"), "one\ntwo\n")
        self.assertIn("missing", self.read_file("err.txt"))

    def test_group_in_a_pipeline_and_list(self):
        self.assertEqual(self.sh("{ echo b; echo a; } | sort")[1], "a\nb\n")
        self.assertEqual(self.sh("false || { echo recovered; true; } && echo ok")[1], "recovered\nok\n")

    def test_status_is_the_last_command(self):
        self.assertEqual(self.sh("{ true; false; }")[0], 1)

    def test_nested_groups(self):
        self.assertEqual(self.sh("{ { echo deep; } }")[1], "deep\n")

    def test_input_redirect(self):
        self.write_file("in.txt", "first\nsecond\n")
        self.assertEqual(self.sh("{ read a; read b; echo $b $a; } < in.txt")[1], "second first\n")

    def test_background_group(self):
        self.sh("{ echo a; echo b; } > out.txt &")
        self.shell.jobs.wait(self.shell.jobs.jobs[1])
        self.assertEqual(self.read_file("out.txt"), "a\nb\n")


class SubshellTests(ShellCase):
    def test_parse(self):
        from app.nodes import Sequence, Subshell

        self.assertEqual(one("(a; b)"), Subshell(Sequence([(cmd("a"), False), (cmd("b"), False)])))
        with self.assertRaises(IncompleteInput):
            parse("(a; b")

    def test_changes_do_not_leak_out(self):
        import os

        os.mkdir(self.path("inner"))
        self.assertEqual(self.sh("X=outer; (X=inner; cd inner; echo $X; pwd); echo $X; pwd")[1], "inner\n%s\nouter\n%s\n" % (self.path("inner"), self.root))

    def test_status_and_exit(self):
        self.assertEqual(self.sh("(exit 4); echo $?; (false) || echo failed")[1], "4\nfailed\n")

    def test_redirect_and_pipeline(self):
        self.assertEqual(self.sh("(echo b; echo a) | sort > out.txt; (cat out.txt; echo c) 2>&1")[1], "a\nb\nc\n")

    def test_nested(self):
        self.assertEqual(self.sh("( (echo deep) )")[1], "deep\n")

    def test_inside_command_substitution(self):
        self.assertEqual(self.sh("echo $( (echo a); echo b)")[1], "a b\n")

    def test_background_subshell(self):
        self.sh("(sleep 0.05; echo late > out.txt) &")
        self.shell.jobs.wait(self.shell.jobs.jobs[1])
        self.assertEqual(self.read_file("out.txt"), "late\n")


class IfTests(ShellCase):
    def test_parse(self):
        from app.nodes import If

        node = one("if a; then b; elif c; then d; else e; fi")
        self.assertIsInstance(node, If)
        self.assertEqual(len(node.clauses), 2)
        self.assertEqual(node.otherwise.items, [(cmd("e"), False)])
        self.assertIsNone(one("if a; then b; fi").otherwise)

    def test_incomplete_and_invalid(self):
        from app.errors import ShellSyntaxError

        for source in ("if a", "if a; then", "if a; then b", "if a; then b; else", "if a; then b; elif c"):
            with self.subTest(source=source):
                with self.assertRaises(IncompleteInput):
                    parse(source)
        for source, token in (("if a; fi", "fi"), ("if; then b; fi", ";"), ("if a; then fi", "fi"), ("then", "then"), ("fi", "fi"), ("a; }", "}")):
            with self.subTest(source=source):
                with self.assertRaises(ShellSyntaxError) as caught:
                    parse(source)
                self.assertEqual(caught.exception.message, "syntax error near unexpected token `%s'" % token)

    def test_branches(self):
        self.assertEqual(self.sh("if true; then echo yes; else echo no; fi")[1], "yes\n")
        self.assertEqual(self.sh("if false; then echo yes; else echo no; fi")[1], "no\n")
        self.assertEqual(self.sh("if false; then echo a; elif true; then echo b; else echo c; fi")[1], "b\n")
        self.assertEqual(self.sh("if false; then echo a; elif false; then echo b; else echo c; fi")[1], "c\n")

    def test_status(self):
        self.assertEqual(self.sh("if false; then echo a; fi"), (0, "", ""))
        self.assertEqual(self.sh("if true; then false; fi")[0], 1)
        self.assertEqual(self.sh("if false; then true; else sh -c 'exit 3'; fi")[0], 3)

    def test_condition_is_a_command_list(self):
        self.write_file("file.txt", "needle\n")
        self.assertEqual(self.sh("if echo checking; [ -f file.txt ] && grep -q needle file.txt; then echo found; fi")[1], "checking\nfound\n")

    def test_multiple_lines(self):
        source = "if [ 1 -lt 2 ]\nthen\n  echo smaller\n  echo done\nfi\n"
        self.assertEqual(self.sh(source)[1], "smaller\ndone\n")

    def test_nested(self):
        self.assertEqual(self.sh("if true; then if false; then echo a; else echo b; fi; fi")[1], "b\n")

    def test_redirect_and_pipeline(self):
        self.assertEqual(self.sh("if true; then echo a; echo b; fi > out.txt; if true; then echo c; fi | cat")[1], "c\n")
        self.assertEqual(self.read_file("out.txt"), "a\nb\n")

    def test_keywords_are_ordinary_words_elsewhere(self):
        self.assertEqual(self.sh("echo if then else fi")[1], "if then else fi\n")


class LoopTests(ShellCase):
    def test_parse(self):
        from app.nodes import Loop

        node = one("while a; do b; done")
        self.assertEqual((type(node), node.until), (Loop, False))
        self.assertTrue(one("until a; do b; done").until)
        for source in ("while a", "while a; do", "while a; do b", "until a; do b;"):
            with self.subTest(source=source):
                with self.assertRaises(IncompleteInput):
                    parse(source)

    def test_while_counts(self):
        self.assertEqual(self.sh("i=0; while [ $i -lt 3 ]; do echo $i; i=$((i + 1)); done")[1], "0\n1\n2\n")

    def test_until_counts(self):
        self.assertEqual(self.sh("i=3; until [ $i -eq 0 ]; do echo $i; i=$((i - 1)); done")[1], "3\n2\n1\n")

    def test_body_may_never_run(self):
        self.assertEqual(self.sh("while false; do echo never; done"), (0, "", ""))

    def test_status_is_the_last_body_status(self):
        self.assertEqual(self.sh("n=0; while [ $n -lt 1 ]; do n=1; sh -c 'exit 5'; done")[0], 5)

    def test_reading_lines_from_a_file(self):
        self.write_file("names.txt", "ada\ngrace\nlinus\n")
        self.assertEqual(self.sh("while read name; do echo hello $name; done < names.txt")[1], "hello ada\nhello grace\nhello linus\n")

    def test_reading_from_a_pipeline(self):
        self.assertEqual(self.sh("printf 'a\\nb\\n' | while read line; do echo [$line]; done")[1], "[a]\n[b]\n")

    def test_output_redirect_covers_the_whole_loop(self):
        self.sh("i=0; while [ $i -lt 2 ]; do echo line $i; i=$((i + 1)); done > out.txt")
        self.assertEqual(self.read_file("out.txt"), "line 0\nline 1\n")

    def test_nested_loops(self):
        source = "a=0; while [ $a -lt 2 ]; do b=0; while [ $b -lt 2 ]; do echo $a$b; b=$((b + 1)); done; a=$((a + 1)); done"
        self.assertEqual(self.sh(source)[1], "00\n01\n10\n11\n")


class BreakContinueTests(ShellCase):
    def test_break_leaves_the_loop(self):
        self.assertEqual(self.sh("i=0; while true; do i=$((i + 1)); if [ $i -eq 3 ]; then break; fi; echo $i; done; echo end")[1], "1\n2\nend\n")

    def test_continue_skips_the_rest_of_the_body(self):
        self.assertEqual(self.sh("i=0; while [ $i -lt 4 ]; do i=$((i + 1)); [ $i -eq 2 ] && continue; echo $i; done")[1], "1\n3\n4\n")

    def test_levels(self):
        source = "a=0; while [ $a -lt 3 ]; do a=$((a + 1)); b=0; while true; do b=$((b + 1)); %s; echo $a$b; done; echo outer$a; done"
        self.assertEqual(self.sh(source % "[ $b -eq 2 ] && break")[1], "11\nouter1\n21\nouter2\n31\nouter3\n")
        self.assertEqual(self.sh("a=0; " + source % "[ $b -eq 2 ] && break 2")[1], "11\n")
        self.assertEqual(self.sh("a=0; " + source % "[ $b -eq 2 ] && continue 2")[1], "11\n21\n31\n")

    def test_level_larger_than_the_nesting(self):
        self.assertEqual(self.sh("while true; do break 5; done; echo out")[1], "out\n")

    def test_status_after_break(self):
        self.assertEqual(self.sh("while true; do false; break; done")[0], 0)

    def test_outside_a_loop(self):
        self.assertEqual(self.sh("break; echo next"), (0, "next\n", "break: only meaningful in a `for', `while', or `until' loop\n"))
        self.assertEqual(self.sh("continue")[2], "continue: only meaningful in a `for', `while', or `until' loop\n")

    def test_bad_arguments(self):
        self.assertEqual(self.sh("while true; do break 0 || break; done")[2], "break: 0: loop count out of range\n")
        self.assertEqual(self.sh("while true; do break x || break; done")[2], "break: x: loop count out of range\n")
        self.assertEqual(self.sh("while true; do break 1 2 || break; done")[2], "break: too many arguments\n")

    def test_break_inside_a_pipeline_stage_stays_there(self):
        self.assertEqual(self.sh("n=0; while [ $n -lt 2 ]; do n=$((n + 1)); break | cat; echo $n; done")[1], "1\n2\n")

    def test_break_in_eval_and_source(self):
        self.write_file("stop.sh", "break\n")
        self.assertEqual(self.sh("while true; do eval break; done; while true; do source stop.sh; done; echo ok")[1], "ok\n")


class ForTests(ShellCase):
    def test_parse(self):
        from app.errors import ShellSyntaxError
        from app.nodes import For
        from tests.test_parser import word

        node = one("for x in a b; do echo $x; done")
        self.assertEqual((type(node), node.name, node.words), (For, "x", [word("a"), word("b")]))
        self.assertEqual(one("for x in; do a; done").words, [])
        self.assertIsNone(one("for x; do a; done").words)
        self.assertIsNone(one("for x do a; done").words)
        self.assertEqual(one("for x in a b\ndo\na\ndone").words, [word("a"), word("b")])
        for source in ("for", "for x", "for x in a", "for x in a; do", "for x in a; do b"):
            with self.subTest(source=source):
                with self.assertRaises(IncompleteInput):
                    parse(source)
        with self.assertRaises(ShellSyntaxError) as caught:
            parse("for 1x in a; do b; done")
        self.assertEqual(caught.exception.message, "`1x': not a valid identifier")

    def test_iterates_over_words(self):
        self.assertEqual(self.sh("for name in ada grace linus; do echo hi $name; done")[1], "hi ada\nhi grace\nhi linus\n")

    def test_words_are_expanded(self):
        self.shell.set("LIST", "x y")
        for name in ("b.txt", "a.txt"):
            self.write_file(name, "")
        self.assertEqual(self.sh("for item in $LIST \"$LIST\" *.txt {1..2}; do echo [$item]; done")[1], "[x]\n[y]\n[x y]\n[a.txt]\n[b.txt]\n[1]\n[2]\n")

    def test_empty_list_runs_nothing(self):
        self.assertEqual(self.sh("for x in $NOTHING; do echo never; done; echo after"), (0, "after\n", ""))

    def test_variable_keeps_its_last_value(self):
        self.sh("for x in 1 2 3; do true; done")
        self.assertEqual(self.shell.get("x"), "3")

    def test_break_and_continue(self):
        self.assertEqual(self.sh("for x in 1 2 3 4; do [ $x = 2 ] && continue; [ $x = 4 ] && break; echo $x; done")[1], "1\n3\n")

    def test_nested_with_break_levels(self):
        self.assertEqual(self.sh("for a in 1 2; do for b in x y; do [ $b = y ] && continue 2; echo $a$b; done; done")[1], "1x\n2x\n")

    def test_redirect_and_pipeline(self):
        self.assertEqual(self.sh("for x in b a c; do echo $x; done | sort > out.txt; cat out.txt")[1], "a\nb\nc\n")

    def test_command_substitution_list(self):
        self.write_file("list.txt", "one\ntwo\n")
        self.assertEqual(self.sh("for line in $(cat list.txt); do echo \"<$line>\"; done")[1], "<one>\n<two>\n")


class CaseTests(ShellCase):
    def test_parse(self):
        from app.nodes import Case
        from tests.test_parser import word

        node = one("case $x in a|b) one;; (c) two;; *) three; four;; esac")
        self.assertIsInstance(node, Case)
        self.assertEqual([patterns for patterns, _ in node.arms], [[word("a"), word("b")], [word("c")], [word("*")]])
        self.assertEqual(len(node.arms[2][1].items), 2)
        self.assertEqual(one("case x in esac").arms, [])
        self.assertEqual(len(one("case x in\n a)\n  one\n  ;;\n b) two\nesac").arms), 2)
        for source in ("case x", "case x in", "case x in a)", "case x in a) b;;"):
            with self.subTest(source=source):
                with self.assertRaises(IncompleteInput):
                    parse(source)

    def run_case(self, value):
        self.shell.set("value", value)
        source = "case $value in start|begin) echo starting;; st*) echo other-st;; [0-9]) echo digit;; ?) echo single;; *) echo unknown;; esac"
        return self.sh(source)[1]

    def test_first_matching_arm_runs(self):
        self.assertEqual(self.run_case("start"), "starting\n")
        self.assertEqual(self.run_case("begin"), "starting\n")
        self.assertEqual(self.run_case("stop"), "other-st\n")
        self.assertEqual(self.run_case("7"), "digit\n")
        self.assertEqual(self.run_case("x"), "single\n")
        self.assertEqual(self.run_case("anything else"), "unknown\n")

    def test_no_match(self):
        self.assertEqual(self.sh("case x in y) echo no;; esac"), (0, "", ""))

    def test_status(self):
        self.assertEqual(self.sh("false; case x in x) ;; esac")[0], 0)
        self.assertEqual(self.sh("case x in x) sh -c 'exit 4';; esac")[0], 4)

    def test_quoted_patterns_are_literal(self):
        self.assertEqual(self.sh("case 'a*' in 'a*') echo exact;; esac; case abc in 'a*') echo wrong;; a*) echo glob;; esac")[1], "exact\nglob\n")

    def test_patterns_are_expanded(self):
        self.shell.set("want", "blue")
        self.assertEqual(self.sh("case blue in $want) echo match;; esac; case ~ in $HOME) echo home;; esac")[1], "match\nhome\n")

    def test_subject_is_not_split(self):
        self.shell.set("text", "two words")
        self.assertEqual(self.sh("case $text in 'two words') echo whole;; esac")[1], "whole\n")

    def test_option_parsing_idiom(self):
        source = "for arg in -v --name file.txt; do case $arg in -v|--verbose) echo verbose;; --*) echo long ${arg#--};; *) echo file $arg;; esac; done"
        self.assertEqual(self.sh(source)[1], "verbose\nlong name\nfile file.txt\n")

    def test_redirect(self):
        self.sh("case a in a) echo one; echo two;; esac > out.txt")
        self.assertEqual(self.read_file("out.txt"), "one\ntwo\n")
