from __future__ import annotations


class AppError(Exception):
    """An expected failure with a stable, non-sensitive public code."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code
