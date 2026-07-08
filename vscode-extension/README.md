# Code Doc Agent — VS Code Extension

This is the frontend shell for the multi-agent documentation generation system. It does no code analysis itself — it only:

1. Calls the backend `server.py` (default `http://127.0.0.1:8000`) via `POST /generate` to trigger a generation job;
2. Polls `GET /status/{job_id}` until the job completes;
3. Assembles the results into Markdown and opens a read-only document in the editor to display it.

## Local debugging

```bash
# 1. Start the backend from the repo root first
uvicorn server:app --reload

# 2. Build and debug the extension
cd vscode-extension
npm install
npm run compile
# Then press F5 in VS Code to launch the Extension Development Host
```

## Commands

- `Doc Agent: Generate documentation for the current workspace (full)`
- `Doc Agent: Generate documentation only for changed functions (incremental)` (diffs against `HEAD~1`)
