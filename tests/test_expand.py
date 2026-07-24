import os

from app.expand import expand_single, expand_words
from app.parser import parse
from tests.capture import ShellCase


class ExpansionCase(ShellCase):
    def words(self, source):
        ((node, _),) = parse(source).items
        return expand_words(self.shell, node.words)


class QuoteRemovalTests(ExpansionCase):
    def test_parts_are_joined(self):
        self.assertEqual(self.words("echo a'b c'\"d\"\\ e"), ["echo", "ab cd e"])

    def test_empty_quotes_stay_as_an_empty_argument(self):
        self.assertEqual(self.words("echo '' \"\""), ["echo", "", ""])

    def test_single_word(self):
        ((node, _),) = parse("'a b'c").items
        self.assertEqual(expand_single(self.shell, node.words[0]), "a bc")


class TildeTests(ExpansionCase):
    def test_tilde_alone_and_with_a_path(self):
        self.assertEqual(self.words("cd ~ ~/docs"), ["cd", self.root, self.root + "/docs"])

    def test_quoted_tilde_is_literal(self):
        self.assertEqual(self.words("echo '~' \"~/x\" \\~"), ["echo", "~", "~/x", "~"])

    def test_tilde_in_the_middle_is_literal(self):
        self.assertEqual(self.words("echo a~ a/~"), ["echo", "a~", "a/~"])

    def test_tilde_without_home_is_literal(self):
        self.shell.unset("HOME")
        self.assertEqual(self.words("echo ~"), ["echo", "~"])

    def test_named_user(self):
        self.assertEqual(self.words("echo ~root"), ["echo", os.path.expanduser("~root")])
        self.assertEqual(self.words("echo ~no_such_user_here/x"), ["echo", "~no_such_user_here/x"])


class VariableTests(ExpansionCase):
    def setUp(self):
        super().setUp()
        self.shell.set("NAME", "world")
        self.shell.set("EMPTY", "")

    def test_plain_and_braced_forms(self):
        self.assertEqual(self.words("echo $NAME ${NAME}"), ["echo", "world", "world"])

    def test_variable_inside_a_word(self):
        self.assertEqual(self.words("echo pre$NAME/post ${NAME}s $NAME-$NAME"), ["echo", "preworld/post", "worlds", "world-world"])

    def test_name_ends_at_the_first_other_character(self):
        self.shell.set("NAMES", "many")
        self.assertEqual(self.words("echo $NAMES $NAME.S"), ["echo", "many", "world.S"])

    def test_double_quotes_expand_and_single_quotes_do_not(self):
        self.assertEqual(self.words("echo \"hi $NAME\" 'hi $NAME'"), ["echo", "hi world", "hi $NAME"])

    def test_escaped_dollar_is_literal(self):
        self.assertEqual(self.words('echo \\$NAME "\\$NAME"'), ["echo", "$NAME", "$NAME"])

    def test_unset_variable_expands_to_nothing(self):
        self.assertEqual(self.words("echo a$MISSING-b"), ["echo", "a-b"])

    def test_empty_unquoted_expansion_is_dropped(self):
        self.assertEqual(self.words("echo $MISSING $EMPTY end"), ["echo", "end"])

    def test_empty_quoted_expansion_is_kept(self):
        self.assertEqual(self.words('echo "$MISSING" "$EMPTY" end'), ["echo", "", "", "end"])

    def test_lone_dollar_is_literal(self):
        self.assertEqual(self.words("echo $ a$ $/x \"$\""), ["echo", "$", "a$", "$/x", "$"])

    def test_bad_substitution(self):
        from app.errors import ShellError

        with self.assertRaises(ShellError) as caught:
            self.words("echo ${a.b}")
        self.assertEqual(caught.exception.message, "${a.b}: bad substitution")

    def test_expansion_in_a_single_value(self):
        ((node, _),) = parse("$NAME/'$NAME'").items
        self.assertEqual(expand_single(self.shell, node.words[0]), "world/$NAME")


