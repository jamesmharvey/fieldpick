import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("privacy_guard", Path(__file__).resolve().parents[1] / "scripts/privacy_guard.py")
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)


class PrivacyGuardTests(unittest.TestCase):
    def test_private_contacts_are_rejected_without_echoing_values(self):
        contact = b"someone" + b"@" + b"private.test"
        findings = guard.content_findings(contact)
        self.assertTrue(findings)
        self.assertNotIn(contact.decode(), " ".join(findings))

    def test_example_contacts_are_allowed(self):
        self.assertFalse(guard.content_findings(b"coach@example.invalid"))
        self.assertFalse(guard.content_findings(b"coach@example.invalid", metadata=True))

    def test_keys_and_raw_data_are_blocked(self):
        marker = b"-----BEGIN " + b"PRIVATE KEY-----"
        self.assertTrue(guard.content_findings(marker))
        for path in ("secret.json", "data/calendar.pkl", "old/calendar.pkl_20260101", "roster.csv"):
            self.assertTrue(guard.path_findings(path), path)
        self.assertFalse(guard.path_findings("examples/field-matrix.csv"))

    def test_contributors_can_use_their_own_git_identity(self):
        address = b"someone" + b"@" + b"employer.invalid"
        self.assertFalse(guard.content_findings(address, metadata=True))
        self.assertTrue(guard.content_findings(address))


if __name__ == "__main__":
    unittest.main()
