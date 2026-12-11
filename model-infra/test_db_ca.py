"""The one approved database CA: line wrapping only, exact fingerprint. Offline."""
import base64
import hashlib
import unittest

from db_ca import normalize_ca_pem


class DbCaTests(unittest.TestCase):
    def test_ca_line_wrapping_only_and_fingerprint(self):
        der = b"synthetic certificate bytes" * 8
        b64 = base64.b64encode(der).decode()
        fingerprint = hashlib.sha256(der).hexdigest()
        flat = "-----BEGIN CERTIFICATE-----" + b64 + "-----END CERTIFICATE-----"
        normalized = normalize_ca_pem(flat, fingerprint)
        self.assertEqual(normalize_ca_pem(normalized, fingerprint), normalized)
        for invalid in (flat + flat, flat.replace(b64, "aGVsbG8="), flat.replace("BEGIN", "INVALID")):
            with self.assertRaises(ValueError):
                normalize_ca_pem(invalid, fingerprint)


if __name__ == "__main__":
    unittest.main()