from tests.capture import ShellCase


class DeclareTests(ShellCase):
    def test_assign_then_print(self):
        self.assertEqual(self.call("declare", "GREETING=hello"), (0, "", ""))
        self.assertEqual(self.call("declare", "-p", "GREETING"), (0, 'declare -- GREETING="hello"\n', ""))
        self.assertNotIn("GREETING", self.shell.environment())

    def test_value_keeps_later_equals_signs(self):
        self.call("declare", "PAIR=a=b")
        self.assertEqual(self.shell.get("PAIR"), "a=b")

    def test_special_characters_are_escaped_when_printed(self):
        self.shell.set("ODD", 'say "hi" $x \\ `y`')
        self.assertEqual(self.call("declare", "-p", "ODD")[1], 'declare -- ODD="say \\"hi\\" \\$x \\\\ \\`y\\`"\n')

    def test_exported_variables_are_marked(self):
        self.assertEqual(self.call("declare", "-p", "HOME")[1], 'declare -x HOME="%s"\n' % self.root)
        self.call("declare", "-x", "SHARED=1")
        self.assertEqual(self.shell.environment()["SHARED"], "1")
        self.assertEqual(self.call("declare", "-p", "SHARED")[1], 'declare -x SHARED="1"\n')

    def test_print_everything(self):
        self.shell.set("ZED", "last")
        status, output, _ = self.call("declare", "-p")
        self.assertEqual(status, 0)
        lines = output.splitlines()
        self.assertEqual(lines, sorted(lines, key=lambda line: line.split(" ", 2)[2]))
        self.assertIn('declare -- ZED="last"', lines)
        self.assertEqual(self.call("declare")[1], output)

    def test_unknown_variable(self):
        self.assertEqual(self.call("declare", "-p", "MISSING", "HOME")[0], 1)
        self.assertEqual(self.call("declare", "-p", "MISSING")[2], "declare: MISSING: not found\n")

    def test_invalid_identifiers(self):
        self.assertEqual(self.call("declare", "1abc=x"), (1, "", "declare: `1abc=x': not a valid identifier\n"))
        self.assertEqual(self.call("declare", "a-b=x", "ok=1"), (1, "", "declare: `a-b=x': not a valid identifier\n"))
        self.assertEqual(self.shell.get("ok"), "1")

    def test_invalid_option(self):
        self.assertEqual(self.call("declare", "-q", "x=1"), (2, "", "declare: -q: invalid option"))


class ExportTests(ShellCase):
    def test_export_existing_variable(self):
        self.shell.set("LOCAL", "1")
        self.assertEqual(self.call("export", "LOCAL"), (0, "", ""))
        self.assertEqual(self.shell.environment()["LOCAL"], "1")

    def test_export_with_value(self):
        self.call("export", "A=1", "B=two words")
        self.assertEqual((self.shell.environment()["A"], self.shell.environment()["B"]), ("1", "two words"))

    def test_export_before_assignment(self):
        self.sh("export LATER; LATER=now")
        self.assertEqual(self.shell.environment()["LATER"], "now")

    def test_exported_variables_reach_programs(self):
        self.assertEqual(self.sh("export SEEN=yes; sh -c 'echo $SEEN'")[1], "yes\n")

    def test_listing(self):
        self.shell.exported = {"B", "A"}
        self.shell.variables = {"A": "1", "B": "x y"}
        self.assertEqual(self.call("export"), (0, 'declare -x A="1"\ndeclare -x B="x y"\n', ""))
        self.assertEqual(self.call("export", "-p")[1], 'declare -x A="1"\ndeclare -x B="x y"\n')

    def test_remove_export(self):
        self.call("export", "A=1")
        self.assertEqual(self.call("export", "-n", "A"), (0, "", ""))
        self.assertNotIn("A", self.shell.environment())
        self.assertEqual(self.shell.get("A"), "1")

    def test_invalid_identifier(self):
        self.assertEqual(self.call("export", "2x=1"), (1, "", "export: `2x=1': not a valid identifier\n"))


class UnsetTests(ShellCase):
    def test_removes_variables_and_exports(self):
        self.sh("A=1; export B=2")
        self.assertEqual(self.call("unset", "A", "B", "NEVER_SET"), (0, "", ""))
        self.assertIsNone(self.shell.get("A"))
        self.assertNotIn("B", self.shell.environment())

    def test_unset_variable_expands_like_a_missing_one(self):
        self.assertEqual(self.sh("A=1; unset A; echo ${A-gone}")[1], "gone\n")

    def test_variable_flag(self):
        self.shell.set("A", "1")
        self.call("unset", "-v", "A")
        self.assertIsNone(self.shell.get("A"))

    def test_invalid_identifier(self):
        self.shell.set("ok", "1")
        self.assertEqual(self.call("unset", "a-b", "ok"), (1, "", "unset: `a-b': not a valid identifier\n"))
        self.assertIsNone(self.shell.get("ok"))
