import os
import re
import socket
import time

from app.builtins.navigation import current_directory, shorten
from app.errors import ShellError
from app.expand import Expander
from app.lexer import Part
from app.nodes import Word

ESCAPE = re.compile(r"\\(\[|\]|[0-7]{3}|.)", re.DOTALL)
PRIMARY = "$ "
CONTINUATION = "> "


def user_name():
    return os.environ.get("USER") or os.environ.get("LOGNAME") or str(os.getuid())


def decode(shell, template):
    def replace(match):
        code = match.group(1)
        if code == "u":
            return shell.get("USER") or user_name()
        if code == "h":
            return socket.gethostname().split(".")[0]
        if code == "H":
            return socket.gethostname()
        if code == "w":
            return shorten(shell, current_directory(shell))
        if code == "W":
            directory = current_directory(shell)
            return "~" if directory == shell.get("HOME") else os.path.basename(directory) or "/"
        if code == "$":
            return "#" if os.geteuid() == 0 else "$"
        if code == "n":
            return "\n"
        if code == "t":
            return time.strftime("%H:%M:%S")
        if code == "e":
            return "\x1b"
        if code == "j":
            return str(len(shell.jobs.jobs))
        if code == "!":
            return str(len(shell.history.entries) + 1)
        if code == "[":
            return "\x01"
        if code == "]":
            return "\x02"
        if code == "\\":
            return "\\"
        if len(code) == 3:
            return chr(int(code, 8))
        return "\\" + code

    return ESCAPE.sub(replace, template)


def render(shell, name, default):
    template = shell.get(name)
    if template is None:
        return default
    text = decode(shell, template)
    try:
        return Expander(shell).single(Word((Part(text, quoted=True),)))
    except ShellError:
        return text


def primary(shell):
    return render(shell, "PS1", PRIMARY)


def continuation(shell):
    return render(shell, "PS2", CONTINUATION)
