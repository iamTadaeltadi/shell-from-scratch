from app.errors import IncompleteInput, ShellSyntaxError
from app.lexer import NEWLINE, OPERATOR, REDIRECT, WORD, tokenize
from app.nodes import AndOr, Pipeline, Redirect, Sequence, Simple, Word


class Parser:
    def __init__(self, tokens, source=""):
        self.tokens = tokens
        self.source = source
        self.index = 0

    def parse(self):
        node = self._sequence()
        if self._current() is not None:
            raise self._unexpected()
        return node

    def _current(self):
        return self.tokens[self.index] if self.index < len(self.tokens) else None

    def _advance(self):
        token = self.tokens[self.index]
        self.index += 1
        return token

    def _is_operator(self, *texts):
        token = self._current()
        return token is not None and token.kind == OPERATOR and token.text in texts

    def _unexpected(self):
        token = self._current()
        if token is None:
            return IncompleteInput("syntax error: unexpected end of input")
        text = "newline" if token.text == "\n" else token.text or "".join(part.text for part in token.parts)
        return ShellSyntaxError("syntax error near unexpected token `%s'" % text)

    def _is_newline(self):
        token = self._current()
        return token is not None and token.kind == NEWLINE

    def _skip_newlines(self):
        while self._is_newline():
            self._advance()

    def _sequence(self):
        items = []
        texts = []
        self._skip_newlines()
        while self._current() is not None:
            first = self.index
            node = self._and_or()
            texts.append(self.source[self.tokens[first].start : self.tokens[self.index - 1].end])
            background = self._is_operator("&")
            if background or self._is_operator(";") or self._is_newline():
                self._advance()
            elif self._current() is not None:
                raise self._unexpected()
            items.append((node, background))
            self._skip_newlines()
        return Sequence(items, texts)

    def _and_or(self):
        first = self._pipeline()
        rest = []
        while self._is_operator("&&", "||"):
            operator = self._advance().text
            self._skip_newlines()
            rest.append((operator, self._pipeline()))
        return AndOr(first, rest) if rest else first

    def _pipeline(self):
        commands = [self._simple()]
        while self._is_operator("|"):
            self._advance()
            self._skip_newlines()
            commands.append(self._simple())
        return Pipeline(commands) if len(commands) > 1 else commands[0]

    def _simple(self):
        command = Simple([])
        while self._current() is not None:
            token = self._current()
            if token.kind == WORD:
                command.words.append(Word(self._advance().parts))
            elif token.kind == REDIRECT:
                command.redirects.append(self._redirect())
            else:
                break
        if not command.words and not command.redirects:
            raise self._unexpected()
        return command

    def _redirect(self):
        operator = self._advance()
        target = self._current()
        if target is None or target.kind != WORD:
            raise self._unexpected()
        self._advance()
        return Redirect(operator.fd, operator.text, Word(target.parts))


def parse(source):
    return Parser(tokenize(source), source).parse()
