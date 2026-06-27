import os


def is_executable(path):
    return os.path.isfile(path) and os.access(path, os.X_OK)


def find_program(name, search_path):
    if not name:
        return None
    if "/" in name:
        return name if is_executable(name) else None
    for directory in search_path.split(os.pathsep):
        candidate = os.path.join(directory or ".", name)
        if is_executable(candidate):
            return candidate
    return None


def list_programs(search_path):
    names = set()
    for directory in search_path.split(os.pathsep):
        try:
            entries = os.listdir(directory or ".")
        except OSError:
            continue
        for entry in entries:
            if is_executable(os.path.join(directory or ".", entry)):
                names.add(entry)
    return sorted(names)
