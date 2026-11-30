"""Lanza pytest en un proceso con configuración ficticia, sin cargar .env."""
import os
from pathlib import Path
import subprocess
import sys


if __name__ == "__main__":
    env = os.environ.copy()
    env.update({
        "PYTHON_DOTENV_DISABLED": "1",
        "DATABASE_URL": "postgresql+asyncpg://test:test@127.0.0.1:1/security_tests",
        "SECRET_KEY": "test-only-jwt-independent-key-" * 3,
        "QR_SECRET": "test-only-qr-independent-key-" * 3,
        "REDIS_URL": "", "SMTP_HOST": "", "SMTP_USER": "", "SMTP_PASSWORD": "",
        "PYTHONUTF8": "1",
    })
    root = Path(__file__).resolve().parents[1]
    result = subprocess.run([
        sys.executable, "-m", "pytest", "tests/test_security_auth.py",
        "tests/test_security_boundaries.py", "tests/test_seo_api.py", "-q", "-rx", *sys.argv[1:],
    ], cwd=root, env=env)
    raise SystemExit(result.returncode)
