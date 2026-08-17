import re
from dataclasses import replace

from app.errors import IncompleteInput, ShellSyntaxError
from app.lexer import NEWLINE, OPERATOR, REDIRECT, WORD, Part, tokenize
from app.nodes import AndOr, Case, For, Function, Group, If, Loop, Negated, Pipeline, Redirect, Sequence, Simple, Subshell, Word

CLOSERS = ("then", "elif", "else", "fi", "do", "done", "esac", "}")
IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\Z")
ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")


def split_assignment(token):
    first = token.parts[0]
    if first.quoted or not first.expand:
        return None
    match = ASSIGNMENT.match(first.text)
    if match is None:
        return None
    rest = first.text[match.end() :]
    parts = ((Part(rest),) if rest else ()) + token.parts[1:]
    return match.group()[:-1], Word(parts)


class Parser:
    def __init__(self, tokens, source="", aliases=None):
        self.tokens = tokens
        self.source = source
        self.aliases = aliases or {}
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

    def _at_end(self, stop):
        token = self._current()
        if token is None:
            return True
        if token.kind == OPERATOR:
            return token.text in stop
        return token.plain is not None and token.plain in stop

    def _expect_word(self, text):
        if not self._is_word(text):
            raise self._unexpected()
        self._advance()

    def _block(self, *stop):
        body = self._sequence(stop)
        if not body.items:
            raise self._unexpected()
        return body

    def _with_redirects(self, node):
        while self._current() is not None and self._current().kind == REDIRECT:
            node.redirects.append(self._redirect())
        return node

    def _group(self):
        self._advance()
        body = self._block("}")
        self._expect_word("}")
        return self._with_redirects(Group(body))

    def _subshell(self):
        self._advance()
        body = self._block(")")
        if not self._is_operator(")"):
            raise self._unexpected()
        self._advance()
        return self._with_redirects(Subshell(body))

    def _if(self):
        self._advance()
        clauses = []
        otherwise = None
        while True:
            condition = self._block("then")
            self._expect_word("then")
            clauses.append((condition, self._block("elif", "else", "fi")))
            if self._is_word("elif"):
                self._advance()
                continue
            if self._is_word("else"):
                self._advance()
                otherwise = self._block("fi")
            self._expect_word("fi")
            return self._with_redirects(If(clauses, otherwise))

    def _do_block(self):
        self._expect_word("do")
        body = self._block("done")
        self._expect_word("done")
        return body

    def _loop(self):
        until = self._advance().plain == "until"
        condition = self._block("do")
        return self._with_redirects(Loop(condition, self._do_block(), until))

    def _for(self):
        self._advance()
        token = self._current()
        if token is None:
            raise self._unexpected()
        if token.plain is None or not IDENTIFIER.match(token.plain):
            raise ShellSyntaxError("`%s': not a valid identifier" % self.source[token.start : token.end])
        name = self._advance().plain
        self._skip_newlines()
        words = None
        if self._is_word("in"):
            self._advance()
            words = []
            while self._current() is not None and self._current().kind == WORD:
                words.append(Word(self._advance().parts))
        if self._is_operator(";"):
            self._advance()
        self._skip_newlines()
        return self._with_redirects(For(name, words, self._do_block()))

    def _word(self):
        token = self._current()
        if token is None or token.kind != WORD:
            raise self._unexpected()
        return Word(self._advance().parts)

    def _case(self):
        self._advance()
        subject = self._word()
        self._skip_newlines()
        self._expect_word("in")
        self._skip_newlines()
        arms = []
        while not self._is_word("esac"):
            if self._is_operator("("):
                self._advance()
            patterns = [self._word()]
            while self._is_operator("|"):
                self._advance()
                patterns.append(self._word())
            if not self._is_operator(")"):
                raise self._unexpected()
            self._advance()
            arms.append((patterns, self._sequence((";;", "esac"))))
            if self._is_operator(";;"):
                self._advance()
            self._skip_newlines()
        self._advance()
        return self._with_redirects(Case(subject, arms))

    def _starts_function(self):
        token = self._current()
        following = self.tokens[self.index + 1 : self.index + 3]
        return (
            token is not None
            and token.plain is not None
            and [(item.kind, item.text) for item in following] == [(OPERATOR, "("), (OPERATOR, ")")]
        )

    def _function(self):
        if self._is_word("function"):
            self._advance()
            name = self._word_text()
            if self._is_operator("("):
                self._advance()
                if not self._is_operator(")"):
                    raise self._unexpected()
                self._advance()
        else:
            name = self._word_text()
            self._advance()
            self._advance()
        self._skip_newlines()
        return Function(name, self._command())

    def _word_text(self):
        token = self._current()
        if token is None or token.plain is None:
            raise self._unexpected()
        return self._advance().plain

    def _sequence(self, stop=()):
        items = []
        texts = []
        self._skip_newlines()
        while not self._at_end(stop):
            first = self.index
            node = self._and_or()
            texts.append(self.source[self.tokens[first].start : self.tokens[self.index - 1].end])
            background = self._is_operator("&")
            if background or self._is_operator(";") or self._is_newline():
                self._advance()
            elif not self._at_end(stop):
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

    def _is_word(self, *texts):
        token = self._current()
        return token is not None and token.plain in texts

    def _pipeline(self):
        if self._is_word("!"):
            self._advance()
            return Negated(self._pipeline())
        commands = [self._command()]
        while self._is_operator("|"):
            self._advance()
            self._skip_newlines()
            commands.append(self._command())
        return Pipeline(commands) if len(commands) > 1 else commands[0]

    def _command(self):
        self._expand_alias()
        if self._is_word("{"):
            return self._group()
        if self._is_operator("("):
            return self._subshell()
        if self._is_word("if"):
            return self._if()
        if self._is_word("while", "until"):
            return self._loop()
        if self._is_word("for"):
            return self._for()
        if self._is_word("case"):
            return self._case()
        if self._is_word("function") or self._starts_function():
            return self._function()
        if self._is_word(*CLOSERS):
            raise self._unexpected()
        return self._simple()

    def _expand_alias(self):
        seen = set()
        while True:
            token = self._current()
            if token is None or token.plain not in self.aliases or token.plain in seen:
                return
            seen.add(token.plain)
            body = tokenize(self.aliases[token.plain])
            self.tokens[self.index : self.index + 1] = [replace(item, start=token.start, end=token.end) for item in body]

    def _simple(self):
        command = Simple([])
        while self._current() is not None:
            token = self._current()
            if token.kind == WORD:
                assignment = None if command.words else split_assignment(token)
                if assignment is None:
                    command.words.append(Word(token.parts))
                else:
                    command.assignments.append(assignment)
                self._advance()
            elif token.kind == REDIRECT:
                command.redirects.append(self._redirect())
            else:
                break
        if not command.words and not command.redirects and not command.assignments:
            raise self._unexpected()
        return command

    def _redirect(self):
        operator = self._advance()
        target = self._current()
        if target is None or target.kind != WORD:
            raise self._unexpected()
        self._advance()
        return Redirect(operator.fd, operator.text, Word(target.parts))


def parse(source, aliases=None):
    return Parser(tokenize(source), source, aliases).parse()