class SpecialParameterTests(ExpansionCase):
    def test_last_status(self):
        self.shell.status = 42
        self.assertEqual(self.words("echo $? ${?} \"$?\""), ["echo", "42", "42", "42"])

    def test_shell_pid_and_name(self):
        self.assertEqual(self.words("echo $$ $0"), ["echo", str(os.getpid()), "shell"])

    def test_last_background_pid(self):
        self.assertEqual(self.words("echo [$!]"), ["echo", "[]"])
        self.shell.last_background = 4321
        self.assertEqual(self.words("echo $!"), ["echo", "4321"])


class FieldSplittingTests(ExpansionCase):
    def test_unquoted_expansion_is_split_on_blanks(self):
        self.shell.set("LIST", "  one two\tthree\n")
        self.assertEqual(self.words("echo $LIST"), ["echo", "one", "two", "three"])

    def test_quoted_expansion_is_one_field(self):
        self.shell.set("LIST", "one  two")
        self.assertEqual(self.words('echo "$LIST"'), ["echo", "one  two"])

    def test_text_around_the_expansion_joins_the_edge_fields(self):
        self.shell.set("LIST", "one two")
        self.assertEqual(self.words("echo pre$LIST-post"), ["echo", "preone", "two-post"])

    def test_edge_blanks_separate_from_neighbours(self):
        self.shell.set("LIST", " mid ")
        self.assertEqual(self.words("echo a${LIST}b"), ["echo", "a", "mid", "b"])

    def test_blank_only_value_separates_neighbours(self):
        self.shell.set("GAP", "   ")
        self.assertEqual(self.words("echo a${GAP}b $GAP"), ["echo", "a", "b"])

    def test_literal_text_is_never_split(self):
        self.assertEqual(self.words("echo 'a b' c\\ d"), ["echo", "a b", "c d"])

    def test_custom_separator_keeps_empty_fields(self):
        self.shell.set("IFS", ":")
        self.shell.set("ROW", "a::b c:")
        self.assertEqual(self.words("echo $ROW"), ["echo", "a", "", "b c"])

    def test_mixed_separators(self):
        self.shell.set("IFS", ", ")
        self.shell.set("ROW", " a , b,c  d ")
        self.assertEqual(self.words("echo $ROW"), ["echo", "a", "b", "c", "d"])

    def test_empty_ifs_disables_splitting(self):
        self.shell.set("IFS", "")
        self.shell.set("LIST", "one two")
        self.assertEqual(self.words("echo $LIST"), ["echo", "one two"])

    def test_single_values_are_not_split(self):
        self.shell.set("LIST", "one two")
        ((node, _),) = parse("$LIST").items
        self.assertEqual(expand_single(self.shell, node.words[0]), "one two")


class GlobTests(ExpansionCase):
    def setUp(self):
        super().setUp()
        for name in ("a.txt", "b.txt", "c.md", ".hidden.txt", "sub/d.txt", "odd[1].txt"):
            self.write_file(name, "")

    def test_star(self):
        self.assertEqual(self.words("ls *.txt"), ["ls", "a.txt", "b.txt", "odd[1].txt"])

    def test_question_mark_and_class(self):
        self.assertEqual(self.words("ls ?.md [ab].txt"), ["ls", "c.md", "a.txt", "b.txt"])

    def test_directory_prefix(self):
        self.assertEqual(self.words("ls sub/*"), ["ls", "sub/d.txt"])
        self.assertEqual(self.words("ls */*.txt"), ["ls", "sub/d.txt"])

    def test_hidden_files_need_an_explicit_dot(self):
        self.assertEqual(self.words("ls .h*"), ["ls", ".hidden.txt"])

    def test_no_match_keeps_the_pattern(self):
        self.assertEqual(self.words("ls *.zip"), ["ls", "*.zip"])

    def test_quoted_pattern_characters_are_literal(self):
        self.assertEqual(self.words("ls '*.txt' \"*.md\" \\*.md"), ["ls", "*.txt", "*.md", "*.md"])

    def test_quoted_part_inside_a_pattern(self):
        self.assertEqual(self.words("ls 'odd[1]'.*"), ["ls", "odd[1].txt"])

    def test_pattern_from_a_variable(self):
        self.shell.set("PATTERN", "*.md")
        self.assertEqual(self.words("ls $PATTERN \"$PATTERN\""), ["ls", "c.md", "*.md"])

    def test_single_values_are_not_matched(self):
        ((node, _),) = parse("*.md").items
        self.assertEqual(expand_single(self.shell, node.words[0]), "*.md")


