"""Custom exception hierarchy for the ShikshaSetu Data Pipeline & CLI Tool.

Ticket: PY-0002-W4-03
"""

from typing import Any, Optional


class ShikshaSetuError(Exception):
    """Base exception for all ShikshaSetu application errors."""


class DataPipelineError(ShikshaSetuError):
    """Base exception for errors occurring within the data pipeline."""


class FileOperationError(DataPipelineError):
    """Raised when a file I/O operation (read, write, directory creation) fails."""

    def __init__(
        self,
        message: str,
        file_path: Optional[str] = None,
        operation: Optional[str] = None,
    ) -> None:
        self.file_path = file_path
        self.operation = operation
        details = []
        if operation:
            details.append(f"operation={operation}")
        if file_path:
            details.append(f"path={file_path!r}")
        suffix = f" ({', '.join(details)})" if details else ""
        super().__init__(f"{message}{suffix}")


class DataParsingError(DataPipelineError):
    """Raised when raw input data cannot be parsed (e.g., malformed CSV)."""

    def __init__(
        self,
        message: str,
        file_path: Optional[str] = None,
        line_number: Optional[int] = None,
    ) -> None:
        self.file_path = file_path
        self.line_number = line_number
        details = []
        if file_path:
            details.append(f"path={file_path!r}")
        if line_number is not None:
            details.append(f"line={line_number}")
        suffix = f" ({', '.join(details)})" if details else ""
        super().__init__(f"{message}{suffix}")


class DataValidationError(DataPipelineError):
    """Base exception for data validation failures."""

    def __init__(
        self,
        message: str,
        row_number: Optional[int] = None,
        column: Optional[str] = None,
        value: Any = None,
    ) -> None:
        self.row_number = row_number
        self.column = column
        self.value = value
        details = []
        if row_number is not None:
            details.append(f"row={row_number}")
        if column:
            details.append(f"column={column!r}")
        if value is not None:
            details.append(f"value={value!r}")
        suffix = f" ({', '.join(details)})" if details else ""
        super().__init__(f"{message}{suffix}")


class MissingColumnError(DataValidationError):
    """Raised when one or more required columns are missing from the CSV header."""

    def __init__(self, missing_columns: list[str]) -> None:
        self.missing_columns = missing_columns
        cols = ", ".join(missing_columns)
        super().__init__(f"Missing required CSV columns: {cols}")


class EmptyDataError(DataValidationError):
    """Raised when the input file is empty or contains no data rows."""


class InvalidRecordError(DataValidationError):
    """Raised when an individual data record fails schema or range validation."""


class CLIExecutionError(ShikshaSetuError):
    """Raised when CLI argument validation or command execution fails."""
