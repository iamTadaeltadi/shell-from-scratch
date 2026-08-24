import re

from app.errors import ShellError

EVENT = re.compile(r"!(!|-?\d+|[^\s!=(\"']+)")


class History:
    def __init__(self):
        self.entries = []
        self.saved = 0

    def add(self, line):
        line = line.strip("\n")
        if line.strip():
            self.entries.append(line)

    def load(self, path):
        self.read(path)
        self.saved = len(self.entries)

    def read(self, path):
        with open(path) as handle:
            for line in handle:
                self.add(line)

    def write(self, path):
        self._save(path, "w", self.entries)

    def append(self, path):
        self._save(path, "a", self.entries[self.saved :])

    def clear(self):
        self.entries = []
        self.saved = 0

    def listing(self, count=None):
        start = 0 if count is None else max(len(self.entries) - count, 0)
        return [(index + 1, self.entries[index]) for index in range(start, len(self.entries))]

    def _save(self, path, mode, entries):
        with open(path, mode) as handle:
            for entry in entries:
                handle.write(entry + "\n")
        self.saved = len(self.entries)

    def event(self, reference):
        if reference == "!":
            index = len(self.entries) - 1
        elif reference.lstrip("-").isdigit():
            number = int(reference)
            index = len(self.entries) + number if number < 0 else number - 1
        else:
            matches = [position for position, entry in enumerate(self.entries) if entry.startswith(reference)]
            index = matches[-1] if matches else -1
        if not 0 <= index < len(self.entries):
            raise ShellError("!%s: event not found" % reference)
        return self.entries[index]

    def expand(self, line):
        pieces = []
        position = 0
        quoted = False
        changed = False
        while position < len(line):
            char = line[position]
            if char == "\\" and position + 1 < len(line):
                pieces.append(line[position : position + 2] if line[position + 1] != "!" or quoted else "!")
                changed = changed or (line[position + 1] == "!" and not quoted)
                position += 2
                continue
            if char == "'":
                quoted = not quoted
            match = EVENT.match(line, position) if char == "!" and not quoted else None
            if match is None:
                pieces.append(char)
                position += 1
                continue
            pieces.append(self.event(match.group(1)))
            changed = True
            position = match.end()
        return "".join(pieces), changed
