import re

from app.lexer import Part
from app.nodes import Word

NUMBERS = re.compile(r"(-?\d+)\.\.(-?\d+)(?:\.\.(-?\d+))?\Z")
LETTERS = re.compile(r"([A-Za-z])\.\.([A-Za-z])(?:\.\.(-?\d+))?\Z")
PAIRS = {"{": "}", "(": ")"}


def closing(text, start):
    opener = text[start]
    depth = 0
    for index in range(start, len(text)):
        if text[index] == opener:
            depth += 1
        elif text[index] == PAIRS[opener]:
            depth -= 1
            if depth == 0:
                return index
    return None


def split_commas(body):
    pieces = []
    depth = 0
    start = 0
    for index, char in enumerate(body):
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
        elif char == "," and depth == 0:
            pieces.append(body[start:index])
            start = index + 1
    pieces.append(body[start:])
    return pieces


def sequence(first, last, step):
    step = abs(step) or 1
    if first <= last:
        return range(first, last + 1, step)
    return range(first, last - 1, -step)


def padded(text):
    digits = text.lstrip("-")
    return len(digits) > 1 and digits.startswith("0")


def range_items(body):
    match = NUMBERS.match(body)
    if match:
        first, last, step = match.groups()
        width = max(len(first), len(last)) if padded(first) or padded(last) else 0
        return ["%0*d" % (width, value) for value in sequence(int(first), int(last), int(step or 1))]
    match = LETTERS.match(body)
    if match:
        first, last, step = match.groups()
        return [chr(value) for value in sequence(ord(first), ord(last), int(step or 1))]
    return None


def find_group(text):
    index = 0
    while index < len(text):
        if text[index] == "$" and text[index + 1 : index + 2] in PAIRS:
            end = closing(text, index + 1)
            index = len(text) if end is None else end + 1
            continue
        if text[index] == "{":
            end = closing(text, index)
            if end is not None:
                body = text[index + 1 : end]
                alternatives = split_commas(body)
                if len(alternatives) == 1:
                    alternatives = range_items(body)
                if alternatives is not None:
                    return index, end, alternatives
        index += 1
    return None


def expand_text(text):
    found = find_group(text)
    if found is None:
        return [text]
    start, end, alternatives = found
    tails = expand_text(text[end + 1 :])
    return [
        text[:start] + middle + tail
        for alternative in alternatives
        for middle in expand_text(alternative)
        for tail in tails
    ]


def expand_braces(word):
    for index, part in enumerate(word.parts):
        if part.quoted or not part.expand or "{" not in part.text:
            continue
        texts = expand_text(part.text)
        if texts == [part.text]:
            continue
        tails = expand_braces(Word(word.parts[index + 1 :]))
        return [Word(word.parts[:index] + (Part(text),) + tail.parts) for text in texts for tail in tails]
    return [word]
