import os


def write(fd, text):
    data = text.encode("utf-8", "surrogateescape")
    try:
        while data:
            data = data[os.write(fd, data) :]
    except OSError:
        return False
    return True


def out(text):
    return write(1, text)


def err(text):
    return write(2, text)