class DefaultValueTests(ExpansionCase):
    def setUp(self):
        super().setUp()
        self.shell.set("SET", "value")
        self.shell.set("EMPTY", "")

    def test_default_for_unset_or_empty(self):
        self.assertEqual(self.words("echo ${SET:-x} ${EMPTY:-x} ${MISSING:-x}"), ["echo", "value", "x", "x"])

    def test_default_without_colon_only_covers_unset(self):
        self.assertEqual(self.words("echo [${EMPTY-x}] [${MISSING-x}]"), ["echo", "[]", "[x]"])

    def test_default_word_is_expanded(self):
        self.assertEqual(self.words("echo ${MISSING:-$SET/~} ${MISSING:-'$SET'}"), ["echo", "value/~", "$SET"])

    def test_default_does_not_assign(self):
        self.words("echo ${MISSING:-x}")
        self.assertIsNone(self.shell.get("MISSING"))

    def test_assign_default(self):
        self.assertEqual(self.words("echo ${MISSING:=fresh} $MISSING ${EMPTY=kept}"), ["echo", "fresh", "fresh"])
        self.assertEqual(self.shell.get("MISSING"), "fresh")
        self.assertEqual(self.shell.get("EMPTY"), "")

    def test_alternate_value(self):
        self.assertEqual(self.words("echo [${SET:+alt}] [${EMPTY:+alt}] [${EMPTY+alt}] [${MISSING+alt}]"), ["echo", "[alt]", "[]", "[alt]", "[]"])

    def test_error_when_missing(self):
        from app.errors import ShellError

        self.assertEqual(self.words("echo ${SET:?gone}"), ["echo", "value"])
        with self.assertRaises(ShellError) as caught:
            self.words("echo ${MISSING:?not configured}")
        self.assertEqual(caught.exception.message, "MISSING: not configured")
        with self.assertRaises(ShellError) as caught:
            self.words("echo ${EMPTY:?}")
        self.assertEqual(caught.exception.message, "EMPTY: parameter null or not set")

    def test_special_parameters_work_with_operators(self):
        self.assertEqual(self.words("echo ${?:-x} ${!:-none}"), ["echo", "0", "none"])

    def test_default_with_blanks(self):
        self.assertEqual(self.words('echo "${MISSING:-two words}" ${MISSING:-two words}'), ["echo", "two words", "two", "words"])

    def test_unquoted_default_is_split(self):
        self.shell.set("LIST", "a b")
        self.assertEqual(self.words("echo ${MISSING:-$LIST}"), ["echo", "a", "b"])


