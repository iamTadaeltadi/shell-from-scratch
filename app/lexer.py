from dataclasses import dataclass, field, replace

from app.errors import IncompleteInput

WORD = "word"
OPERATOR = "operator"
REDIRECT = "redirect"
NEWLINE = "newline"

BLANKS = " \t"
OPERATORS = ("&&", "||", ";;", "|", "&", ";", "(", ")")
REDIRECTS = ("&>>", "&>", ">>", ">&", "<<<", "<<-", "<<", "<&", ">", "<")
HEREDOC_ESCAPES = "\\$`"
WORD_BREAKS = BLANKS + "\n|&;()<>"
SPECIAL = "'\"\\$`"
DOUBLE_QUOTE_ESCAPES = '"\\$`'



@dataclass(frozen=True)
class Part:
    text: str
    quoted: bool = False
    expand: bool = True


@dataclass(frozen=True)
class Token:
    kind: str
    text: str = ""
    parts: tuple = ()
    fd: int = None
    start: int = field(default=0, compare=False)
    end: int = field(default=0, compare=False)

    @property
    def plain(self):
        if self.kind == WORD and len(self.parts) == 1 and not self.parts[0].quoted:
            return self.parts[0].text
        return None


def merge(parts):
    merged = []
    for part in parts:
        if merged and (merged[-1].quoted, merged[-1].expand) == (part.quoted, part.expand):
            merged[-1] = Part(merged[-1].text + part.text, part.quoted, part.expand)
        else:
            merged.append(part)
    return merged


