"""Test package.

Filter known third-party warnings here, before discovery imports modules such
as ``fastapi.testclient`` / ``starlette.testclient``. These are upstream
deprecations we cannot fix inside this prototype's code.
"""
import warnings

try:  # Starlette emits this on ``starlette.testclient`` import (httpx -> httpx2).
    from starlette.exceptions import StarletteDeprecationWarning

    warnings.filterwarnings("ignore", category=StarletteDeprecationWarning)
except Exception:  # pragma: no cover - starlette is optional
    pass

try:  # PyJWT warns on HMAC secrets shorter than 32 bytes.
    from jwt.warnings import InsecureKeyLengthWarning

    warnings.filterwarnings("ignore", category=InsecureKeyLengthWarning)
except Exception:  # pragma: no cover - PyJWT is optional
    pass
