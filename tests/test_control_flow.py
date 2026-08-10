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
