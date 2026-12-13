"""
file_manager.py - Handles file storage, hashing, and integrity verification.

Files are stored in a local directory and identified by their SHA-256 hash,
which is also recorded on the blockchain.
"""

import hashlib
import os
import shutil
from pathlib import Path
from typing import Optional


class FileManager:
    """Manages the local shared-file store for a single peer node."""

    CHUNK_SIZE = 8192  # 8 KB read chunks

    def __init__(self, storage_dir: str = "shared_files"):
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(parents=True, exist_ok=True)

    # ── Hashing ───────────────────────────────────────────────────────

    @staticmethod
    def hash_file(filepath: str) -> str:
        """Compute SHA-256 hash of a file."""
        sha = hashlib.sha256()
        with open(filepath, "rb") as f:
            while chunk := f.read(FileManager.CHUNK_SIZE):
                sha.update(chunk)
        return sha.hexdigest()

    @staticmethod
    def hash_bytes(data: bytes) -> str:
        return hashlib.sha256(data).hexdigest()

    # ── Store / Retrieve ──────────────────────────────────────────────

    def store_file(self, source_path: str) -> dict:
        """
        Copy a file into the shared store.
        Returns metadata dict suitable for the blockchain.
        """
        source = Path(source_path)
        if not source.exists():
            raise FileNotFoundError(f"Source file not found: {source_path}")

        file_hash = self.hash_file(source_path)
        dest = self.storage_dir / f"{file_hash}_{source.name}"

        shutil.copy2(source_path, dest)

        return {
            "filename": source.name,
            "file_hash": file_hash,
            "size_bytes": source.stat().st_size,
            "stored_as": dest.name,
        }

    def store_bytes(self, filename: str, data: bytes) -> dict:
        """Store raw bytes (e.g. received from a peer) into the shared store."""
        file_hash = self.hash_bytes(data)
        stored_name = f"{file_hash}_{filename}"
        dest = self.storage_dir / stored_name

        with open(dest, "wb") as f:
            f.write(data)

        return {
            "filename": filename,
            "file_hash": file_hash,
            "size_bytes": len(data),
            "stored_as": stored_name,
        }

    def get_file_path(self, file_hash: str, filename: str) -> Optional[Path]:
        """Look up a file by its hash + original name."""
        target = self.storage_dir / f"{file_hash}_{filename}"
        return target if target.exists() else None

    def get_file_bytes(self, file_hash: str, filename: str) -> Optional[bytes]:
        """Read file contents by hash + name."""
        path = self.get_file_path(file_hash, filename)
        if path:
            return path.read_bytes()
        return None

    def verify_file(self, file_hash: str, filename: str) -> bool:
        """Verify that a stored file matches its expected hash."""
        path = self.get_file_path(file_hash, filename)
        if not path:
            return False
        return self.hash_file(str(path)) == file_hash

    def list_files(self) -> list:
        """List all files currently in the shared store."""
        files = []
        for f in sorted(self.storage_dir.iterdir()):
            if f.is_file():
                parts = f.name.split("_", 1)
                file_hash = parts[0] if len(parts) == 2 else "unknown"
                original_name = parts[1] if len(parts) == 2 else f.name
                files.append({
                    "filename": original_name,
                    "file_hash": file_hash,
                    "size_bytes": f.stat().st_size,
                    "stored_as": f.name,
                })
        return files

    def delete_file(self, file_hash: str, filename: str) -> bool:
        path = self.get_file_path(file_hash, filename)
        if path:
            path.unlink()
            return True
        return False

    def __repr__(self):
        count = sum(1 for _ in self.storage_dir.iterdir() if _.is_file())
        return f"<FileManager dir='{self.storage_dir}' files={count}>"
