from contextlib import asynccontextmanager

from fastapi.middleware.cors import CORSMiddleware
from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI

from app.api.webhooks import router as webhook_router
from app.api.recovery import router as recovery_router
from app.db.database import SessionLocal
from app.services.recovery_worker import (
    process_pending_recovery_decisions,
)


scheduler = BackgroundScheduler()


def run_recovery_worker():
    """
    Create a fresh database session for each
    scheduled worker execution.
    """

    db = SessionLocal()

    try:
        processed = (
            process_pending_recovery_decisions(db)
        )

        if processed > 0:
            print(
                f"[RECOVERY SCHEDULER] "
                f"Processed {processed} decision(s)"
            )

    except Exception as exc:
        print(
            f"[RECOVERY SCHEDULER] Error: {exc}"
        )

    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):

    # ---------------------------------------------------------
    # Start recovery scheduler
    # ---------------------------------------------------------

    scheduler.add_job(
        run_recovery_worker,
        "interval",
        minutes=1,
        id="recovery_worker",
        replace_existing=True,
        max_instances=1,
    )

    scheduler.start()

    print(
        "[RECOVERY SCHEDULER] Started "
        "(interval: 1 minute)"
    )

    yield

    # ---------------------------------------------------------
    # Shutdown scheduler
    # ---------------------------------------------------------

    scheduler.shutdown(
        wait=False
    )

    print(
        "[RECOVERY SCHEDULER] Stopped"
    )


app = FastAPI(
    title="RecoverAI API",
    description="AI-powered revenue recovery platform",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(webhook_router)
app.include_router(recovery_router)


@app.get("/health")
def health_check():

    return {
        "status": "ok",
        "service": "recoverai",
    }