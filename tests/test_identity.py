"""Privacy must not collapse the identities used for project isolation."""

import json
from pathlib import Path
import tempfile
import unittest

from echo_token.models import EchoError
from echo_token.store import Store


class IdentityTests(unittest.TestCase):
    def test_redaction_cannot_merge_project_identities(self):
        source = Path(__file__).resolve().parents[1] / "examples" / "day.jsonl"
        event = json.loads(source.read_text(encoding="utf-8").splitlines()[0])
        with tempfile.TemporaryDirectory() as folder, Store(Path(folder) / "echo.db") as store:
            changed = dict(event, id="different-event", project="person@example.com")
            with self.assertRaisesRegex(EchoError, "opaque non-sensitive"):
                store.ingest([event, changed])
            self.assertEqual(store.events(), [])
            self.assertEqual(store.ingest([event])["inserted"], 1)


if __name__ == "__main__":
    unittest.main()
