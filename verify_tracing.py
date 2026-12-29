"""Send two synthetic calls and verify the persisted LangGraph spans."""

import asyncio
import os
import sys
from uuid import uuid4

from tracing import configure

if __name__ == "__main__":
    if not configure():
        raise SystemExit(
            "Set VISITOPS_KEY_FILE or LANGSMITH_API_KEY and enable tracing."
        )
    from langchain_core.tracers.langchain import wait_for_all_tracers
    from langsmith import Client

    from calling import build

    client = Client()
    graph = build()
    runs = {}
    if len(sys.argv) == 3:
        runs = {sys.argv[1]: False, sys.argv[2]: True}
    else:
        for fault, name in [
            (False, "VisitOps • Confirm visit"),
            (True, "VisitOps • Gateway timeout (injected)"),
        ]:
            uid = uuid4()
            runs[uid] = fault
            print(uid, name, flush=True)
            try:
                out = graph.invoke(
                    {"key": "1", "visit": "MOCK-001", "simulate_timeout": fault},
                    config={
                        "run_id": uid,
                        "run_name": name,
                        "tags": ["synthetic", "connection-test"],
                    },
                )
                assert not fault and out["route"] == "details"
            except TimeoutError as exc:
                if not fault or "Injected fault" not in str(exc):
                    raise
        wait_for_all_tracers()
        client.flush()

    async def verify():
        project = os.environ["VISITOPS_PROJECT_ID"]
        for uid, fault in runs.items():
            for retry in range(10):
                try:
                    run = await client.runs.retrieve(
                        str(uid),
                        project_id=project,
                        selects=["ID", "STATUS", "ERROR", "APP_PATH", "PROJECT_ID"],
                    )
                    if run.status in ("success", "error"):
                        break
                except Exception as exc:
                    if getattr(exc, "status_code", None) != 404:
                        raise
                await asyncio.sleep(2)
            else:
                raise SystemExit(f"Could not verify {uid}")
            assert (run.status == "error") == fault
            print(run.status, run.project_id, run.app_path)

    asyncio.run(verify())
