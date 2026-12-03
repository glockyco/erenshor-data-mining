"""Application workflow for transactional clean-database builds.

The CLI resolves variant configuration and owns presentation.  This module
owns staging, builder invocation, and publication so a failed build can never
replace a previously published clean database.
"""

from __future__ import annotations

import os
import shutil
import sqlite3
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from loguru import logger

from erenshor.application.processor.build import build as build_clean_db
from erenshor.application.processor.item_public_view import report_path
from erenshor.application.processor.pictures import CATALOG_DIRECTORY, prune_catalog
from erenshor.infrastructure.config.paths import require_owned_write_path

# 20% above the clean database's size when it stores the public item view and not the complete
# facts. A database that outgrows it has usually started to repeat facts, so the build stops
# before it publishes one.
CLEAN_DATABASE_BUDGET_BYTES = 36_540_000


class CleanDatabaseBuilder(Protocol):
    """Production clean-database builder surface used by the workflow."""

    def __call__(
        self,
        *,
        raw_db_path: Path,
        clean_db_path: Path,
        mapping_json_path: Path,
        barriers_path: Path,
        dialog_hints_path: Path,
        export_dir: Path,
        images_dir: Path,
    ) -> None: ...


class CleanDatabaseWorkflowError(RuntimeError):
    """Raised when a builder does not produce a publishable clean database."""


@dataclass(frozen=True, slots=True)
class CleanDatabaseRequest:
    """Resolved inputs and destination for one clean-database build."""

    repo_root: Path
    raw_db_path: Path
    clean_db_path: Path
    mapping_json_path: Path
    barriers_path: Path
    dialog_hints_path: Path
    export_dir: Path
    images_dir: Path


@dataclass(frozen=True, slots=True)
class CleanDatabaseResult:
    """Observable output of a successful clean-database build."""

    clean_db_path: Path


class CleanDatabaseWorkflow:
    """Build into a sibling temporary path and atomically publish the result."""

    def __init__(
        self, builder: CleanDatabaseBuilder = build_clean_db, *, budget_bytes: int = CLEAN_DATABASE_BUDGET_BYTES
    ) -> None:
        self._builder = builder
        self._budget_bytes = budget_bytes

    def run(self, request: CleanDatabaseRequest) -> CleanDatabaseResult:
        """Run the production builder and publish only a successful output.

        The existing clean database is untouched until the builder returns and
        its staged output has been validated.  Any builder or publication error
        removes the staged file and propagates to the caller.  The builder only
        adds picture files to the catalog, so a failed build leaves every file
        that the published database references.  After publication, the catalog
        files that the new database does not reference are removed.
        """
        require_owned_write_path(request.clean_db_path, request.repo_root)
        require_owned_write_path(request.images_dir / CATALOG_DIRECTORY, request.repo_root)
        request.clean_db_path.parent.mkdir(parents=True, exist_ok=True)
        staged_path = self._make_staged_path(request.clean_db_path)

        try:
            logger.info(f"Building clean DB to staged path: {staged_path}")
            self._builder(
                raw_db_path=request.raw_db_path,
                clean_db_path=staged_path,
                mapping_json_path=request.mapping_json_path,
                barriers_path=request.barriers_path,
                dialog_hints_path=request.dialog_hints_path,
                export_dir=request.export_dir,
                images_dir=request.images_dir,
            )
            self._validate_staged_output(staged_path)
            staged_path.replace(request.clean_db_path)
            logger.info(f"Clean DB published: {request.clean_db_path}")
            # The builder reports what the public item view leaves out. It belongs to this database only.
            staged_report = report_path(staged_path)
            if staged_report.exists():
                staged_report.replace(report_path(request.clean_db_path))
            removed = prune_catalog(request.images_dir / CATALOG_DIRECTORY, request.clean_db_path)
            logger.info(f"Picture catalog: removed {removed} files that the database no longer references")
            return CleanDatabaseResult(clean_db_path=request.clean_db_path)
        finally:
            if staged_path.is_dir():
                shutil.rmtree(staged_path)
            else:
                staged_path.unlink(missing_ok=True)
            report_path(staged_path).unlink(missing_ok=True)

    @staticmethod
    def _make_staged_path(clean_db_path: Path) -> Path:
        fd, name = tempfile.mkstemp(
            prefix=f".{clean_db_path.name}.",
            suffix=".tmp",
            dir=clean_db_path.parent,
        )
        os.close(fd)
        staged_path = Path(name)
        staged_path.unlink()
        return staged_path

    def _validate_staged_output(self, staged_path: Path) -> None:
        if not staged_path.exists():
            raise CleanDatabaseWorkflowError(f"Clean database builder did not produce an output: {staged_path}")
        if not staged_path.is_file():
            raise CleanDatabaseWorkflowError(f"Clean database builder output is not a file: {staged_path}")
        if staged_path.stat().st_size == 0:
            raise CleanDatabaseWorkflowError(f"Clean database builder produced an empty output: {staged_path}")

        try:
            with sqlite3.connect(staged_path) as connection:
                result = connection.execute("PRAGMA quick_check").fetchone()
        except sqlite3.Error as error:
            raise CleanDatabaseWorkflowError(
                f"Clean database builder produced an invalid SQLite database: {staged_path}"
            ) from error
        if result != ("ok",):
            raise CleanDatabaseWorkflowError(
                f"Clean database builder produced an invalid SQLite database: {staged_path}"
            )
        size = staged_path.stat().st_size
        if size > self._budget_bytes:
            raise CleanDatabaseWorkflowError(
                f"The clean database is {size} bytes, above its budget of {self._budget_bytes} bytes: {staged_path}"
            )
        logger.info(f"Clean DB size: {size} bytes of a {self._budget_bytes} byte budget")


__all__ = [
    "CLEAN_DATABASE_BUDGET_BYTES",
    "CleanDatabaseBuilder",
    "CleanDatabaseRequest",
    "CleanDatabaseResult",
    "CleanDatabaseWorkflow",
    "CleanDatabaseWorkflowError",
]
