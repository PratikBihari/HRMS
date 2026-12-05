import os
import tempfile

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Configure isolated test DB and local storage before importing app
_tmp_dir = tempfile.mkdtemp(prefix="ydm_hrms_test_")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_dir}/test_hrms.db"
os.environ["REDIS_URL"] = "memory://"
os.environ["STORAGE_DRIVER"] = "local"
os.environ["STORAGE_LOCAL_DIR"] = f"{_tmp_dir}/storage"
os.environ["ENVIRONMENT"] = "test"

from app.core.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.seed import seed_database  # noqa: E402

engine = create_engine(os.environ["DATABASE_URL"], connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, expire_on_commit=False, bind=engine)


@pytest.fixture(scope="module")
def db_setup():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()

    def override_get_db():
        s = TestingSessionLocal()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_get_db
    yield
    app.dependency_overrides.clear()


@pytest.fixture(scope="module")
def client(db_setup):
    with TestClient(app) as c:
        yield c
