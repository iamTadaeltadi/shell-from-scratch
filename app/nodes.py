from dataclasses import dataclass, field


@dataclass
class Word:
    parts: tuple


@dataclass
class Redirect:
    fd: int
    operator: str
    target: Word


@dataclass
class Simple:
    words: list
    redirects: list = field(default_factory=list)
    assignments: list = field(default_factory=list)


@dataclass
class Pipeline:
    commands: list


@dataclass
class Group:
    body: object
    redirects: list = field(default_factory=list)


@dataclass
class Subshell:
    body: object
    redirects: list = field(default_factory=list)


@dataclass
class If:
    clauses: list
    otherwise: object = None
    redirects: list = field(default_factory=list)


@dataclass
class Loop:
    condition: object
    body: object
    until: bool = False
    redirects: list = field(default_factory=list)


@dataclass
class For:
    name: str
    words: list
    body: object
    redirects: list = field(default_factory=list)


@dataclass
class Case:
    word: Word
    arms: list
    redirects: list = field(default_factory=list)


@dataclass
class Function:
    name: str
    body: object


@dataclass
class Negated:
    command: object


@dataclass
class AndOr:
    first: object
    rest: list


@dataclass
class Sequence:
    items: list
    texts: list = field(default_factory=list, compare=False)
