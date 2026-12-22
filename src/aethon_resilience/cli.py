"""`aethon-resilience run [--retries N] [--backoff d1,d2,..] [--timeout S] [--permanent-patterns RE] [--permanent-exit-codes a,b] -- CMD ARGS...`: one command under the one retry policy (retry_sync); exit 0 success with the command's stdout, 1 permanent failure, 2 every attempt failed. The bash and js bridges (brain/lib/resilient-call.sh, workflows/lib/resilience.js) call this and nothing else."""

from __future__ import annotations

import re
import subprocess
import sys

from aethon_resilience.exceptions import AllAttemptsFailedError, ResilienceError
from aethon_resilience.policies import RetryPolicy
from aethon_resilience.retry import retry_sync

USAGE = "usage: aethon-resilience run [--retries N] [--backoff d1,d2,...] [--timeout S] [--permanent-patterns RE] [--permanent-exit-codes a,b] -- CMD ARGS..."


class TransientFailure(ResilienceError):
    pass


class PermanentFailure(ResilienceError):
    pass


def _log(msg: str) -> None:
    print(f"[resilient_call] {msg}", file=sys.stderr, flush=True)


def parse(argv: list[str]) -> dict:
    opts: dict = {"retries": 3, "backoff": [1.0, 3.0, 10.0], "timeout": 0.0, "patterns": "", "exit_codes": set(), "cmd": []}
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--":
            opts["cmd"] = argv[i + 1 :]
            break
        if a in ("--retries", "--backoff", "--timeout", "--permanent-patterns", "--permanent-exit-codes"):
            if i + 1 >= len(argv):
                raise ValueError(f"{a} requires a value")
            v = argv[i + 1]
            if a == "--retries":
                opts["retries"] = int(v)
            elif a == "--backoff":
                opts["backoff"] = [float(x) for x in v.split(",") if x]
            elif a == "--timeout":
                opts["timeout"] = float(v)
            elif a == "--permanent-patterns":
                opts["patterns"] = v
            else:
                opts["exit_codes"] = {int(x) for x in v.split(",") if x}
            i += 2
            continue
        raise ValueError(f"unknown flag: {a}")
    if not opts["cmd"]:
        raise ValueError("no command specified (use -- before command)")
    return opts


def attempt(opts: dict, state: dict) -> str:
    state["n"] += 1
    try:
        p = subprocess.run(opts["cmd"], capture_output=True, text=True, timeout=opts["timeout"] or None)  # deliberate-suppress: the command's rc is the verdict below, its stderr is shown whole
        rc, out, err = p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired as exc:
        rc, out, err = 124, "", (exc.stderr.decode() if isinstance(exc.stderr, bytes) else exc.stderr or "") + f"\ntimed out after {opts['timeout']}s"
    _log(f"attempt={state['n']}/{opts['retries']} rc={rc} cmd={opts['cmd'][0]}")
    if err:
        _log("stderr:")
        print(err.rstrip("\n"), file=sys.stderr, flush=True)
    if rc == 0:
        return out
    if rc in opts["exit_codes"]:
        _log(f"permanent exit code {rc} detected (attempt {state['n']}), aborting")
        raise PermanentFailure(str(rc))
    if opts["patterns"] and err and re.search(opts["patterns"], err, re.I):
        _log(f"permanent pattern detected in stderr (attempt {state['n']}), aborting")
        raise PermanentFailure(opts["patterns"])
    if state["n"] < opts["retries"]:
        _log("transient failure, retrying")
    raise TransientFailure(str(rc))


def run(argv: list[str]) -> int:
    try:
        opts = parse(argv)
    except ValueError as exc:
        _log(f"ERROR: {exc}")
        print(USAGE, file=sys.stderr)
        return 1
    policy = RetryPolicy(max_attempts=opts["retries"], wait_seconds=opts["backoff"][0], wait_max_seconds=opts["backoff"][-1], exponential_base=2.0, retryable_exceptions=(TransientFailure,))
    state = {"n": 0}
    try:
        result = retry_sync(attempt, opts, state, policy=policy)
    except PermanentFailure:
        return 1
    except AllAttemptsFailedError:
        _log(f"all {opts['retries']} retries exhausted")
        return 2
    sys.stdout.write(result.value)
    sys.stdout.flush()
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] in ("--help", "-h"):
        print(USAGE)
        return 0
    if argv[0] != "run":
        _log(f"ERROR: unknown command: {argv[0]}")
        print(USAGE, file=sys.stderr)
        return 1
    return run(argv[1:])


if __name__ == "__main__":
    sys.exit(main())
