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
