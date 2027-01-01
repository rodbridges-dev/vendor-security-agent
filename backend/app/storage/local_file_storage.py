from pathlib import Path
from uuid import uuid4


class LocalFileStorage:
    def __init__(self, base_path: str | Path) -> None:
        self.base_path = Path(base_path)

    def save(self, filename: str, content: bytes) -> str:
        self.base_path.mkdir(parents=True, exist_ok=True)

        stored_filename = f"{uuid4()}-{Path(filename).name}"
        file_path = self.base_path / stored_filename

        file_path.write_bytes(content)

        return str(file_path)
