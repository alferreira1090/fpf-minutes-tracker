"""Private storage for the original reports used by ingestion and corrections."""
from pathlib import Path
from typing import Protocol


class ReportStore(Protocol):
    def save(self, sha: str, data: bytes, connection) -> str: ...
    def read(self, reference: str, connection) -> bytes: ...
    def save_pending(self, club_id: int, sha: str, data: bytes, connection) -> None: ...
    def read_pending(self, club_id: int, sha: str, connection) -> bytes | None: ...


class DirectoryReportStore:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.mkdir(parents=True, exist_ok=True)

    def save(self, sha: str, data: bytes, connection) -> str:
        path = self.path / f"{sha}.html"
        if not path.exists():
            path.write_bytes(data)
        return str(path)

    def read(self, reference: str, connection) -> bytes:
        return Path(reference).read_bytes()

    def save_pending(self, club_id: int, sha: str, data: bytes, connection) -> None:
        self.save(sha, data, connection)

    def read_pending(self, club_id: int, sha: str, connection) -> bytes | None:
        try:
            return self.read(str(self.path / f"{sha}.html"), connection)
        except FileNotFoundError:
            return None
