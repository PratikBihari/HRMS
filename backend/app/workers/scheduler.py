import asyncio
import logging

from app.core.database import SessionLocal
from app.models import Tenant
from app.services.workflow_engine import run_all_active_workflows

logger = logging.getLogger("ydm.worker")


async def run_periodic_workflows(interval_seconds: int = 3600) -> None:
    while True:
        db = SessionLocal()
        try:
            tenants = db.query(Tenant).filter(Tenant.status == "ACTIVE", Tenant.deleted_at.is_(None)).all()
            for t in tenants:
                logs = run_all_active_workflows(db, t.id)
                logger.info("Executed %d workflows for tenant=%s", len(logs), t.slug)
            db.commit()
        except Exception as exc:
            logger.exception("Workflow worker tick failed: %s", exc)
            db.rollback()
        finally:
            db.close()
        await asyncio.sleep(interval_seconds)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run_periodic_workflows())
