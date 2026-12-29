"""Compiler diagnostics: every failure carries a source position."""


class CompileError(Exception):
    def __init__(self, message, line=None, col=None):
        super().__init__(message)
        self.message = message
        self.line = line
        self.col = col

    def format(self, filename="<source>"):
        if self.line is not None:
            return f"{filename}:{self.line}:{self.col}: error: {self.message}"
        return f"{filename}: error: {self.message}"