class LengthAndTrimTests(ExpansionCase):
    def setUp(self):
        super().setUp()
        self.shell.set("FILE", "/srv/data/archive.tar.gz")

    def test_length(self):
        self.shell.set("EMPTY", "")
        self.assertEqual(self.words("echo ${#FILE} ${#EMPTY} ${#MISSING}"), ["echo", "24", "0", "0"])

    def test_shortest_and_longest_prefix(self):
        self.assertEqual(self.words("echo ${FILE#*/} ${FILE##*/}"), ["echo", "srv/data/archive.tar.gz", "archive.tar.gz"])

    def test_shortest_and_longest_suffix(self):
        self.assertEqual(self.words("echo ${FILE%.*} ${FILE%%.*}"), ["echo", "/srv/data/archive.tar", "/srv/data/archive"])

    def test_directory_and_base_name_idioms(self):
        self.assertEqual(self.words("echo ${FILE%/*} ${FILE##*/}"), ["echo", "/srv/data", "archive.tar.gz"])

    def test_no_match_leaves_the_value(self):
        self.assertEqual(self.words("echo ${FILE#nope} ${FILE%nope}"), ["echo", self.shell.get("FILE"), self.shell.get("FILE")])

    def test_literal_and_variable_patterns(self):
        self.shell.set("EXT", ".gz")
        self.assertEqual(self.words("echo ${FILE%$EXT} ${FILE#/srv}"), ["echo", "/srv/data/archive.tar", "/data/archive.tar.gz"])

    def test_unset_value(self):
        self.assertEqual(self.words("echo [${MISSING#a}] [${MISSING%%a}]"), ["echo", "[]", "[]"])


class SubstringTests(ExpansionCase):
    def setUp(self):
        super().setUp()
        self.shell.set("WORD", "abcdefgh")

    def test_offset(self):
        self.assertEqual(self.words("echo ${WORD:2} ${WORD:0} ${WORD:20}"), ["echo", "cdefgh", "abcdefgh"])

    def test_offset_and_length(self):
        self.assertEqual(self.words("echo ${WORD:2:3} ${WORD:0:1} ${WORD:6:10}"), ["echo", "cde", "a", "gh"])

    def test_negative_offset_needs_a_blank(self):
        self.assertEqual(self.words("echo ${WORD: -3} ${WORD: -3:2}"), ["echo", "fgh", "fg"])

    def test_negative_length_counts_from_the_end(self):
        self.assertEqual(self.words("echo ${WORD:1:-1}"), ["echo", "bcdefg"])

    def test_offset_from_a_variable(self):
        self.shell.set("N", "4")
        self.assertEqual(self.words("echo ${WORD:$N}"), ["echo", "efgh"])

    def test_bad_offset(self):
        from app.errors import ShellError

        with self.assertRaises(ShellError):
            self.words("echo ${WORD:x}")


class ReplacementTests(ExpansionCase):
    def setUp(self):
        super().setUp()
        self.shell.set("PATHS", "/usr/bin:/usr/local/bin")

    def test_first_and_all(self):
        self.assertEqual(self.words("echo ${PATHS/usr/opt} ${PATHS//usr/opt}"), ["echo", "/opt/bin:/usr/local/bin", "/opt/bin:/opt/local/bin"])

    def test_delete_when_no_replacement(self):
        self.assertEqual(self.words("echo ${PATHS//usr} ${PATHS/:*}"), ["echo", "//bin://local/bin", "/usr/bin"])

    def test_patterns(self):
        self.shell.set("FILE", "photo.jpeg")
        self.assertEqual(self.words("echo ${FILE/.*/.png} ${FILE//[aeiou]/_}"), ["echo", "photo.png", "ph_t_.jp_g"])

    def test_anchored_at_start_or_end(self):
        self.shell.set("TEXT", "aXa")
        self.assertEqual(self.words("echo ${TEXT/#a/b} ${TEXT/%a/b} ${TEXT/#X/b}"), ["echo", "bXa", "aXb", "aXa"])

    def test_replacement_is_literal(self):
        self.shell.set("TEXT", "a.b")
        self.assertEqual(self.words("echo ${TEXT/./\\\\1}"), ["echo", "a\\1b"])


class CaseChangeTests(ExpansionCase):
    def test_upper_and_lower(self):
        self.shell.set("WORD", "hello World")
        self.assertEqual(self.words('echo "${WORD^}" "${WORD^^}" "${WORD,,}" "${WORD,}"'), ["echo", "Hello World", "HELLO WORLD", "hello world", "hello World"])


