"""临时：通过阿里云云助手在 ECS 上执行脚本（用完删除）。"""

from __future__ import annotations

import base64
import json
import subprocess
import sys
import time
from pathlib import Path

REGION = "cn-chengdu"
INSTANCE = "i-2vcerzwurqu57v0dunic"


def run_aliyun(args: list[str], timeout: int = 120) -> dict:
    proc = subprocess.run(
        ["aliyun", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"aliyun failed: {proc.stderr[:2000]}")
    return json.loads(proc.stdout)


def main() -> int:
    if len(sys.argv) >= 2 and Path(sys.argv[1]).exists():
        script = Path(sys.argv[1]).read_text(encoding="utf-8")
        timeout = int(sys.argv[2]) if len(sys.argv) > 2 else 600
        poll = int(sys.argv[3]) if len(sys.argv) > 3 else 3
    else:
        script = sys.argv[1]
        timeout = int(sys.argv[2]) if len(sys.argv) > 2 else 120
        poll = int(sys.argv[3]) if len(sys.argv) > 3 else 3
    content = base64.b64encode(script.encode("utf-8")).decode("ascii")
    resp = run_aliyun(
        [
            "ecs", "RunCommand",
            "--RegionId", REGION,
            "--InstanceId.1", INSTANCE,
            "--Type", "RunShellScript",
            "--ContentEncoding", "Base64",
            "--CommandContent", content,
            "--Name", "finops-deploy",
            "--Timeout", str(timeout),
        ]
    )
    inv = resp.get("InvokeId")
    if not inv:
        print("RunCommand failed:", json.dumps(resp, ensure_ascii=False)[:1000])
        return 1
    print(f"[ecs] invoke={inv}", flush=True)
    deadline = time.time() + timeout + 120
    while time.time() < deadline:
        time.sleep(poll)
        try:
            res = run_aliyun(
                [
                    "ecs", "DescribeInvocationResults",
                    "--RegionId", REGION,
                    "--InstanceId", INSTANCE,
                    "--InvokeId", inv,
                ]
            )
        except Exception as exc:  # noqa: BLE001
            print(f"[ecs] poll error: {exc}", flush=True)
            continue
        inv_obj = res.get("Invocation") or res
        results = (inv_obj.get("InvocationResults") or {}).get("InvocationResult") or []
        if not results:
            continue
        item = results[0]
        status = item.get("InvocationStatus", "")
        if status in ("Running", "Pending", ""):
            continue
        out = item.get("Output", "")
        try:
            out = base64.b64decode(out).decode("utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            pass
        print(
            f"[ecs] status={status} exit={item.get('ExitCode')} "
            f"err={item.get('ErrorInfo','')}",
            flush=True,
        )
        print(out)
        code = item.get("ExitCode")
        return 0 if code in (0, "0", None) else 1
    print("timeout waiting invocation")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
