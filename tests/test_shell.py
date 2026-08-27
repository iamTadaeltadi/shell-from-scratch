import unittest

from app.shell import Shell, is_name


class NameTests(unittest.TestCase):
    def test_valid_names(self):
        for name in ("a", "_", "PATH", "var_2", "_x9"):
            self.assertTrue(is_name(name), name)

    def test_invalid_names(self):
        for name in ("", "2x", "a-b", "a b", "a=b", "é"):
            self.assertFalse(is_name(name), name)


class VariableTests(unittest.TestCase):
    def setUp(self):
        self.shell = Shell({"HOME": "/home/me"})

    def test_environment_is_imported_and_exported(self):
        self.assertEqual(self.shell.get("HOME"), "/home/me")
        self.assertEqual(self.shell.environment(), {"HOME": "/home/me"})

    def test_new_variables_are_not_exported(self):
        self.shell.set("LOCAL", "1")
        self.assertEqual(self.shell.get("LOCAL"), "1")
        self.assertNotIn("LOCAL", self.shell.environment())

    def test_export_existing_variable(self):
        self.shell.set("LOCAL", "1")
        self.shell.export("LOCAL")
        self.assertEqual(self.shell.environment()["LOCAL"], "1")

    def test_export_with_value(self):
        self.shell.export("FRESH", "2")
        self.assertEqual(self.shell.environment()["FRESH"], "2")

    def test_exported_name_without_value_is_not_passed_on(self):
        self.shell.export("LATER")
        self.assertNotIn("LATER", self.shell.environment())
        self.shell.set("LATER", "now")
        self.assertEqual(self.shell.environment()["LATER"], "now")

    def test_unset_removes_value_and_export(self):
        self.shell.unset("HOME")
        self.assertIsNone(self.shell.get("HOME"))
        self.assertEqual(self.shell.get("HOME", "fallback"), "fallback")
        self.assertEqual(self.shell.environment(), {})

    def test_the_real_environment_is_not_modified(self):
        import os

        self.shell.set("SHELL_FROM_SCRATCH_TEST", "1")
        self.assertNotIn("SHELL_FROM_SCRATCH_TEST", os.environ)


class DynamicVariableTests(unittest.TestCase):
    def setUp(self):
        self.shell = Shell({})

    def test_random_changes_and_stays_in_range(self):
        values = {int(self.shell.get("RANDOM")) for _ in range(50)}
        self.assertGreater(len(values), 10)
        self.assertTrue(all(0 <= value < 32768 for value in values))

    def test_seconds_counts_from_startup(self):
        self.assertEqual(self.shell.get("SECONDS"), "0")
        self.shell.started -= 75
        self.assertEqual(self.shell.get("SECONDS"), "75")

    def test_assignment_overrides_the_dynamic_value(self):
        self.shell.set("RANDOM", "fixed")
        self.assertEqual(self.shell.get("RANDOM"), "fixed")

    def test_expansion_sees_dynamic_values(self):
        from app.expand import Expander
        from app.lexer import text_parts
        from app.nodes import Word

        expander = Expander(self.shell)
        self.assertRegex(expander.single(Word(text_parts("$RANDOM-${SECONDS}"))), r"^\d+-0$")
        self.assertEqual(expander.single(Word(text_parts("${RANDOM:+set}"))), "set")

    def test_prepare_sets_startup_variables(self):
        import os

        shell = Shell({"SHLVL": "2"})
        shell.prepare()
        self.assertEqual(shell.environment(), {"SHLVL": "3", "PWD": os.getcwd()})
        self.assertEqual(shell.get("PPID"), str(os.getppid()))
        fresh = Shell({"SHLVL": "junk"})
        fresh.prepare()
        self.assertEqual(fresh.get("SHLVL"), "1")
