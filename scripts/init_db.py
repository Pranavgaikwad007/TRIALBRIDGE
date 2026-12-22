"""Initialize database schema and seed default registry metadata.

Note: For production and Docker deployments, prefer running `alembic upgrade head`.
This script is convenient for quick local setup or SQLite smoke tests.
"""

from __future__ import annotations

import sys
from pathlib import Path

API_DIR = Path(__file__).resolve().parent.parent / "apps" / "api"
sys.path.insert(0, str(API_DIR))

from app.core.database import get_engine, get_session_factory  # noqa: E402
from app.models import Base  # noqa: E402
from app.repositories.registry_sync_repository import RegistrySyncRepository  # noqa: E402


def main() -> None:
    engine = get_engine()
    Base.metadata.create_all(bind=engine)
    with get_session_factory()() as session:
        registries = RegistrySyncRepository(session).ensure_default_registries()
        session.commit()
        print(f"Initialized database schema and seeded {len(registries)} registry sources.")


if __name__ == "__main__":
    main()
