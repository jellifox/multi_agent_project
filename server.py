"""
Backend service: provides an HTTP API for the vscode-extension — essentially
a thin Web API wrapper around orchestrator.run_batch.

Design decision: why store job state in an in-memory dict instead of a task
queue like Redis/Celery?
- This is a tool for a single developer / small team, not a multi-tenant
  SaaS; a ThreadPoolExecutor + dict within one process is entirely
  sufficient. Introducing a message queue at this scale would be
  over-engineering — swap it out later if it ever needs to scale to
  multiple processes/machines.

Design decision: why run generation jobs asynchronously in a thread pool
instead of just running them to completion inside the request?
- A single batch generation run may trigger dozens of LLM calls and take
  minutes, so returning synchronously would leave the HTTP request hanging
  for a long time (likely to get cut off by gateway/browser timeouts).
  Async + poll-for-status is the simplest, most reliable pattern for this
  kind of "long-running task".
"""
from __future__ import annotations

import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from orchestrator.run import RunResult, run_batch

app = FastAPI(title="Code Doc Agent Server")

# In the local setup, the VS Code extension (webview/extension process) hits
# this localhost service; CORS is opened up so it isn't blocked by browser
# security policy during development. This isn't a public-facing service,
# so no need for more elaborate origin checks here.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

_executor = ThreadPoolExecutor(max_workers=2)


@dataclass
class Job:
    status: Literal["running", "done", "error"] = "running"
    results: list[RunResult] = field(default_factory=list)
    error: str = ""


_jobs: dict[str, Job] = {}


class GenerateRequest(BaseModel):
    repo_path: str
    base_ref: str | None = None
    target_ref: str | None = None


class GenerateResponse(BaseModel):
    job_id: str


@app.post("/generate", response_model=GenerateResponse)
def generate(request: GenerateRequest) -> GenerateResponse:
    job_id = str(uuid.uuid4())
    _jobs[job_id] = Job(status="running")
    _executor.submit(_run_job, job_id, request)
    return GenerateResponse(job_id=job_id)


def _run_job(job_id: str, request: GenerateRequest) -> None:
    try:
        results = run_batch(request.repo_path, base_ref=request.base_ref, target_ref=request.target_ref)
        _jobs[job_id] = Job(status="done", results=results)
    except Exception as exc:  # noqa: BLE001 — must catch everything here, or the error gets silently swallowed by the background thread
        _jobs[job_id] = Job(status="error", error=str(exc))


@app.get("/status/{job_id}")
def get_status(job_id: str) -> dict:
    job = _jobs.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="job_id not found")
    return {
        "status": job.status,
        "error": job.error,
        "results": [asdict(r) for r in job.results],
    }


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
