from app.errors import IncompleteInput, ShellSyntaxError
from app.lexer import OPERATOR, REDIRECT, WORD, tokenize
from app.nodes import Pipeline, Redirect, Simple, Word


class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.index = 0

    def parse(self):
        node = self._pipeline()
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

    def _pipeline(self):
        commands = [self._simple()]
        while self._is_operator("|"):
            self._advance()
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
    return Parser(tokenize(source)).parse()
