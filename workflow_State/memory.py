"""
Resume-from-checkpoint: local checkpointing built on LangGraph's built-in SqliteSaver.

Design decision: why not Postgres?
- project_spec.md explicitly calls for starting with the simplest option;
  for a single-machine/single-user scenario a SQLite file is already enough
  to carry the "progress record" responsibility — bringing in an external
  database would only add operational cost.

Design decision: why is thread_id "repo path + branch name"?
- Switching branches in the same repo changes the set of modified functions
  entirely; reusing the previous checkpoint would read back the wrong
  intermediate state. Encoding the branch name into thread_id lets each
  branch resume from its own checkpoint independently.
"""
from __future__ import annotations

import hashlib
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.checkpoint.sqlite import SqliteSaver

DEFAULT_CHECKPOINT_DB = Path(".doc_agent") / "checkpoints.sqlite"

# FunctionInfo/DocOutput etc. in state.py are our custom Pydantic types;
# the default msgpack serializer warns about deserializing unregistered
# types (and will hard-block them in a future version). We explicitly
# allowlist them instead of turning the check off, to make clear "these
# are exactly the types we intend to serialize" rather than silently
# allowing any unknown type through.
_ALLOWED_MSGPACK_MODULES = [
    ("workflow_State.schemas", "FunctionInfo"),
    ("workflow_State.schemas", "DocOutput"),
    ("workflow_State.schemas", "ReviewResult"),
    ("workflow_State.schemas", "DebugRetryInfo"),
]


def build_thread_id(repo_path: str | Path, branch: str) -> str:
    """Build a stable thread_id from the repo's absolute path + branch name.

    The md5 short-hash of the path is only to keep thread_id short and
    readable, not for any security purpose, so plain hashlib is enough —
    no extra dependency needed.
    """
    abs_path = str(Path(repo_path).resolve())
    digest = hashlib.md5(abs_path.encode("utf-8")).hexdigest()[:10]
    return f"{digest}-{branch}"


@contextmanager
def get_checkpointer(db_path: str | Path = DEFAULT_CHECKPOINT_DB) -> Iterator[SqliteSaver]:
    """Open (or create) the local SQLite checkpoint database, returned as a `with`-usable SqliteSaver.

    We manage the sqlite3.Connection ourselves (rather than using
    SqliteSaver.from_conn_string's default serializer) purely so we can pass
    in the explicitly-allowlisted serde declared above; the connection
    itself is still closed here in one place, so callers don't need to
    worry about the underlying connection's lifecycle.
    """
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    serde = JsonPlusSerializer(allowed_msgpack_modules=_ALLOWED_MSGPACK_MODULES)
    try:
        yield SqliteSaver(conn, serde=serde)
    finally:
        conn.close()
