BUILTINS = {}


def builtin(*names):
    def register(function):
        for name in names:
            BUILTINS[name] = function
        return function

    return register
