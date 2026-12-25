import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from starlette.requests import Request
from starlette.responses import Response

from app import main


class DeleteAccountTests(unittest.TestCase):
    def setUp(self):
        self.data_directory = tempfile.TemporaryDirectory()
        self.database_path = Path(self.data_directory.name) / "test.sqlite3"
        self.database_patch = patch.object(main, "DATABASE_PATH", self.database_path)
        self.directory_patch = patch.object(
            main, "DATA_DIRECTORY", Path(self.data_directory.name)
        )
        self.database_patch.start()
        self.directory_patch.start()
        main.initialize_database()

        with main.connect_database() as connection:
            cursor = connection.execute(
                """
                INSERT INTO users (username, password_salt, password_hash, created_at)
                VALUES (?, ?, ?, ?)
                """,
                ("reusable-name", b"salt", b"hash", "2026-01-01T00:00:00+00:00")
            )
            self.user_id = cursor.lastrowid
            connection.execute(
                """
                INSERT INTO auth_sessions (token_hash, user_id, expires_at, created_at)
                VALUES (?, ?, ?, ?)
                """,
                ("session-hash", self.user_id, "2099-01-01T00:00:00+00:00", "now")
            )
            connection.execute(
                """
                INSERT INTO test_results (
                    user_id, test_key, subject, level, score, total, completed_at,
                    analysis, analysis_error, review_json, subject_stats_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    self.user_id, "test-key", "Algebra", "Level 1", 1, 1, "now",
                    "", "", "[]", "{}"
                )
            )
            retained = connection.execute(
                """
                INSERT INTO users (username, password_salt, password_hash, created_at)
                VALUES (?, ?, ?, ?)
                """,
                ("retained-user", b"other-salt", b"other-hash", "2026-01-01T00:00:00+00:00")
            )
            connection.execute(
                """
                INSERT INTO auth_sessions (token_hash, user_id, expires_at, created_at)
                VALUES (?, ?, ?, ?)
                """,
                ("retained-session", retained.lastrowid, "2099-01-01T00:00:00+00:00", "now")
            )
            connection.execute(
                """
                INSERT INTO test_results (
                    user_id, test_key, subject, level, score, total, completed_at,
                    analysis, analysis_error, review_json, subject_stats_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    retained.lastrowid, "retained-test", "Geometry", "Level 2", 0, 1, "now",
                    "", "", "[]", "{}"
                )
            )

    def tearDown(self):
        self.database_patch.stop()
        self.directory_patch.stop()
        self.data_directory.cleanup()

    def test_deletion_cascades_and_frees_the_username(self):
        request = Request({
            "type": "http",
            "http_version": "1.1",
            "method": "DELETE",
            "scheme": "https",
            "server": ("example.test", 443),
            "client": ("127.0.0.1", 12345),
            "root_path": "",
            "path": "/api/auth/account",
            "raw_path": b"/api/auth/account",
            "query_string": b"",
            "headers": []
        })
        response = Response()

        result = main.delete_account(
            request=request,
            response=response,
            user={"id": self.user_id, "username": "reusable-name"}
        )

        self.assertEqual(result, {"deleted": True})
        self.assertIn("math_tutor_session=", response.headers["set-cookie"])
        self.assertIn("secure", response.headers["set-cookie"].lower())

        with main.connect_database() as connection:
            self.assertEqual(
                [
                    row["username"]
                    for row in connection.execute("SELECT username FROM users").fetchall()
                ],
                ["retained-user"]
            )
            self.assertEqual(
                [
                    row["token_hash"]
                    for row in connection.execute(
                        "SELECT token_hash FROM auth_sessions"
                    ).fetchall()
                ],
                ["retained-session"]
            )
            self.assertEqual(
                [
                    row["test_key"]
                    for row in connection.execute("SELECT test_key FROM test_results").fetchall()
                ],
                ["retained-test"]
            )
            connection.execute(
                """
                INSERT INTO users (username, password_salt, password_hash, created_at)
                VALUES (?, ?, ?, ?)
                """,
                ("reusable-name", b"new-salt", b"new-hash", "2026-01-02T00:00:00+00:00")
            )


if __name__ == "__main__":
    unittest.main()
