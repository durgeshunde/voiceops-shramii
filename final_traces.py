"""Produce a complete success and a deliberate commit failure on isolated shifts."""

from tracing import configure

if __name__ == "__main__":
    if not configure():
        raise SystemExit("Enable LangSmith first")
    from pathlib import Path
    from uuid import uuid4

    from langchain_core.tracers.langchain import wait_for_all_tracers

    from langsmith import run_trees

    from storage import init, new_day, snapshot
    from workflow import run

    init()

    def redact_paths(value):
        """Keep local paths out of shared exception messages."""
        if isinstance(value, str):
            return value.replace(str(Path.cwd()), "voiceops").replace(
                str(Path.home()), "~"
            )
        if isinstance(value, dict):
            return {k: redact_paths(v) for k, v in value.items()}
        if isinstance(value, list):
            return [redact_paths(v) for v in value]
        return value

    client = run_trees.get_cached_client(anonymizer=redact_paths)
    for fault in (False, True):
        shift = new_day()
        before = snapshot(shift)
        uid = uuid4()
        print(uid, "outage" if fault else "success", flush=True)
        try:
            result = run(
                shift,
                6,
                "3",
                "Washer will not spin, near West Gate, 4 pm. Can I pay by UPI?",
                fault=fault,
                langsmith_extra={
                    "run_id": uid,
                    "tags": ["mock", "assignment"],
                    "client": client,
                    "run_name": "VoiceOps 2 / "
                    + (
                        "Injected scheduling outage"
                        if fault
                        else "Move visit and refill opening"
                    ),
                },
            )
            assert (
                not fault
                and result["status"] == "moved"
                and result["synced"]
                and result["backfill"]
            )
            print(result["mode"], result["faq"], result["reason"], flush=True)
        except TimeoutError:
            assert fault and snapshot(shift) == before
    wait_for_all_tracers()
    client.flush()
