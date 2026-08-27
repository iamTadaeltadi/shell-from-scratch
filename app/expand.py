import fnmatch
import glob
import os
import re

from app.arithmetic import evaluate
from app.braces import expand_braces
from app.errors import ShellError
from app.lexer import Lexer, text_parts
from app.nodes import Word
from app.process import fork_child, wait_for

NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
SPECIAL = "?$!#@*-0123456789"
DIGITS = re.compile(r"\d+")
WHITESPACE = " \t\n"
OPERATORS = (":-", ":=", ":+", ":?", "-", "=", "+", "?", "##", "#", "%%", "%")
SUBSTITUTION = re.compile(r"[$`]")
BACKTICK_ESCAPE = re.compile(r"\\([$`\\])")
GLOB = re.compile(r"[*?\[]")


class Positional(list):
    def __init__(self, items, star):
        super().__init__(items)
        self.star = star


class Field(list):
    vanish = False


def flatten(value):
    return " ".join(value) if isinstance(value, Positional) else value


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


def ifs_pattern(ifs):
    space = "".join(char for char in ifs if char in WHITESPACE)
    other = "".join(char for char in ifs if char not in WHITESPACE)
    blank = "[%s]" % re.escape(space) if space else ""
    if other:
        pattern = "%s[%s]%s" % (blank + "*" if blank else "", re.escape(other), blank + "*" if blank else "")
        if blank:
            pattern += "|%s+" % blank
    else:
        pattern = blank + "+"
    return space, other, pattern


def split_ifs(value, ifs):
    space, other, pattern = ifs_pattern(ifs)
    leading = bool(space) and value[:1] != "" and value[0] in space
    trailing = bool(space) and value[-1:] != "" and value[-1] in space
    stripped = value.strip(space) if space else value
    if not stripped:
        return [], leading, False
    pieces = re.split(pattern, stripped)
    if other and pieces[-1] == "":
        pieces.pop()
    return pieces, leading, trailing


def trim(value, pattern, operator):
    matcher = re.compile(fnmatch.translate(pattern))
    lengths = range(len(value) + 1)
    if len(operator) == 2:
        lengths = reversed(lengths)
    for length in lengths:
        if operator[0] == "#" and matcher.match(value[:length]):
            return value[length:]
        if operator[0] == "%" and matcher.match(value[len(value) - length :]):
            return value[: len(value) - length]
    return value


def pattern_regex(pattern):
    translated = fnmatch.translate(pattern)
    for anchor in ("\\Z", "\\z"):
        if translated.endswith(anchor):
            return translated[: -len(anchor)]
    return translated


def replace(value, spec):
    everything = spec.startswith("/")
    anchor = spec[:1] if spec[:1] in "#%" else ""
    pattern, _, replacement = spec[1 if everything or anchor else 0 :].partition("/")
    if not pattern:
        return value
    regex = pattern_regex(pattern)
    if anchor == "#":
        regex = "\\A" + regex
    elif anchor == "%":
        regex = regex + "\\Z"
    return re.sub(regex, lambda match: replacement, value, count=0 if everything else 1)


def substring(value, spec):
    offset_text, colon, length_text = spec.partition(":")
    try:
        offset = int(offset_text.strip() or "0")
        length = int(length_text.strip()) if colon else None
    except ValueError:
        raise ShellError("%s: substring expression is not a number" % spec.strip())
    if offset < 0:
        offset = max(len(value) + offset, 0)
    if length is None:
        return value[offset:]
    if length < 0:
        return value[offset : len(value) + length]
    return value[offset : offset + length]