class Lexer:
    def __init__(self, source, breaks=WORD_BREAKS):
        self.source = source
        self.position = 0
        self.breaks = breaks

    def tokenize(self):
        tokens = []
        pending = []
        while True:
            self._skip_blanks()
            start = self.position
            token = self._next()
            if token is None:
                if pending:
                    raise IncompleteInput("unexpected end of input while looking for a here-document")
                return tokens
            tokens.append(replace(token, start=start, end=self.position))
            if len(tokens) > 1 and tokens[-2].kind == REDIRECT and tokens[-2].text in ("<<", "<<-") and token.kind == WORD:
                pending.append(len(tokens) - 1)
            if token.kind == NEWLINE:
                for index in pending:
                    tokens[index] = self._here_document(tokens[index], tokens[index - 1].text == "<<-")
                pending = []

    def _here_document(self, delimiter, strip_tabs):
        end_marker = "".join(part.text for part in delimiter.parts)
        literal = any(part.quoted for part in delimiter.parts)
        lines = []
        while True:
            if self.position >= len(self.source):
                raise IncompleteInput("here-document delimited by end of input (wanted `%s')" % end_marker)
            newline = self.source.find("\n", self.position)
            stop = len(self.source) if newline < 0 else newline
            line = self.source[self.position : stop]
            self.position = stop + (0 if newline < 0 else 1)
            if strip_tabs:
                line = line.lstrip("\t")
            if line == end_marker:
                break
            lines.append(line + "\n")
        body = "".join(lines)
        if literal:
            return replace(delimiter, parts=(Part(body, quoted=True, expand=False),))
        return replace(delimiter, parts=tuple(merge(self._here_parts(body))))

    def _here_parts(self, body):
        parts = [Part("", quoted=True)]
        index = 0
        start = 0
        while index < len(body):
            if body[index] == "\\" and body[index + 1 : index + 2] and body[index + 1] in HEREDOC_ESCAPES:
                parts.append(Part(body[start:index], quoted=True))
                parts.append(Part(body[index + 1], quoted=True, expand=False))
                index += 2
                start = index
            elif body[index] == "\\" and body[index + 1 : index + 2] == "\n":
                parts.append(Part(body[start:index], quoted=True))
                index += 2
                start = index
            else:
                index += 1
        parts.append(Part(body[start:], quoted=True))
        return parts

    def _peek(self, offset=0):
        index = self.position + offset
        return self.source[index] if index < len(self.source) else ""

    def _skip_blanks(self):
        while self._peek() and self._peek() in BLANKS:
            self.position += 1

    def _next(self):
        if self._peek() == "#":
            while self._peek() and self._peek() != "\n":
                self.position += 1
        if not self._peek():
            return None
        if self._peek() == "\n":
            self.position += 1
            return Token(NEWLINE, "\n")
        redirect = self._redirect(None)
        if redirect:
            return redirect
        for text in OPERATORS:
            if self.source.startswith(text, self.position):
                self.position += len(text)
                return Token(OPERATOR, text)
        word = self._word()
        if word.plain and word.plain.isdigit() and self._peek() and self._peek() in "<>":
            return self._redirect(int(word.plain))
        return word

    def _redirect(self, fd):
        for text in REDIRECTS:
            if self.source.startswith(text, self.position):
                self.position += len(text)
                return Token(REDIRECT, text, fd=fd)
        return None

    def _ends_word(self, char):
        return char in self.breaks

    def text_parts(self):
        parts = []
        while self._peek():
            self._read_part(parts)
        return tuple(merge(parts))

    def _word(self):
        parts = []
        while self._peek() and not self._ends_word(self._peek()):
            self._read_part(parts)
        return Token(WORD, parts=tuple(merge(parts)))

    def _read_part(self, parts):
        if self._peek() == "'":
            return parts.append(self._single_quoted())
        if self._peek() == '"':
            return self._double_quoted(parts)
        if self._peek() == "\\":
            return self._escaped(parts)
        start = self.position
        if self._peek() == "$" and self._peek(1) and self._peek(1) in "({":
            self.position = self._substitution_end(start)
        elif self._peek() == "`":
            self.position = self._backtick_end(start)
        else:
            self.position += 1
        while self._peek() and not self._ends_word(self._peek()) and self._peek() not in SPECIAL:
            self.position += 1
        parts.append(Part(self.source[start : self.position]))

    def _single_quoted(self):
        end = self.source.find("'", self.position + 1)
        if end < 0:
            raise IncompleteInput("unexpected end of input while looking for matching `''")
        text = self.source[self.position + 1 : end]
        self.position = end + 1
        return Part(text, quoted=True, expand=False)

    def _double_quoted(self, parts):
        self.position += 1
        parts.append(Part("", quoted=True))
        start = self.position
        while self._peek() != '"':
            if not self._peek():
                raise IncompleteInput("unexpected end of input while looking for matching `\"'")
            if self._peek() == "\\" and self._peek(1) and self._peek(1) in DOUBLE_QUOTE_ESCAPES:
                parts.append(Part(self.source[start : self.position], quoted=True))
                parts.append(Part(self._peek(1), quoted=True, expand=False))
                self.position += 2
                start = self.position
            elif self._peek() == "$" and self._peek(1) and self._peek(1) in "({":
                self.position = self._substitution_end(self.position)
            elif self._peek() == "`":
                self.position = self._backtick_end(self.position)
            else:
                self.position += 1
        parts.append(Part(self.source[start : self.position], quoted=True))
        self.position += 1

    def _substitution_end(self, start):
        opener = self.source[start + 1]
        closer = ")" if opener == "(" else "}"
        depth = 0
        index = start + 1
        while index < len(self.source):
            char = self.source[index]
            if char == "\\":
                index += 2
                continue
            if char == "'":
                index = self._find("'", index + 1) + 1
                continue
            if char == '"':
                index = self._double_quote_end(index) + 1
                continue
            if char == opener:
                depth += 1
            elif char == closer:
                depth -= 1
                if depth == 0:
                    return index + 1
            index += 1
        raise IncompleteInput("unexpected end of input while looking for matching `%s'" % closer)

    def _double_quote_end(self, start):
        index = start + 1
        while index < len(self.source):
            char = self.source[index]
            if char == "\\":
                index += 2
            elif char == '"':
                return index
            elif char == "$" and self.source[index + 1 : index + 2] in ("(", "{"):
                index = self._substitution_end(index)
            else:
                index += 1
        raise IncompleteInput("unexpected end of input while looking for matching `\"'")

    def _backtick_end(self, start):
        index = start + 1
        while index < len(self.source):
            if self.source[index] == "\\":
                index += 2
            elif self.source[index] == "`":
                return index + 1
            else:
                index += 1
        raise IncompleteInput("unexpected end of input while looking for matching ``'")

    def _find(self, char, start):
        end = self.source.find(char, start)
        if end < 0:
            raise IncompleteInput("unexpected end of input while looking for matching `%s'" % char)
        return end

    def _escaped(self, parts):
        following = self._peek(1)
        self.position += 2
        if following and following != "\n":
            parts.append(Part(following, quoted=True, expand=False))


def tokenize(source):
    return Lexer(source).tokenize()


def words(source):
    return ["".join(part.text for part in token.parts) for token in tokenize(source) if token.kind == WORD]


def text_parts(source):
    return Lexer(source, breaks="").text_parts()
