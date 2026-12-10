"""Run one action of the Node history writer (server/history-service.ts) over its checkpoint protocol.

The child prints {"checkpoint": true, "library": row?} before every durable state change and waits for
"committed"; the parent commits the history volume first (commit-before-submit / before-success).
Shared by the single-GPU path (history_app._history_action) and the P4 recorder (render_record).
"""
import json
import subprocess


def run_history_child(request, env, commit, before_commit=None, after_commit=None, cwd="/registry"):
    proc = subprocess.Popen(["node", "--experimental-strip-types", "server/history-service.ts"],
                            cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
                            encoding="utf-8", bufsize=1)
    try:
        proc.stdin.write(json.dumps(request, ensure_ascii=False) + "\n")
        proc.stdin.flush()
        for line in proc.stdout:
            message = json.loads(line)
            if message.get("checkpoint"):
                row = message.get("library")
                row = row if isinstance(row, dict) and row.get("id") else None
                if before_commit:
                    before_commit(row)
                commit()
                proc.stdin.write("committed\n")
                proc.stdin.flush()
                if after_commit:
                    after_commit(row)
            elif "result" in message:
                if proc.wait() != 0:
                    raise RuntimeError("History child failed")
                return message["result"]
            else:
                raise RuntimeError("History action failed; inspect durable state before retry")
        raise RuntimeError("History child terminated before acknowledgment")
    finally:
        if proc.poll() is None:
            proc.kill()
        proc.wait()
