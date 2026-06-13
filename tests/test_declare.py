from tests.helpers import ShellProcessCase


class DeclareTests(ShellProcessCase):
    def test_declare_then_print(self):
        self.assertEqual(self.lines("declare GREETING=hello", "declare -p GREETING"), ['declare -- GREETING="hello"'])

    def test_value_may_contain_equals(self):
        self.assertEqual(self.lines("declare PAIR=a=b", "declare -p PAIR"), ['declare -- PAIR="a=b"'])

    def test_print_unknown_variable(self):
        self.assertEqual(self.lines("declare -p NOT_SET_ANYWHERE"), ["declare: NOT_SET_ANYWHERE: not found"])

    def test_invalid_names_are_rejected(self):
        self.assertEqual(self.lines("declare 1abc=x"), ["declare: `1abc=x': not a valid identifier"])
        self.assertEqual(self.lines("declare a-b=x"), ["declare: `a-b=x': not a valid identifier"])
