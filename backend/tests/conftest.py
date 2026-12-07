import os
import shutil
from pathlib import Path
import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
REAL_DB = ROOT_DIR / 'aura.db'
TEST_DB = ROOT_DIR / 'aura_test.db'

import sqlite3

# Isolate test runs to aura_test.db so production aura.db is never polluted by test users
if REAL_DB.exists():
    with sqlite3.connect(str(REAL_DB)) as src, sqlite3.connect(str(TEST_DB)) as dst:
        src.backup(dst)

    # In isolated test DB only, ensure admin@aura.local fixture has SUPER_ADMIN for automated tests
    import uuid
    with sqlite3.connect(str(TEST_DB)) as conn:
        cur = conn.cursor()
        cur.execute("SELECT id FROM users WHERE email='admin@aura.local'")
        admin_row = cur.fetchone()
        cur.execute("SELECT id FROM roles WHERE name='SUPER_ADMIN'")
        sa_role_row = cur.fetchone()
        if admin_row and sa_role_row:
            cur.execute("DELETE FROM user_roles WHERE user_id=?", (admin_row[0],))
            cur.execute(
                "INSERT INTO user_roles (id, user_id, role_id, created_at) VALUES (?, ?, ?, datetime('now'))",
                (str(uuid.uuid4()), admin_row[0], sa_role_row[0])
            )
            conn.commit()

os.environ['DATABASE_URL'] = f'sqlite:///{TEST_DB}'

# Isolate test file storage to vault_test so production vault/ is never polluted
TEST_VAULT = ROOT_DIR / 'vault_test'
TEST_VAULT_REPORTS = TEST_VAULT / 'reports'
TEST_VAULT_DATASETS = TEST_VAULT / 'datasets'

os.environ['VAULT_DIR'] = str(TEST_VAULT)
os.environ['VAULT_REPORTS_DIR'] = str(TEST_VAULT_REPORTS)
os.environ['VAULT_DATASETS_DIR'] = str(TEST_VAULT_DATASETS)

TEST_VAULT_REPORTS.mkdir(parents=True, exist_ok=True)
TEST_VAULT_DATASETS.mkdir(parents=True, exist_ok=True)

from app.core.config import settings
settings.VAULT_DIR = TEST_VAULT
settings.VAULT_REPORTS_DIR = TEST_VAULT_REPORTS
settings.VAULT_DATASETS_DIR = TEST_VAULT_DATASETS


@pytest.fixture(scope="session", autouse=True)
def isolate_test_vault():
    """Ensure tests execute strictly inside isolated test vault and clean up only test vault on completion."""
    yield
    if TEST_VAULT.exists():
        shutil.rmtree(TEST_VAULT, ignore_errors=True)
