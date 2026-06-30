import os


def expand_tilde(shell, text):
    if not text.startswith("~"):
        return text
    prefix, slash, rest = text.partition("/")
    if prefix == "~":
        home = shell.get("HOME")
        if home is None:
            return text
        return home + slash + rest
    expanded = os.path.expanduser(prefix)
    return text if expanded == prefix else expanded + slash + rest


def expand_single(shell, word):
    pieces = []
    for index, part in enumerate(word.parts):
        text = part.text
        if index == 0 and not part.quoted:
            text = expand_tilde(shell, text)
        pieces.append(text)
    return "".join(pieces)


def expand_words(shell, words):
    return [expand_single(shell, word) for word in words]
