import os
import re

from app.errors import ShellError

NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
SPECIAL = "?$!0"


def split_tilde(shell, text):
    if not text.startswith("~"):
        return "", text
    prefix, slash, rest = text.partition("/")
    if prefix == "~":
        home = shell.get("HOME")
    else:
        home = os.path.expanduser(prefix)
        if home == prefix:
            home = None
    if home is None:
        return "", text
    return home, slash + rest


def expand_tilde(shell, text):
    home, rest = split_tilde(shell, text)
    return home + rest


def matching_brace(text, start):
    depth = 0
    for index in range(start, len(text)):
        if text[index] == "{":
            depth += 1
        elif text[index] == "}":
            depth -= 1
            if depth == 0:
                return index
    raise ShellError("%s: bad substitution" % text[start - 1 :])


class Expander:
    def __init__(self, shell):
        self.shell = shell

    def fields(self, word, split=True):
        fields = [[]]
        for index, part in enumerate(word.parts):
            if not part.expand:
                fields[-1].append((part.text, True))
                continue
            text = part.text
            if part.quoted:
                fields[-1].append(("", True))
            elif index == 0:
                home, text = split_tilde(self.shell, text)
                if home:
                    fields[-1].append((home, True))
            for value, expanded in self.scan(text):
                fields[-1].append((value, part.quoted))
        return self.finish(fields)

    def single(self, word):
        return "".join(self.fields(word, split=False))

    def finish(self, fields):
        result = []
        for chunks in fields:
            text = "".join(piece for piece, _ in chunks)
            if text or any(quoted for _, quoted in chunks):
                result.append(text)
        return result

    def scan(self, text):
        segments = []
        literal = 0
        position = 0
        while True:
            dollar = text.find("$", position)
            if dollar < 0:
                break
            found = self.dollar(text, dollar)
            if found is None:
                position = dollar + 1
                continue
            if dollar > literal:
                segments.append((text[literal:dollar], False))
            value, end = found
            segments.append((value, True))
            literal = position = end
        if literal < len(text):
            segments.append((text[literal:], False))
        return segments

    def dollar(self, text, at):
        if text.startswith("{", at + 1):
            end = matching_brace(text, at + 1)
            return self.braced(text[at + 2 : end]), end + 1
        match = NAME.match(text, at + 1)
        if match:
            return self.parameter(match.group()), match.end()
        if text[at + 1 : at + 2] and text[at + 1] in SPECIAL:
            return self.parameter(text[at + 1]), at + 2
        return None

    def braced(self, expression):
        if NAME.fullmatch(expression) or (expression and expression in SPECIAL):
            return self.parameter(expression)
        raise ShellError("${%s}: bad substitution" % expression)

    def parameter(self, name):
        shell = self.shell
        if name == "?":
            return str(shell.status)
        if name == "$":
            return str(shell.pid)
        if name == "!":
            return "" if shell.last_background is None else str(shell.last_background)
        if name == "0":
            return shell.name
        return shell.get(name, "")


def expand_single(shell, word):
    return Expander(shell).single(word)


def expand_words(shell, words):
    expander = Expander(shell)
    return [field for word in words for field in expander.fields(word)]
