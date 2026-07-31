import os
import stat

from app.builtins.registry import builtin
from app.errors import ShellError


def mode_check(predicate):
    def check(path):
        try:
            return predicate(os.stat(path).st_mode)
        except OSError:
            return False

    return check


def is_terminal(text):
    try:
        return os.isatty(int(text))
    except (ValueError, OSError):
        return False


def modified(path):
    try:
        return os.stat(path).st_mtime
    except OSError:
        return None


def newer(left, right):
    first, second = modified(left), modified(right)
    return first is not None and (second is None or first > second)


def same_file(left, right):
    try:
        return os.path.samefile(left, right)
    except OSError:
        return False


UNARY = {
    "-e": os.path.exists,
    "-f": os.path.isfile,
    "-d": os.path.isdir,
    "-L": os.path.islink,
    "-h": os.path.islink,
    "-r": lambda path: os.access(path, os.R_OK),
    "-w": lambda path: os.access(path, os.W_OK),
    "-x": lambda path: os.access(path, os.X_OK),
    "-s": lambda path: os.path.isfile(path) and os.path.getsize(path) > 0,
    "-p": mode_check(stat.S_ISFIFO),
    "-S": mode_check(stat.S_ISSOCK),
    "-b": mode_check(stat.S_ISBLK),
    "-c": mode_check(stat.S_ISCHR),
    "-t": is_terminal,
    "-z": lambda text: text == "",
    "-n": lambda text: text != "",
}
STRING_BINARY = {
    "=": lambda left, right: left == right,
    "==": lambda left, right: left == right,
    "!=": lambda left, right: left != right,
    "<": lambda left, right: left < right,
    ">": lambda left, right: left > right,
    "-nt": newer,
    "-ot": lambda left, right: newer(right, left),
    "-ef": same_file,
}
INTEGER_BINARY = {
    "-eq": lambda left, right: left == right,
    "-ne": lambda left, right: left != right,
    "-lt": lambda left, right: left < right,
    "-le": lambda left, right: left <= right,
    "-gt": lambda left, right: left > right,
    "-ge": lambda left, right: left >= right,
}


class Test:
    def __init__(self, name, args):
        self.name = name
        self.args = args
        self.index = 0

    def run(self):
        if not self.args:
            return False
        result = self._or()
        if self.index < len(self.args):
            raise ShellError("%s: too many arguments" % self.name, 2)
        return result

    def _left(self):
        return len(self.args) - self.index

    def _peek(self, offset=0):
        index = self.index + offset
        return self.args[index] if index < len(self.args) else None

    def _take(self):
        self.index += 1
        return self.args[self.index - 1]

    def _or(self):
        result = self._and()
        while self._peek() == "-o":
            self._take()
            result = self._and() or result
        return result

    def _and(self):
        result = self._not()
        while self._peek() == "-a":
            self._take()
            result = self._not() and result
        return result

    def _binary_next(self):
        operator = self._peek(1)
        return self._left() >= 3 and (operator in STRING_BINARY or operator in INTEGER_BINARY)

    def _not(self):
        if self._peek() == "!" and self._left() > 1 and not self._binary_next():
            self._take()
            return not self._not()
        return self._primary()

    def _primary(self):
        if self._left() == 0:
            raise ShellError("%s: argument expected" % self.name, 2)
        operator = self._peek(1)
        if self._binary_next():
            left, _, right = self._take(), self._take(), self._take()
            if operator in STRING_BINARY:
                return STRING_BINARY[operator](left, right)
            return INTEGER_BINARY[operator](self._integer(left), self._integer(right))
        if self._peek() == "(" and self._left() >= 3:
            self._take()
            result = self._or()
            if self._peek() != ")":
                raise ShellError("%s: `)' expected" % self.name, 2)
            self._take()
            return result
        if self._left() >= 2 and self._peek() in UNARY and operator not in ("-a", "-o"):
            return UNARY[self._take()](self._take())
        return self._take() != ""

    def _integer(self, text):
        try:
            return int(text.strip())
        except ValueError:
            raise ShellError("%s: %s: integer expression expected" % (self.name, text), 2)


@builtin("test")
def test(shell, args):
    return 0 if Test("test", args).run() else 1


@builtin("[")
def bracket(shell, args):
    if not args or args[-1] != "]":
        raise ShellError("[: missing `]'", 2)
    return 0 if Test("[", args[:-1]).run() else 1
