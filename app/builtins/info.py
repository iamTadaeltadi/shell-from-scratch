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


SUMMARIES = {
    ".": ". file [arguments]",
    ":": ": [arguments]",
    "[": "[ expression ]",
    "alias": "alias [name[=value] ...]",
    "break": "break [n]",
    "builtin": "builtin name [arguments]",
    "cd": "cd [directory | -]",
    "command": "command [-v | -V] name [arguments]",
    "continue": "continue [n]",
    "declare": "declare [-px] [name[=value] ...]",
    "dirs": "dirs [-c] [-p]",
    "echo": "echo [-neE] [arguments]",
    "eval": "eval [arguments]",
    "exit": "exit [status]",
    "export": "export [-n] [name[=value] ...]",
    "false": "false",
    "fg": "fg [job]",
    "help": "help [name ...]",
    "history": "history [count] | -c | -r file | -w file | -a file",
    "jobs": "jobs",
    "kill": "kill [-s signal | -signal] pid | job ...",
    "local": "local name[=value] ...",
    "popd": "popd",
    "printf": "printf format [arguments]",
    "pushd": "pushd [directory]",
    "pwd": "pwd",
    "read": "read [-r] [-p prompt] [name ...]",
    "return": "return [status]",
    "set": "set [-efux] [+efux] [--] [arguments]",
    "shift": "shift [n]",
    "source": "source file [arguments]",
    "test": "test expression",
    "true": "true",
    "type": "type name ...",
    "unalias": "unalias [-a] name ...",
    "unset": "unset [-fv] name ...",
    "wait": "wait [job | pid ...]",
}


@builtin("help")
def help_(shell, args):
    if not args:
        out("Shell builtin commands:\n")
        for name in sorted(BUILTINS):
            out("  %s\n" % SUMMARIES.get(name, name))
        return 0
    status = 0
    for name in args:
        if name in BUILTINS:
            out("%s: %s\n" % (name, SUMMARIES.get(name, name)))
        else:
            err("help: no help topics match `%s'\n" % name)
            status = 1
    return status
