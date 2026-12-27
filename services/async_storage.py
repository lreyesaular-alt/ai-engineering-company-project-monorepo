from pathlib import Path
from uuid import UUID


UPLOAD_DIR = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "async_uploads"
)

MAX_FILE_SIZE = 10 * 1024 * 1024


def get_upload_path(task_id: str | UUID) -> Path:
    identifier = UUID(str(task_id))

    return UPLOAD_DIR / f"{identifier.hex}.csv"


def validate_upload_path(
    file_path: str,
    task_id: str | UUID,
) -> Path:
    expected = get_upload_path(task_id)
    candidate = Path(file_path)

    if not candidate.is_absolute():
        raise ValueError("Ruta relativa no permitida.")

    if UPLOAD_DIR.resolve() != UPLOAD_DIR:
        raise ValueError("Directorio redirigido no permitido.")

    if candidate.is_symlink() or expected.is_symlink():
        raise ValueError("Enlace simbolico no permitido.")

    if candidate != expected:
        raise ValueError("Ruta de archivo no autorizada.")

    if candidate.resolve() != expected:
        raise ValueError("Ruta redirigida no permitida.")

    return expected