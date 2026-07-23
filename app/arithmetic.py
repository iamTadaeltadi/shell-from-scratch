import re

from app.errors import ShellError

TOKEN = re.compile(
    r"\s*(?:(0[xX][0-9a-fA-F]+|\d+)|([A-Za-z_][A-Za-z0-9_]*)"
    r"|(\*\*|<<=|>>=|<<|>>|&&|\|\||\+\+|--|[-+*/%&|^]=|[=!<>]=|[-+*/%<>=!~&|^?:(),]))"
)
BINARY = (
    ("||",),
    ("&&",),
    ("|",),
    ("^",),
    ("&",),
    ("==", "!="),
    ("<", "<=", ">", ">="),
    ("<<", ">>"),
    ("+", "-"),
    ("*", "/", "%"),
)
ASSIGNMENTS = ("=", "+=", "-=", "*=", "/=", "%=", "<<=", ">>=", "&=", "^=", "|=")
MAX_DEPTH = 16


def wrap(value):
    return (value + 2**63) % 2**64 - 2**63


def number(text):
    if text[:2].lower() == "0x":
        return int(text, 16)
    if len(text) > 1 and text[0] == "0":
        try:
            return int(text, 8)
        except ValueError:
            raise ShellError("%s: value too great for base" % text)
    return int(text)


def compute(operator, left, right):
    if operator in ("/", "%"):
        if right == 0:
            raise ShellError("division by 0")
        quotient = abs(left) // abs(right)
        if (left < 0) != (right < 0):
            quotient = -quotient
        return quotient if operator == "/" else left - right * quotient
    if operator == "**":
        if right < 0:
            raise ShellError("exponent less than 0")
        return left**right
    if operator == "+":
        return left + right
    if operator == "-":
        return left - right
    if operator == "*":
        return left * right
    if operator == "<<":
        return left << (right % 64)
    if operator == ">>":
        return left >> (right % 64)
    if operator == "&":
        return left & right
    if operator == "|":
        return left | right
    if operator == "^":
        return left ^ right
    return int(
        {
            "==": left == right,
            "!=": left != right,
            "<": left < right,
            "<=": left <= right,
            ">": left > right,
            ">=": left >= right,
        }[operator]
    )


class Arithmetic:
    def __init__(self, shell, text, depth=0):
        self.shell = shell
        self.text = text
        self.depth = depth
        self.tokens = self._lex(text)
        self.index = 0

    def value(self):
        if not self.tokens:
            return 0
        node = self._comma()
        if self.index < len(self.tokens):
            raise self._error()
        return self._evaluate(node)

    def _error(self):
        return ShellError("%s: syntax error in expression" % self.text.strip())

    def _lex(self, text):
        tokens = []
        position = 0
        text = text.rstrip()
        while position < len(text):
            match = TOKEN.match(text, position)
            if match is None:
                raise self._error()
            digits, name, operator = match.groups()
            if digits is not None:
                tokens.append(("number", number(digits)))
            elif name is not None:
                tokens.append(("name", name))
            else:
                tokens.append(("operator", operator))
            position = match.end()
        return tokens

    def _peek(self, offset=0):
        index = self.index + offset
        return self.tokens[index] if index < len(self.tokens) else (None, None)

    def _accept(self, *operators):
        kind, value = self._peek()
        if kind == "operator" and value in operators:
            self.index += 1
            return value
        return None

    def _comma(self):
        node = self._assignment()
        while self._accept(","):
            node = ("comma", node, self._assignment())
        return node

    def _assignment(self):
        kind, name = self._peek()
        following = self._peek(1)
        if kind == "name" and following[0] == "operator" and following[1] in ASSIGNMENTS:
            self.index += 2
            return ("assign", name, following[1][:-1], self._assignment())
        return self._ternary()

    def _ternary(self):
        condition = self._binary(0)
        if not self._accept("?"):
            return condition
        when_true = self._assignment()
        if not self._accept(":"):
            raise self._error()
        return ("condition", condition, when_true, self._assignment())

    def _binary(self, level):
        if level == len(BINARY):
            return self._power()
        node = self._binary(level + 1)
        while True:
            operator = self._accept(*BINARY[level])
            if not operator:
                return node
            node = ("binary", operator, node, self._binary(level + 1))

    def _power(self):
        base = self._unary()
        if self._accept("**"):
            return ("binary", "**", base, self._power())
        return base

    def _unary(self):
        operator = self._accept("!", "~", "-", "+", "++", "--")
        if operator in ("++", "--"):
            kind, name = self._peek()
            if kind != "name":
                raise self._error()
            self.index += 1
            return ("step", name, 1 if operator == "++" else -1, True)
        if operator:
            return ("unary", operator, self._unary())
        return self._primary()

    def _primary(self):
        kind, value = self._peek()
        if kind == "number":
            self.index += 1
            return ("number", value)
        if kind == "name":
            self.index += 1
            operator = self._accept("++", "--")
            if operator:
                return ("step", value, 1 if operator == "++" else -1, False)
            return ("name", value)
        if self._accept("("):
            node = self._comma()
            if not self._accept(")"):
                raise self._error()
            return node
        raise self._error()

    def _lookup(self, name):
        text = (self.shell.get(name) or "").strip()
        if not text:
            return 0
        if re.fullmatch(r"-?\d+", text):
            return int(text)
        if self.depth >= MAX_DEPTH:
            raise ShellError("%s: expression recursion level exceeded" % name)
        return Arithmetic(self.shell, text, self.depth + 1).value()

    def _store(self, name, value):
        self.shell.set(name, str(wrap(value)))
        return wrap(value)

    def _evaluate(self, node):
        kind = node[0]
        if kind == "number":
            return node[1]
        if kind == "name":
            return self._lookup(node[1])
        if kind == "unary":
            value = self._evaluate(node[2])
            return wrap({"!": int(not value), "~": ~value, "-": -value, "+": value}[node[1]])
        if kind == "binary":
            left = self._evaluate(node[2])
            if node[1] == "&&":
                return int(bool(left) and bool(self._evaluate(node[3])))
            if node[1] == "||":
                return int(bool(left) or bool(self._evaluate(node[3])))
            return wrap(compute(node[1], left, self._evaluate(node[3])))
        if kind == "condition":
            return self._evaluate(node[2] if self._evaluate(node[1]) else node[3])
        if kind == "comma":
            self._evaluate(node[1])
            return self._evaluate(node[2])
        if kind == "assign":
            value = self._evaluate(node[3])
            if node[2]:
                value = compute(node[2], self._lookup(node[1]), value)
            return self._store(node[1], value)
        previous = self._lookup(node[1])
        updated = self._store(node[1], previous + node[2])
        return updated if node[3] else previous


def evaluate(shell, text):
    return Arithmetic(shell, text).value()
