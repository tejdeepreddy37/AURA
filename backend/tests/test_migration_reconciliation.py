"""
Regression tests for safe SQLite-to-PostgreSQL auto-seeded reconciliation guards.
Uses isolated temporary SQLite databases (no production DB touched).
"""
import uuid
import pytest
from sqlalchemy import create_engine, select, func
from sqlalchemy.orm import sessionmaker

from app.core.database import Base
from app.models.auth import User, Role, Permission, RolePermission, UserRole, RoleName
from app.models.dataset import Dataset
from scripts import migrate_sqlite_to_postgres as m


def _seed_starter_db(db_url: str, extra_email: str | None = None, with_dataset: bool = False):
    eng = create_engine(db_url)
    Base.metadata.create_all(bind=eng)
    Session = sessionmaker(bind=eng)
    with Session() as db:
        role = Role(id="role_sa", name=RoleName.SUPER_ADMIN, description="SA")
        perm = Permission(id="perm_um", code="user:manage", module="gov", description="Manage users")
        db.add_all([role, perm])
        db.flush()
        db.add(RolePermission(id="rp_1", role_id=role.id, permission_id=perm.id))
        admin = User(
            id="usr_admin",
            email="admin@aura.local",
            username="admin",
            password_hash="pbkdf2_sha256$100000$00$00",
            full_name="Admin",
            is_active=True,
            is_verified=True,
        )
        db.add(admin)
        db.flush()
        db.add(UserRole(id="ur_1", user_id=admin.id, role_id=role.id))
        if extra_email:
            u2 = User(
                id=f"usr_{uuid.uuid4().hex[:8]}",
                email=extra_email,
                username="teammate",
                password_hash="pbkdf2_sha256$100000$00$00",
                full_name="Teammate",
                is_active=True,
                is_verified=True,
            )
            db.add(u2)
        if with_dataset:
            db.add(Dataset(
                id="ds_prod_1",
                name="prod_ds",
                filename="prod.csv",
                file_type="csv",
                file_size_bytes=128,
            ))
        db.commit()
    return eng


def test_reconciliation_blocks_when_business_table_non_empty(tmp_path):
    target_db = tmp_path / "target_with_ds.db"
    eng = _seed_starter_db(f"sqlite:///{target_db}", with_dataset=True)
    with pytest.raises(RuntimeError, match="Target business table 'datasets'"):
        m._assert_safe_auto_seeded_reconciliation(eng)


def test_reconciliation_blocks_when_non_admin_user_exists(tmp_path):
    target_db = tmp_path / "target_with_user.db"
    eng = _seed_starter_db(f"sqlite:///{target_db}", extra_email="teammate@aura.local")
    with pytest.raises(RuntimeError, match="unexpected account"):
        m._assert_safe_auto_seeded_reconciliation(eng)


def test_reconciliation_allows_only_auto_seeded_starter_rows(tmp_path):
    target_db = tmp_path / "target_starter_only.db"
    eng = _seed_starter_db(f"sqlite:///{target_db}")
    cleared = m._assert_safe_auto_seeded_reconciliation(eng)
    cleared_names = {name for name, _ in cleared}
    assert cleared_names == {"roles", "permissions", "role_permissions", "users", "user_roles"}


def test_reconciliation_atomic_delete_and_insert(tmp_path):
    source_db = tmp_path / "source.db"
    target_db = tmp_path / "target.db"
    _seed_starter_db(f"sqlite:///{source_db}", extra_email="analyst@aura.local")
    t_eng = _seed_starter_db(f"sqlite:///{target_db}")

    # Simulate the exact atomic reconciliation + copy from source -> target
    s_eng = create_engine(f"sqlite:///{source_db}")
    reconciled = m._assert_safe_auto_seeded_reconciliation(t_eng)
    assert len(reconciled) == 5

    with t_eng.begin() as t_conn:
        for table in reversed(Base.metadata.sorted_tables):
            if table.name in m.STARTER_TABLES:
                t_conn.execute(table.delete())
        with s_eng.connect() as s_conn:
            for table in Base.metadata.sorted_tables:
                rows = s_conn.execute(select(table)).mappings().all()
                if rows:
                    t_conn.execute(table.insert(), [dict(r) for r in rows])

    with t_eng.connect() as t_conn:
        cnt = t_conn.execute(select(func.count()).select_from(User)).scalar()
        assert cnt == 2