def change_case(value, operator):
    convert = str.upper if operator[0] == "^" else str.lower
    if len(operator) == 2:
        return convert(value)
    return convert(value[:1]) + value[1:]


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
        self.status = None

    def fields(self, word, split=True):
        return self.finish(self.collect(word, split), split)

    def pattern(self, word):
        chunks = [chunk for field in self.collect(word, False) for chunk in field]
        return "".join(glob.escape(piece) if quoted else piece for piece, quoted in chunks)

    def collect(self, word, split):
        fields = [Field()]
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
                if isinstance(value, Positional):
                    self.spread(fields, value, part.quoted, split)
                elif expanded and split and not part.quoted:
                    self.split_into(fields, value)
                else:
                    fields[-1].append((value, part.quoted))
        return fields

    def spread(self, fields, values, quoted, split):
        if not split:
            fields[-1].append((" ".join(values), quoted))
        elif quoted and values.star:
            fields[-1].append((self.shell.get("IFS", " ")[:1].join(values), True))
        elif quoted and not values:
            fields[-1].vanish = True
        else:
            for index, item in enumerate(values):
                if index:
                    fields.append(Field())
                if quoted:
                    fields[-1].append((item, True))
                else:
                    self.split_into(fields, item)

    def split_into(self, fields, value):
        ifs = self.shell.get("IFS", WHITESPACE)
        if not ifs:
            fields[-1].append((value, False))
            return
        pieces, leading, trailing = split_ifs(value, ifs)
        if leading and fields[-1]:
            fields.append(Field())
        for index, piece in enumerate(pieces):
            if index:
                fields.append(Field())
            fields[-1].append((piece, not piece))
        if trailing and pieces:
            fields.append(Field())

    def words(self, words):
        return [field for word in words for expanded in expand_braces(word) for field in self.fields(expanded)]

    def single(self, word):
        return "".join(self.fields(word, split=False))

    def finish(self, fields, match_files):
        globbing = "f" not in self.shell.options
        result = []
        for chunks in fields:
            text = "".join(piece for piece, _ in chunks)
            if match_files and globbing and any(GLOB.search(piece) for piece, quoted in chunks if not quoted):
                pattern = "".join(glob.escape(piece) if quoted else piece for piece, quoted in chunks)
                matches = sorted(glob.glob(pattern))
                if matches:
                    result.extend(matches)
                    continue
            if text or (any(quoted for _, quoted in chunks) and not chunks.vanish):
                result.append(text)
        return result

    def scan(self, text):
        segments = []
        literal = 0
        position = 0
        while True:
            match = SUBSTITUTION.search(text, position)
            if match is None:
                break
            dollar = match.start()
            found = self.backtick(text, dollar) if match.group() == "`" else self.dollar(text, dollar)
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

    def backtick(self, text, at):
        end = Lexer(text)._backtick_end(at)
        return self.command_output(BACKTICK_ESCAPE.sub(r"\1", text[at + 1 : end - 1])), end

    def command_output(self, source):
        read_end, write_end = os.pipe()
        pid = fork_child(lambda: self._capture(source, read_end, write_end))
        os.close(write_end)
        chunks = []
        while True:
            data = os.read(read_end, 65536)
            if not data:
                break
            chunks.append(data)
        os.close(read_end)
        self.status = wait_for(pid)
        return b"".join(chunks).decode("utf-8", "surrogateescape").rstrip("\n")

    def _capture(self, source, read_end, write_end):
        os.dup2(write_end, 1)
        os.close(read_end)
        os.close(write_end)
        self.shell.enter_subshell()
        return self.shell.run(source)

    def dollar(self, text, at):
        if text.startswith("(", at + 1):
            end = Lexer(text)._substitution_end(at)
            if text.startswith("((", at + 1) and text.endswith("))", at, end):
                expression = "".join(flatten(value) for value, _ in self.scan(text[at + 3 : end - 2]))
                return str(evaluate(self.shell, expression)), end
            return self.command_output(text[at + 2 : end - 1]), end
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
        if len(expression) > 1 and expression[0] == "#" and self.parameter_name(expression[1:]) == expression[1:]:
            return str(len(self.plain(expression[1:])))
        name = self.parameter_name(expression)
        if name is None:
            raise ShellError("${%s}: bad substitution" % expression)
        rest = expression[len(name) :]
        if not rest:
            return self.parameter(name)
        for operator in OPERATORS:
            if rest.startswith(operator):
                return self.operate(name, operator, rest[len(operator) :])
        value = self.plain(name)
        if rest in ("^", "^^", ",", ",,"):
            return change_case(value, rest)
        if rest.startswith("/"):
            return replace(value, self.text(rest[1:]))
        if rest.startswith(":"):
            return substring(value, self.text(rest[1:]))
        raise ShellError("${%s}: bad substitution" % expression)

    def parameter_name(self, expression):
        match = NAME.match(expression) or DIGITS.match(expression)
        if match:
            return match.group()
        if expression[:1] and expression[0] in SPECIAL:
            return expression[0]
        return None

    def is_set(self, name):
        shell = self.shell
        if name in ("@", "*"):
            return bool(shell.positional)
        if name == "!":
            return shell.last_background is not None
        if name.isdigit():
            return int(name) <= len(shell.positional)
        return name in SPECIAL or shell.get(name) is not None

    def plain(self, name):
        return flatten(self.parameter(name))

    def text(self, raw):
        return self.single(Word(text_parts(raw)))

    def operate(self, name, operator, word):
        value = self.plain(name) if self.is_set(name) else None
        if operator[0] in "#%":
            return trim(value or "", self.text(word), operator)
        missing = value is None or (operator.startswith(":") and value == "")
        kind = operator[-1]
        if kind == "+":
            return "" if missing else self.text(word)
        if not missing:
            return value
        if kind == "-":
            return self.text(word)
        if kind == "=":
            if not NAME.fullmatch(name):
                raise ShellError("$%s: cannot assign in this way" % name)
            self.shell.set(name, self.text(word))
            return self.shell.get(name)
        raise ShellError("%s: %s" % (name, self.text(word) or "parameter null or not set"))

    def parameter(self, name):
        shell = self.shell
        if name == "?":
            return str(shell.status)
        if name == "$":
            return str(shell.pid)
        if name == "!":
            return "" if shell.last_background is None else str(shell.last_background)
        if name == "#":
            return str(len(shell.positional))
        if name in ("@", "*"):
            return Positional(shell.positional, name == "*")
        if name == "-":
            return "".join(sorted(shell.options))
        if name.isdigit():
            number = int(name)
            if number == 0:
                return shell.name
            if number <= len(shell.positional):
                return shell.positional[number - 1]
        else:
            value = shell.get(name)
            if value is not None:
                return value
        if "u" in shell.options:
            raise ShellError("%s: unbound variable" % name)
        return ""


def expand_single(shell, word):
    return Expander(shell).single(word)


def expand_words(shell, words):
    return Expander(shell).words(words)
