"""Unit tests for GoogleSheetsPublisher."""

from pathlib import Path
from unittest.mock import MagicMock, Mock, patch

import pytest
from google.auth.exceptions import GoogleAuthError
from googleapiclient.errors import HttpError

from erenshor.infrastructure.publishers.sheets import (
    GoogleSheetsPublisher,
    PublishResult,
)


@pytest.fixture
def mock_credentials_file(tmp_path: Path) -> Path:
    """Create a temporary credentials file."""
    creds_file = tmp_path / "test-credentials.json"
    creds_file.write_text('{"type": "service_account", "client_email": "test@example.com"}')
    return creds_file


@pytest.fixture
def publisher(mock_credentials_file: Path) -> GoogleSheetsPublisher:
    """Create a publisher instance with mock credentials."""
    return GoogleSheetsPublisher(credentials_file=mock_credentials_file)


@pytest.fixture
def sample_rows() -> list[list[str | int]]:
    """Sample spreadsheet rows for testing."""
    return [
        ["ID", "Name", "Level"],  # Header
        ["item_1", "Sword", 10],
        ["item_2", "Shield", 15],
        ["item_3", "Potion", 5],
    ]


class TestGoogleSheetsPublisherInit:
    """Tests for GoogleSheetsPublisher initialization."""

    def test_init_creates_publisher(self, mock_credentials_file: Path) -> None:
        """Test that publisher can be initialized."""
        publisher = GoogleSheetsPublisher(credentials_file=mock_credentials_file)

        assert publisher.credentials_file == mock_credentials_file
        assert publisher._service is None


class TestGoogleSheetsPublisherAuth:
    """Tests for GoogleSheetsPublisher authentication."""

    def test_get_service_lazy_initialization(self, publisher: GoogleSheetsPublisher) -> None:
        """Test that service is lazily initialized."""
        assert publisher._service is None

        with (
            patch("erenshor.infrastructure.publishers.sheets.service_account"),
            patch("erenshor.infrastructure.publishers.sheets.build") as mock_build,
        ):
            mock_build.return_value = MagicMock()

            service = publisher._get_service()

            assert service is not None
            assert publisher._service is service  # Cached

    def test_service_transport_reads_large_compressed_tables(self, publisher: GoogleSheetsPublisher) -> None:
        """A table read that gzips beyond httplib2's default ratio still decodes."""
        import gzip
        import threading
        from http.server import BaseHTTPRequestHandler, HTTPServer

        body = b'{"values": [' + b'["cell"],' * 1_500_000 + b'["end"]]}'
        packed = gzip.compress(body)
        assert len(body) > 10 << 20 and len(body) / len(packed) > 100

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Encoding", "gzip")
                self.send_header("Content-Length", str(len(packed)))
                self.end_headers()
                self.wfile.write(packed)

            def log_message(self, *args: object) -> None:
                pass

        server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with (
                patch("erenshor.infrastructure.publishers.sheets.service_account"),
                patch("erenshor.infrastructure.publishers.sheets.build") as mock_build,
            ):
                publisher._get_service()
            transport = mock_build.call_args.kwargs["http"].http
            response, content = transport.request(f"http://127.0.0.1:{server.server_port}/")
        finally:
            server.shutdown()
        assert response.status == 200
        assert content == body

    def test_get_service_reuses_cached_service(self, publisher: GoogleSheetsPublisher) -> None:
        """Test that service is cached after first initialization."""
        mock_service = MagicMock()
        publisher._service = mock_service

        service = publisher._get_service()

        assert service is mock_service

    def test_get_service_missing_credentials_file(self, tmp_path: Path) -> None:
        """Test that missing credentials file raises error."""
        nonexistent_file = tmp_path / "nonexistent.json"
        publisher = GoogleSheetsPublisher(credentials_file=nonexistent_file)

        with pytest.raises(FileNotFoundError, match="Google credentials file not found"):
            publisher._get_service()

    def test_get_service_invalid_credentials(self, mock_credentials_file: Path) -> None:
        """Test that invalid credentials raise error."""
        publisher = GoogleSheetsPublisher(credentials_file=mock_credentials_file)

        with patch(
            "erenshor.infrastructure.publishers.sheets.service_account.Credentials.from_service_account_file"
        ) as mock_creds:
            mock_creds.side_effect = Exception("Invalid credentials")

            with pytest.raises(GoogleAuthError, match="Failed to authenticate"):
                publisher._get_service()

    def test_service_property_accessor(self, publisher: GoogleSheetsPublisher) -> None:
        """Test that service property works."""
        with (
            patch("erenshor.infrastructure.publishers.sheets.service_account"),
            patch("erenshor.infrastructure.publishers.sheets.build") as mock_build,
        ):
            mock_build.return_value = MagicMock()

            service = publisher.service

            assert service is not None


