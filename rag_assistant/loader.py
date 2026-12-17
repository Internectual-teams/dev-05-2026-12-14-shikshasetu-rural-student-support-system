"""Curriculum document loader for the ShikshaSetu RAG assistant."""

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Optional, Sequence, Tuple

from rag_assistant.exceptions import DocumentLoadError

DEFAULT_SUPPORTED_EXTENSIONS: Tuple[str, ...] = (".txt", ".md")


@dataclass(frozen=True)
class CurriculumDocument:
    """Represents a loaded curriculum or guideline document."""

    doc_id: str
    title: str
    source_path: str
    content: str


def _derive_title(content: str, file_path: Path) -> str:
    """Extract a readable title from the first heading/line or fall back to filename."""
    for raw_line in content.splitlines():
        stripped = raw_line.strip().lstrip("#").strip()
        if stripped:
            return stripped[:120]
    return file_path.stem.replace("_", " ").title()


def load_document(file_path: Path, base_dir: Optional[Path] = None) -> CurriculumDocument:
    """Load and validate a single curriculum document from disk."""
    if not isinstance(file_path, Path):
        file_path = Path(file_path)

    if not file_path.exists():
        raise DocumentLoadError(f"Document file does not exist: {file_path}")
    if not file_path.is_file():
        raise DocumentLoadError(f"Expected a file but got a directory: {file_path}")

    try:
        content = file_path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise DocumentLoadError(f"File is not valid UTF-8 text: {file_path}") from exc
    except OSError as exc:
        raise DocumentLoadError(f"Failed to read document '{file_path}': {exc}") from exc

    if not content.strip():
        raise DocumentLoadError(f"Document file is empty: {file_path}")

    if base_dir is not None:
        try:
            rel_path = file_path.resolve().relative_to(base_dir.resolve()).as_posix()
        except ValueError:
            rel_path = file_path.name
    else:
        rel_path = file_path.name

    return CurriculumDocument(
        doc_id=file_path.stem,
        title=_derive_title(content, file_path),
        source_path=rel_path,
        content=content,
    )


def load_curriculum_documents(
    directory: Path,
    extensions: Sequence[str] = DEFAULT_SUPPORTED_EXTENSIONS,
    recursive: bool = True,
) -> List[CurriculumDocument]:
    """Load all supported curriculum documents from a directory in sorted order."""
    if not isinstance(directory, Path):
        directory = Path(directory)

    if not directory.exists():
        raise DocumentLoadError(f"Curriculum directory does not exist: {directory}")
    if not directory.is_dir():
        raise DocumentLoadError(f"Curriculum path is not a directory: {directory}")

    normalized_exts = {ext.lower() if ext.startswith(".") else f".{ext.lower()}" for ext in extensions}
    if not normalized_exts:
        raise DocumentLoadError("At least one supported file extension must be provided.")

    iterator: Iterable[Path] = directory.rglob("*") if recursive else directory.glob("*")
    candidate_files = sorted(
        path for path in iterator if path.is_file() and path.suffix.lower() in normalized_exts
    )

    if not candidate_files:
        raise DocumentLoadError(
            f"No curriculum documents with extensions {sorted(normalized_exts)} found in: {directory}"
        )

    return [load_document(file_path, base_dir=directory) for file_path in candidate_files]
