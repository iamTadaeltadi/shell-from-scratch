import re
import shlex

from app.arithmetic import number
from app.builtins.registry import builtin
from app.errors import ShellError
from app.output import err, out

ECHO_FLAGS = re.compile(r"-[neE]+\Z")
ESCAPE = re.compile(r"\\(0[0-7]{0,3}|x[0-9a-fA-F]{1,2}|.)", re.DOTALL)
CONVERSION = re.compile(r"%([-+ #0]*)(\*|\d+)?(?:\.(\*|\d+))?([diouxXeEfgGcsbq%])")
SIMPLE_ESCAPES = {"a": "\a", "b": "\b", "e": "\x1b", "f": "\f", "n": "\n", "r": "\r", "t": "\t", "v": "\v", "\\": "\\"}


def unescape(text):
    stopped = False

    def replace(match):
        nonlocal stopped
        code = match.group(1)
        if code in SIMPLE_ESCAPES:
            return SIMPLE_ESCAPES[code]
        if code == "c":
            stopped = True
            return "\0STOP\0"
        if code[0] == "0":
            return chr(int(code[1:] or "0", 8))
        if code[0] == "x" and len(code) > 1:
            return chr(int(code[1:], 16))
        return "\\" + code

    result = ESCAPE.sub(replace, text)
    if stopped:
        return result.split("\0STOP\0")[0], True
    return result, False


@builtin("echo")
def echo(shell, args):
    newline = True
    escapes = False
    index = 0
    while index < len(args) and ECHO_FLAGS.match(args[index]):
        for flag in args[index][1:]:
            if flag == "n":
                newline = False
            else:
                escapes = flag == "e"
        index += 1
    text = " ".join(args[index:])
    if escapes:
        text, stopped = unescape(text)
        newline = newline and not stopped
    out(text + ("\n" if newline else ""))
    return 0


def integer(text):
    sign = -1 if text.startswith("-") else 1
    return sign * number(text.lstrip("+-"))


class Formatter:
    def __init__(self, values):
        self.values = values
        self.used = False
        self.status = 0
        self.stopped = False

    def take(self):
        if not self.values:
            return None
        self.used = True
        return self.values.pop(0)

    def number(self, convert):
        text = self.take()
        if text is None or text == "":
            return convert("0")
        if text[0] in "'\"" and len(text) > 1:
            return convert(str(ord(text[1])))
        try:
            return convert(text)
        except (ValueError, ShellError):
            err("printf: %s: invalid number\n" % text)
            self.status = 1
            return convert("0")

    def size(self, text):
        if text == "*":
            return str(self.number(integer))
        return text or ""

    def convert(self, match):
        flags, width, precision, kind = match.groups()
        if kind == "%":
            return "%"
        width = self.size(width)
        precision = "" if precision is None else "." + self.size(precision)
        spec = "%" + flags + width + precision
        if kind in "diu":
            return (spec + "d") % self.number(integer)
        if kind in "oxX":
            return (spec + kind) % self.number(integer)
        if kind in "eEfgG":
            return (spec + kind) % self.number(float)
        text = self.take() or ""
        if kind == "c":
            text = text[:1]
        elif kind == "b":
            text, self.stopped = unescape(text)
        elif kind == "q":
            text = shlex.quote(text)
        return (spec + "s") % text

    def render(self, template):
        pieces = []
        position = 0
        for match in CONVERSION.finditer(template):
            pieces.append(unescape(template[position : match.start()])[0])
            pieces.append(self.convert(match))
            position = match.end()
            if self.stopped:
                return "".join(pieces)
        pieces.append(unescape(template[position:])[0])
        return "".join(pieces)


@builtin("printf")
def printf(shell, args):
    if not args:
        raise ShellError("printf: usage: printf format [arguments]", 2)
    formatter = Formatter(list(args[1:]))
    while True:
        formatter.used = False
        out(formatter.render(args[0]))
        if formatter.stopped or not formatter.values or not formatter.used:
            return formatter.status
