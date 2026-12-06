"""Safe diagnostic categories for local operator commands."""


class MartError(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code
