import asyncio
import pytest
from app.workers.engine import LocalJobEngine, JobInfo


@pytest.mark.asyncio
async def test_local_job_engine_enqueue_and_completion():
    engine = LocalJobEngine()
    
    async def sample_handler(job_info: JobInfo):
        await engine.update_progress(job_info.job_id, 0.5, "Halfway done")
        return {"processed": 42}

    engine.register_handler("test_task", sample_handler)

    job_id = await engine.enqueue("test_task", {"param": "value"})
    assert job_id is not None

    # Wait briefly for execution
    await asyncio.sleep(0.1)

    status = await engine.get_job_status(job_id)
    assert status is not None
    assert status["status"] == "COMPLETED"
    assert status["progress"] == 1.0
    assert status["result"] == {"processed": 42}


@pytest.mark.asyncio
async def test_local_job_engine_cancellation():
    engine = LocalJobEngine()
    
    async def long_running_handler(job_info: JobInfo):
        await asyncio.sleep(2.0)
        return {"done": True}

    engine.register_handler("slow_task", long_running_handler)

    job_id = await engine.enqueue("slow_task", {})
    cancelled = await engine.cancel_job(job_id)
    assert cancelled is True

    status = await engine.get_job_status(job_id)
    assert status["status"] == "CANCELLED"
