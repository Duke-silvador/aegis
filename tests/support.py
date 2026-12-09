"""Shared test constants.

Keep the JWT test secret in one place so the warning regression test checks the
same value the API/auth tests actually use. RFC 7518 recommends >=32 bytes for
HS256; a shorter test secret makes PyJWT emit InsecureKeyLengthWarning.
"""

TEST_JWT_SECRET = "aegis-test-jwt-secret-32-bytes-minimum!"
