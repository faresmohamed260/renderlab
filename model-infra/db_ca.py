"""The one approved database CA certificate (Supabase project), shared by every RenderLab service."""
import base64
import hashlib
import re
import textwrap

# Public CA certificate fingerprint obtained from the project's dashboard.
# A certificate rotation requires explicit operator verification and an update.
DB_CA_SHA256 = "807025ad50d4ed219d2c9c7d299c004f824eb00cf7f65afef607d07b72e6cafa"


def normalize_ca_pem(pem, expected_sha256=DB_CA_SHA256):
    """Restore PEM line wrapping only; require the exact approved DER bytes."""
    match = re.fullmatch(r"\s*-----BEGIN CERTIFICATE-----([A-Za-z0-9+/=\s]+)-----END CERTIFICATE-----\s*", pem)
    if match is None:
        raise ValueError("Expected exactly one approved CA certificate")
    encoded = "".join(match[1].split())
    der = base64.b64decode(encoded, validate=True)
    if hashlib.sha256(der).hexdigest() != expected_sha256:
        raise ValueError("Unapproved CA certificate fingerprint")
    return "-----BEGIN CERTIFICATE-----\n" + "\n".join(textwrap.wrap(encoded, 64)) + "\n-----END CERTIFICATE-----\n"
