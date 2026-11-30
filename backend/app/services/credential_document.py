"""
OraVisionAI — Dentist Credential Documents

Validates the PDF or Word file a dentist attaches for verification, and builds the
download response. Stored documents are referenced as "storage:verification/<dentist>/<file>".
"""

from __future__ import annotations

import io
import re
import zipfile
from typing import Tuple
from urllib.parse import quote

from fastapi import HTTPException, Response, status

from app.models.dentist_verification import DentistVerification
from app.services.storage_service import StorageService

MAX_DOCUMENT_BYTES = 10 * 1024 * 1024
STORAGE_PREFIX = "storage:"

CONTENT_TYPES = {
    "pdf": "application/pdf",
    "doc": "application/msword",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}
_OLE_HEADER = bytes.fromhex("D0CF11E0A1B11AE1")


def clean_file_name(name: str) -> str:
    """The base name only, without control characters, short enough for the database."""
    base = re.split(r"[\\/]", name or "")[-1]
    base = "".join(ch for ch in base if ch.isprintable() and ch not in '"<>|:*?').strip()
    if len(base) > 200:
        stem, dot, extension = base.rpartition(".")
        base = f"{stem[:190]}{dot}{extension}"
    return base or "document"


def _is_word_package(data: bytes) -> bool:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as package:
            names = package.namelist()  # reads the index only, never unpacks
    except (zipfile.BadZipFile, ValueError, NotImplementedError):
        return False
    has_macros = any(name.lower().endswith("vbaproject.bin") for name in names)
    return "word/document.xml" in names and not has_macros


def validate_document(file_name: str, data: bytes) -> Tuple[str, str]:
    """Returns (extension, content type) or raises ValueError with a message for the user."""
    extension = file_name.rsplit(".", 1)[-1].lower() if "." in file_name else ""
    if extension not in CONTENT_TYPES:
        raise ValueError("Attach a PDF or Word document (.pdf, .doc or .docx).")
    if not data:
        raise ValueError("The attached file is empty.")
    if len(data) > MAX_DOCUMENT_BYTES:
        raise ValueError("The document is larger than 10 MB.")
    matches = {
        "pdf": lambda: data.startswith(b"%PDF-"),
        "doc": lambda: data.startswith(_OLE_HEADER),
        "docx": lambda: _is_word_package(data),
    }[extension]()
    if not matches:
        raise ValueError(
            f"This file is not a valid .{extension} document. Word files containing macros are not accepted."
        )
    return extension, CONTENT_TYPES[extension]


def document_response(verification: DentistVerification) -> Response:
    """The stored file as a download. Only files in this dentist's own folder can be served."""
    path = (verification.document_url or "").removeprefix(STORAGE_PREFIX)
    own_folder = f"verification/{verification.dentist_id}/"
    if (
        not (verification.document_url or "").startswith(STORAGE_PREFIX)
        or not path.startswith(own_folder)
        or ".." in path
    ):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This submission has no attached document.")
    try:
        data = StorageService.download_document(path)
    except FileNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "The attached document could not be found.")
    except RuntimeError:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Document storage is unreachable. Please try again.")

    extension = path.rsplit(".", 1)[-1]
    name = clean_file_name(verification.file_name)
    fallback = name.encode("ascii", "replace").decode().replace("?", "_")
    return Response(
        content=data,
        media_type=CONTENT_TYPES.get(extension, "application/octet-stream"),
        headers={"Content-Disposition": f"attachment; filename=\"{fallback}\"; filename*=UTF-8''{quote(name)}"},
    )
