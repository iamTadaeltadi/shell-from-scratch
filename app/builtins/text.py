import re

from app.builtins.registry import builtin
from app.output import out

ECHO_FLAGS = re.compile(r"-[neE]+\Z")
ESCAPE = re.compile(r"\\(0[0-7]{0,3}|x[0-9a-fA-F]{1,2}|.)", re.DOTALL)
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
