import os
import readline

from app.builtins.info import KEYWORDS
from app.builtins.registry import BUILTINS
from app.expand import expand_tilde
from app.paths import list_programs

COMMAND_BREAKS = "|&;("


class Completer:
    def __init__(self, shell):
        self.shell = shell
        self.matches = []

    def candidates(self, line, begin, text):
        if text.startswith("$") and "/" not in text:
            return self._variables(text)
        before = line[:begin].rstrip()
        if "/" not in text and (not before or before[-1] in COMMAND_BREAKS):
            return self._commands(text)
        return self._paths(text)

    def complete(self, text, state):
        if state == 0:
            self.matches = self.candidates(readline.get_line_buffer(), readline.get_begidx(), text)
        return self.matches[state] if state < len(self.matches) else None

    def install(self):
        readline.set_completer(self.complete)
        readline.set_completer_delims(" \t\n")
        if "libedit" in (readline.__doc__ or ""):
            readline.parse_and_bind("bind ^I rl_complete")
        else:
            readline.parse_and_bind("tab: complete")

    def _variables(self, text):
        braced = text.startswith("${")
        prefix = text[2 if braced else 1 :]
        names = sorted(name for name in self.shell.variables if name.startswith(prefix))
        return ["${%s}" % name if braced else "$" + name for name in names]

    def _commands(self, text):
        shell = self.shell
        names = set(BUILTINS) | set(shell.aliases) | set(shell.functions) | set(KEYWORDS)
        names.update(list_programs(shell.get("PATH", "")))
        return [name + " " for name in sorted(names) if name.startswith(text)]

    def _paths(self, text):
        prefix = text.rpartition("/")[2]
        head = text[: len(text) - len(prefix)]
        folder = expand_tilde(self.shell, head) or "."
        try:
            entries = sorted(os.listdir(folder))
        except OSError:
            return []
        matches = []
        for entry in entries:
            if not entry.startswith(prefix) or (entry.startswith(".") and not prefix.startswith(".")):
                continue
            suffix = "/" if os.path.isdir(os.path.join(folder, entry)) else " "
            matches.append(head + entry + suffix)
        return matches
