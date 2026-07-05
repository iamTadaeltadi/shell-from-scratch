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
