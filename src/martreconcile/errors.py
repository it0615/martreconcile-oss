"""Safe diagnostic categories for local operator commands."""


class MartError(Exception):
    def __init__(self, code: str, **details: object) -> None:
        super().__init__(code)
        self.code = code
        self.details = details
