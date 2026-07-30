import os
import re

from app.builtins.registry import builtin
from app.errors import ShellError
from app.expand import WHITESPACE, ifs_pattern
from app.output import err
from app.shell import is_name


def read_line(raw):
    chunks = []
    complete = False
    escaped = False
    while True:
        byte = os.read(0, 1)
        if not byte:
            break
        if escaped:
            escaped = False
            if byte != b"\n":
                chunks.append(byte)
            continue
        if byte == b"\\" and not raw:
            escaped = True
            continue
        if byte == b"\n":
            complete = True
            break
        chunks.append(byte)
    return b"".join(chunks).decode("utf-8", "surrogateescape"), complete


def split_line(line, ifs, count):
    if not ifs:
        return [line]
    space, other, pattern = ifs_pattern(ifs)
    line = line.strip(space)
    if not line:
        return []
    pieces = re.split(pattern, line, maxsplit=count - 1) if count > 1 else [line]
    if other and len(pieces) == count:
        last = pieces[-1]
        if last and last[-1] in other and not any(char in other for char in last[:-1]):
            pieces[-1] = last[:-1].rstrip(space)
    return pieces


@builtin("read")
def read(shell, args):
    raw = False
    prompt = None
    index = 0
    while index < len(args) and args[index].startswith("-") and len(args[index]) > 1:
        option = args[index]
        index += 1
        if option == "--":
            break
        if option == "-r":
            raw = True
        elif option == "-p" and index < len(args):
            prompt = args[index]
            index += 1
        else:
            raise ShellError("read: %s: invalid option" % option, 2)
    names = args[index:]
    for name in names:
        if not is_name(name):
            raise ShellError("read: `%s': not a valid identifier" % name)
    if prompt and os.isatty(0):
        err(prompt)
    line, complete = read_line(raw)
    if not names:
        shell.set("REPLY", line)
    else:
        values = split_line(line, shell.get("IFS", WHITESPACE), len(names))
        for position, name in enumerate(names):
            shell.set(name, values[position] if position < len(values) else "")
    return 0 if complete else 1
