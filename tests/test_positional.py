from tests.test_expand import ExpansionCase


class PositionalExpansionTests(ExpansionCase):
    def setUp(self):
        super().setUp()
        self.shell.positional = ["first", "second arg", "third"]

    def test_numbered_parameters(self):
        self.assertEqual(self.words('echo $1 "$2" $3 [$4]'), ["echo", "first", "second arg", "third", "[]"])

    def test_two_digit_numbers_need_braces(self):
        self.shell.positional = [str(number) for number in range(1, 13)]
        self.assertEqual(self.words("echo ${10} ${12} $10"), ["echo", "10", "12", "10"])

    def test_count(self):
        self.assertEqual(self.words("echo $# ${#}"), ["echo", "3", "3"])
        self.shell.positional = []
        self.assertEqual(self.words("echo $#"), ["echo", "0"])

    def test_quoted_at_keeps_each_argument(self):
        self.assertEqual(self.words('printf "$@"'), ["printf", "first", "second arg", "third"])

    def test_quoted_at_joins_neighbouring_text_to_the_edges(self):
        self.assertEqual(self.words('echo "<$@>"'), ["echo", "<first", "second arg", "third>"])

    def test_quoted_star_is_one_word(self):
        self.assertEqual(self.words('echo "$*"'), ["echo", "first second arg third"])
        self.shell.set("IFS", ":")
        self.assertEqual(self.words('echo "$*"'), ["echo", "first:second arg:third"])

    def test_unquoted_forms_are_split_again(self):
        self.assertEqual(self.words("echo $@"), ["echo", "first", "second", "arg", "third"])
        self.assertEqual(self.words("echo $*"), ["echo", "first", "second", "arg", "third"])

    def test_no_arguments(self):
        self.shell.positional = []
        self.assertEqual(self.words('echo "$@" $@ $* end'), ["echo", "end"])
        self.assertEqual(self.words('echo "$*" "a$@b"'), ["echo", "", "ab"])

    def test_empty_arguments_survive_quoted_at(self):
        self.shell.positional = ["", "x", ""]
        self.assertEqual(self.words('echo "$@"'), ["echo", "", "x", ""])
        self.assertEqual(self.words("echo $@"), ["echo", "x"])

    def test_defaults_and_trimming(self):
        self.assertEqual(self.words("echo ${1:-none} ${4:-none} ${1#fir} ${#1}"), ["echo", "first", "none", "st", "5"])
        self.assertEqual(self.words("echo ${@:+some} ${*:-none}"), ["echo", "some", "first", "second", "arg", "third"])

    def test_in_arithmetic_and_assignment(self):
        self.shell.positional = ["4", "5"]
        self.assertEqual(self.words("echo $(($1 * $2)) $(($# + 1))"), ["echo", "20", "3"])
        self.sh('ALL="$@"; STAR=$*')
        self.assertEqual((self.shell.get("ALL"), self.shell.get("STAR")), ("4 5", "4 5"))


class FunctionArgumentTests(ExpansionCase):
    def test_arguments_become_positional_parameters(self):
        self.assertEqual(self.sh("show() { echo $# $1 $2; }; show a 'b c'")[1], "2 a b c\n")

    def test_outer_parameters_return_after_the_call(self):
        self.shell.positional = ["outer"]
        self.assertEqual(self.sh("f() { echo in:$1; }; f inner; echo out:$1")[1], "in:inner\nout:outer\n")

    def test_forwarding_arguments(self):
        self.assertEqual(self.sh("count() { echo $#; }; wrap() { count \"$@\"; count $@; }; wrap 'a b' c")[1], "2\n3\n")

    def test_for_without_a_list_uses_the_arguments(self):
        self.assertEqual(self.sh("each() { for item; do echo [$item]; done; }; each x 'y z'")[1], "[x]\n[y z]\n")

    def test_zero_stays_the_shell_name(self):
        self.assertEqual(self.sh("f() { echo $0; }; f arg")[1], "shell\n")


class ShiftTests(ExpansionCase):
    def setUp(self):
        super().setUp()
        self.shell.positional = ["a", "b", "c", "d"]

    def test_drops_the_first_argument(self):
        self.assertEqual(self.sh("shift; echo $# $1")[1], "3 b\n")

    def test_count(self):
        self.assertEqual(self.sh("shift 3; echo $@")[1], "d\n")
        self.assertEqual(self.call("shift", "0"), (0, "", ""))

    def test_too_many_fails_without_changing_anything(self):
        self.assertEqual(self.call("shift", "5"), (1, "", ""))
        self.assertEqual(self.shell.positional, ["a", "b", "c", "d"])

    def test_bad_arguments(self):
        self.assertEqual(self.call("shift", "x"), (1, "", "shift: x: numeric argument required"))
        self.assertEqual(self.call("shift", "1", "2"), (1, "", "shift: too many arguments"))

    def test_loop_over_arguments(self):
        self.assertEqual(self.sh("while [ $# -gt 0 ]; do echo $1; shift; done")[1], "a\nb\nc\nd\n")

    def test_shift_inside_a_function_only_touches_its_arguments(self):
        self.assertEqual(self.sh("f() { shift; echo $1; }; f x y; echo $1")[1], "y\na\n")


class SetTests(ExpansionCase):
    def test_replaces_the_arguments(self):
        self.assertEqual(self.sh("set -- one 'two words'; echo $# \"$2\"")[1], "2 two words\n")
        self.assertEqual(self.sh("set x y z; echo $3")[1], "z\n")

    def test_double_dash_alone_clears_them(self):
        self.shell.positional = ["a"]
        self.sh("set --")
        self.assertEqual(self.shell.positional, [])

    def test_arguments_may_start_with_a_dash_after_double_dash(self):
        self.sh("set -- -n value")
        self.assertEqual(self.shell.positional, ["-n", "value"])

    def test_without_arguments_lists_variables(self):
        self.shell.variables = {"B": "two words", "A": "1"}
        self.assertEqual(self.call("set"), (0, "A=1\nB='two words'\n", ""))

    def test_splitting_a_value_into_arguments(self):
        self.assertEqual(self.sh("line='10 20 30'; set -- $line; echo $(($1 + $2 + $3))")[1], "60\n")