class CommandSubstitutionTests(ExpansionCase):
    def test_output_replaces_the_substitution(self):
        self.assertEqual(self.words("echo $(echo inner) end"), ["echo", "inner", "end"])

    def test_trailing_newlines_are_removed(self):
        self.assertEqual(self.words('echo "$(printf "a\\n\\nb\\n\\n\\n")"'), ["echo", "a\n\nb"])

    def test_unquoted_output_is_split_and_quoted_is_not(self):
        self.assertEqual(self.words("echo $(echo a  b)"), ["echo", "a", "b"])
        self.assertEqual(self.words("echo \"$(echo 'a  b')\""), ["echo", "a  b"])

    def test_substitution_inside_a_word(self):
        self.assertEqual(self.words("echo pre-$(echo mid)-post"), ["echo", "pre-mid-post"])

    def test_pipelines_and_quotes_inside(self):
        self.write_file("lines.txt", "b\na\n")
        self.assertEqual(self.words('echo "$(cat lines.txt | sort | head -n 1)"'), ["echo", "a"])
        self.assertEqual(self.words("echo \"$(echo 'a )' \"b\")\""), ["echo", "a ) b"])

    def test_nested(self):
        self.assertEqual(self.words("echo $(echo $(echo deep))"), ["echo", "deep"])

    def test_backticks(self):
        self.shell.set("X", "value")
        self.assertEqual(self.words("echo `echo old` \"`echo $X`\""), ["echo", "old", "value"])
        self.assertEqual(self.words("echo `echo \\$X`"), ["echo", "value"])

    def test_runs_in_a_subshell(self):
        self.write_file("inner/x", "")
        self.shell.set("V", "outer")
        self.assertEqual(self.words("echo $(cd inner; pwd)"), ["echo", self.path("inner")])
        self.assertEqual(os.getcwd(), self.root)

    def test_sees_shell_variables(self):
        self.shell.set("V", "visible")
        self.assertEqual(self.words("echo $(echo $V)"), ["echo", "visible"])

    def test_empty_output(self):
        self.assertEqual(self.words("echo $(printf '') [$(printf '')]"), ["echo", "[]"])

    def test_large_output(self):
        self.write_file("big.txt", "x" * 200000)
        self.assertEqual(len(self.words('echo "$(cat big.txt)"')[1]), 200000)

    def test_exit_inside_only_leaves_the_substitution(self):
        self.assertEqual(self.words("echo $(echo a; exit 3; echo b) c"), ["echo", "a", "c"])


class ArithmeticSubstitutionTests(ExpansionCase):
    def test_result_replaces_the_expression(self):
        self.assertEqual(self.words("echo $((1 + 2)) $(( 6*7 ))"), ["echo", "3", "42"])

    def test_inside_words_and_quotes(self):
        self.assertEqual(self.words('echo n=$((2 ** 8)) "total: $((10 / 3))"'), ["echo", "n=256", "total: 3"])

    def test_variables_with_and_without_dollar(self):
        self.shell.set("n", "5")
        self.assertEqual(self.words("echo $((n * 2)) $(($n + 1)) $((${n}0 + 1))"), ["echo", "10", "6", "51"])

    def test_nested_parentheses_and_substitutions(self):
        self.assertEqual(self.words("echo $(((1 + 2) * (3 + 4))) $(($(echo 4) * 2))"), ["echo", "21", "8"])

    def test_assignment_side_effect(self):
        self.assertEqual(self.words("echo $((count = 3)) $((count++)) $count"), ["echo", "3", "3", "4"])

    def test_errors(self):
        from app.errors import ShellError

        with self.assertRaises(ShellError) as caught:
            self.words("echo $((1 / 0))")
        self.assertEqual(caught.exception.message, "division by 0")
