class ShellError(Exception):
    def __init__(self, message, status=1):
        super().__init__(message)
        self.message = message
        self.status = status


class ExitShell(Exception):
    def __init__(self, status):
        super().__init__(status)
        self.status = status


class LoopControl(Exception):
    def __init__(self, levels=1):
        super().__init__(levels)
        self.levels = levels


class BreakLoop(LoopControl):
    pass


class ContinueLoop(LoopControl):
    pass


class ReturnFunction(Exception):
    def __init__(self, status):
        super().__init__(status)
        self.status = status


class ShellSyntaxError(ShellError):
    def __init__(self, message):
        super().__init__(message, 2)


class IncompleteInput(ShellSyntaxError):
    pass
