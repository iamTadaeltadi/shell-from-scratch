import os

from tests.capture import ShellCase


class DirectoryStackTests(ShellCase):
    def setUp(self):
        super().setUp()
        for name in ("one", "two"):
            os.mkdir(self.path(name))

    def test_pushd_changes_directory_and_prints_the_stack(self):
        self.assertEqual(self.call("pushd", "one"), (0, "~/one ~\n", ""))
        self.assertEqual(os.getcwd(), self.path("one"))
        self.assertEqual(self.call("pushd", self.path("two")), (0, "~/two ~/one ~\n", ""))

    def test_popd_returns_in_reverse_order(self):
        self.call("pushd", "one")
        self.call("pushd", "../two")
        self.assertEqual(self.call("popd"), (0, "~/one ~\n", ""))
        self.assertEqual(self.call("popd"), (0, "~\n", ""))
        self.assertEqual(os.getcwd(), self.root)
        self.assertEqual(self.call("popd"), (1, "", "popd: directory stack empty"))

    def test_pushd_without_arguments_swaps_the_top_two(self):
        self.assertEqual(self.call("pushd"), (1, "", "pushd: no other directory"))
        self.call("pushd", "one")
        self.assertEqual(self.call("pushd"), (0, "~ ~/one\n", ""))
        self.assertEqual(self.call("pushd"), (0, "~/one ~\n", ""))

    def test_dirs(self):
        self.assertEqual(self.call("dirs"), (0, "~\n", ""))
        self.call("pushd", "one")
        self.assertEqual(self.call("dirs", "-p"), (0, "~/one\n~\n", ""))
        self.assertEqual(self.call("dirs", "-c"), (0, "", ""))
        self.assertEqual(self.call("dirs"), (0, "~/one\n", ""))
        self.assertEqual(self.call("dirs", "-z"), (2, "", "dirs: -z: invalid option"))

    def test_paths_outside_home_are_shown_in_full(self):
        self.call("pushd", "/")
        self.assertEqual(self.call("dirs")[1], "/ ~\n")

    def test_failed_pushd_leaves_the_stack_alone(self):
        self.assertEqual(self.call("pushd", "missing"), (1, "", "pushd: missing: No such file or directory"))
        self.assertEqual(self.shell.directory_stack, [])
        self.assertEqual(self.call("pushd", "a", "b")[2], "pushd: too many arguments")

    def test_stack_updates_pwd_variables(self):
        self.call("pushd", "one")
        self.assertEqual((self.shell.get("PWD"), self.shell.get("OLDPWD")), (self.path("one"), self.root))
