from app.builtins.registry import BUILTINS, builtin
from app.output import err, out
from app.paths import find_program


KEYWORDS = (
    "!",
    "case",
    "do",
    "done",
    "elif",
    "else",
    "esac",
    "fi",
    "for",
    "function",
    "if",
    "in",
    "then",
    "until",
    "while",
    "{",
    "}",
)


def describe(shell, name):
    if name in shell.aliases:
        return "%s is aliased to `%s'" % (name, shell.aliases[name])
    if name in KEYWORDS:
        return "%s is a shell keyword" % name
    if name in shell.functions:
        return "%s is a function" % name
    if name in BUILTINS:
        return "%s is a shell builtin" % name
    path = find_program(name, shell.get("PATH", ""))
    if path is not None:
        return "%s is %s" % (name, path)
    return None


@builtin("type")
def type_(shell, args):
    status = 0
    for name in args:
        description = describe(shell, name)
        if description is None:
            err("%s: not found\n" % name)
            status = 1
        else:
            out(description + "\n")
    return status