class TestGoogleSheetsPublisherPublish:
    """Tests for GoogleSheetsPublisher publish method."""

    def test_publish_empty_rows_raises_error(self, publisher: GoogleSheetsPublisher) -> None:
        """Test that publishing empty rows raises ValueError."""
        with pytest.raises(ValueError, match="Cannot publish empty rows"):
            publisher.publish(
                spreadsheet_id="test123",
                sheet_name="TestSheet",
                rows=[],
            )

    def test_publish_dry_run_returns_success(
        self, publisher: GoogleSheetsPublisher, sample_rows: list[list[str | int]]
    ) -> None:
        """Test that dry run returns success without making API calls."""
        result = publisher.publish(
            spreadsheet_id="test123",
            sheet_name="TestSheet",
            rows=sample_rows,
            dry_run=True,
        )

        assert result.success is True
        assert result.row_count == 3  # Excludes header
        assert result.spreadsheet_id == "test123"
        assert result.sheet_name == "TestSheet"
        assert result.error is None

    def test_publish_handles_http_error_403(
        self, publisher: GoogleSheetsPublisher, sample_rows: list[list[str | int]]
    ) -> None:
        """Test that 403 permission errors are handled gracefully."""
        mock_response = Mock()
        mock_response.status = 403
        mock_error = HttpError(resp=mock_response, content=b"Permission denied")

        with patch.object(publisher, "prepare_table", side_effect=mock_error):
            result = publisher.publish(
                spreadsheet_id="test123",
                sheet_name="TestSheet",
                rows=sample_rows,
            )

            assert result.success is False
            assert result.row_count == 0
            assert "Permission denied" in result.error
            assert "Editor access" in result.error

    def test_publish_handles_generic_http_error(
        self, publisher: GoogleSheetsPublisher, sample_rows: list[list[str | int]]
    ) -> None:
        """Test that generic HTTP errors are handled gracefully."""
        mock_response = Mock()
        mock_response.status = 500
        mock_response.reason = "Internal Server Error"
        mock_error = HttpError(resp=mock_response, content=b"Server error")

        with patch.object(publisher, "prepare_table", side_effect=mock_error):
            result = publisher.publish(
                spreadsheet_id="test123",
                sheet_name="TestSheet",
                rows=sample_rows,
            )

            assert result.success is False
            assert "500" in result.error
            assert "Internal Server Error" in result.error

    def test_publish_handles_generic_exception(
        self, publisher: GoogleSheetsPublisher, sample_rows: list[list[str | int]]
    ) -> None:
        """Test that generic exceptions are handled gracefully."""
        with patch.object(publisher, "prepare_table", side_effect=RuntimeError("Unexpected error")):
            result = publisher.publish(
                spreadsheet_id="test123",
                sheet_name="TestSheet",
                rows=sample_rows,
            )

            assert result.success is False
            assert "Unexpected error" in result.error

    def test_publish_uses_single_tab_atomic_builder(
        self, publisher: GoogleSheetsPublisher, sample_rows: list[list[str | int]]
    ) -> None:
        prepared = {"spreadsheet_id": "test123", "tabs": [{"sheet_name": "TestSheet"}]}
        with (
            patch.object(publisher, "prepare_table", return_value=prepared) as prepare,
            patch.object(publisher, "execute_prepared") as execute,
        ):
            result = publisher.publish("test123", "TestSheet", sample_rows)
        assert result.success is True
        prepare.assert_called_once_with("test123", "TestSheet", sample_rows)
        execute.assert_called_once_with(prepared)


class TestGoogleSheetsPublisherTestConnection:
    """Tests for test_connection method."""

    def test_test_connection_success(self, publisher: GoogleSheetsPublisher) -> None:
        """Test that test_connection returns True on success."""
        with patch.object(publisher, "_get_service", return_value=MagicMock()):
            result = publisher.test_connection()

            assert result is True

    def test_test_connection_http_error(self, publisher: GoogleSheetsPublisher) -> None:
        """Test that test_connection re-raises HTTP errors."""
        mock_response = Mock()
        mock_response.status = 403
        mock_error = HttpError(resp=mock_response, content=b"Permission denied")

        with patch.object(publisher, "_get_service", side_effect=mock_error), pytest.raises(HttpError):
            publisher.test_connection()

    def test_test_connection_generic_error(self, publisher: GoogleSheetsPublisher) -> None:
        """Test that test_connection re-raises generic errors."""
        with (
            patch.object(publisher, "_get_service", side_effect=RuntimeError("Network error")),
            pytest.raises(RuntimeError, match="Network error"),
        ):
            publisher.test_connection()


class TestPublishResult:
    """Tests for PublishResult dataclass."""

    def test_publish_result_success(self) -> None:
        """Test creating a successful PublishResult."""
        result = PublishResult(
            success=True,
            row_count=100,
            spreadsheet_id="test123",
            sheet_name="TestSheet",
        )

        assert result.success is True
        assert result.row_count == 100
        assert result.spreadsheet_id == "test123"
        assert result.sheet_name == "TestSheet"
        assert result.error is None

    def test_publish_result_failure(self) -> None:
        """Test creating a failed PublishResult."""
        result = PublishResult(
            success=False,
            row_count=0,
            spreadsheet_id="test123",
            sheet_name="TestSheet",
            error="Permission denied",
        )

        assert result.success is False
        assert result.row_count == 0
        assert result.error == "Permission denied"


def test_standalone_unknown_batch_reports_uncertainty_without_retry(publisher: GoogleSheetsPublisher) -> None:
    from erenshor.infrastructure.publishers.sheets import SheetsRequestError

    with (
        patch.object(publisher, "prepare_table", return_value={}),
        patch.object(
            publisher,
            "execute_prepared",
            side_effect=SheetsRequestError("lost acknowledgement", {"outcomes": []}, uncertain=True),
        ) as execute,
    ):
        result = publisher.publish("spreadsheet", "items", [["header"], [1]])
    assert result.success is False
    assert "Outcome is uncertain" in result.error
    execute.assert_called_once()
