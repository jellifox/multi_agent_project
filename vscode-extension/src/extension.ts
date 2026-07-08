/**
 * The frontend does exactly two things: call the backend /generate to trigger
 * a job, poll /status for the result, and show the result in a new read-only
 * Markdown document.
 *
 * Design decision: why not run Python/LangGraph directly inside the extension?
 * - The VS Code extension runs in Node.js; re-implementing tree-sitter parsing
 *   + LangGraph orchestration there would be both redundant and hard to
 *   maintain. The extension only handles the "user interaction" layer, while
 *   the actual analysis/generation logic stays on the server.py side, keeping
 *   the responsibility boundary clean.
 */
import * as vscode from "vscode";
import * as path from "path";

const SERVER_BASE_URL = "http://127.0.0.1:8000";
const POLL_INTERVAL_MS = 1500;

export function activate(context: vscode.ExtensionContext) {
  context.subscriptions.push(
    vscode.commands.registerCommand("codeDocAgent.generateForWorkspace", () =>
      runGenerate({ baseRef: null })
    ),
    vscode.commands.registerCommand("codeDocAgent.generateForChanges", () =>
      runGenerate({ baseRef: "HEAD~1" })
    )
  );
}

export function deactivate() {}

async function runGenerate(options: { baseRef: string | null }) {
  const workspaceFolder = vscode.workspace.workspaceFolders?.[0];
  if (!workspaceFolder) {
    vscode.window.showErrorMessage("Doc Agent: Please open a workspace folder first.");
    return;
  }

  await vscode.window.withProgress(
    { location: vscode.ProgressLocation.Notification, title: "Doc Agent: Generating documentation...", cancellable: false },
    async () => {
      try {
        const jobId = await startJob(workspaceFolder.uri.fsPath, options.baseRef);
        const result = await pollUntilDone(jobId);
        await showResult(result, workspaceFolder.uri.fsPath);
      } catch (err) {
        vscode.window.showErrorMessage(`Doc Agent failed: ${err instanceof Error ? err.message : String(err)}`);
      }
    }
  );
}

async function startJob(repoPath: string, baseRef: string | null): Promise<string> {
  const response = await fetch(`${SERVER_BASE_URL}/generate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ repo_path: repoPath, base_ref: baseRef }),
  });
  if (!response.ok) {
    throw new Error(`Backend returned ${response.status}`);
  }
  const data = (await response.json()) as { job_id: string };
  return data.job_id;
}

async function pollUntilDone(jobId: string): Promise<any> {
  while (true) {
    const response = await fetch(`${SERVER_BASE_URL}/status/${jobId}`);
    const data = (await response.json()) as { status: string; error?: string };
    if (data.status === "done") return data;
    if (data.status === "error") throw new Error(data.error);
    await sleep(POLL_INTERVAL_MS);
  }
}

async function showResult(result: any, repoPath: string) {
  const sections = (result.results as any[]).map((r) =>
    r.markdown ? r.markdown : `> ${r.qualified_id} failed to generate: ${r.failure_reason}`
  );
  const content = sections.join("\n\n---\n\n");

  // Write directly to the repo root rather than opening an unsaved temp document.
  const targetUri = vscode.Uri.file(path.join(repoPath, "auto_readme.md"));
  await vscode.workspace.fs.writeFile(targetUri, Buffer.from(content, "utf8"));

  const doc = await vscode.workspace.openTextDocument(targetUri);
  await vscode.window.showTextDocument(doc, { preview: false });
}

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}
