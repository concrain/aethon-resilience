"""The CLI: one command under the one retry policy; the exit codes the bash and js bridges read."""

import sys


from aethon_resilience import cli

FAST = ["--backoff", "0,0"]


def test_help_and_unknown_command(capsys):
    assert cli.main(["--help"]) == 0
    assert "usage:" in capsys.readouterr().out
    assert cli.main(["nope"]) == 1
    assert cli.main([]) == 0


def test_argument_errors():
    assert cli.main(["run", "--retries"]) == 1
    assert cli.main(["run", "--bogus", "--", "true"]) == 1
    assert cli.main(["run", "--retries", "2"]) == 1


def test_success_passes_stdout(capsys):
    assert cli.main(["run", *FAST, "--", sys.executable, "-c", "print('hello')"]) == 0
    out, err = capsys.readouterr()
    assert out == "hello\n" and "attempt=1/3 rc=0" in err


def test_transient_failures_exhaust_to_2(capsys):
    assert cli.main(["run", "--retries", "2", *FAST, "--", sys.executable, "-c", "import sys; sys.stderr.write('boom\\n'); sys.exit(3)"]) == 2
    err = capsys.readouterr().err
    assert "attempt=2/2 rc=3" in err and "all 2 retries exhausted" in err and "boom" in err


def test_permanent_exit_code_is_1_after_one_attempt(capsys):
    assert cli.main(["run", *FAST, "--permanent-exit-codes", "4,5", "--", sys.executable, "-c", "import sys; sys.exit(5)"]) == 1
    err = capsys.readouterr().err
    assert "permanent exit code 5" in err and "attempt=2" not in err


def test_permanent_pattern_is_1(capsys):
    assert cli.main(["run", *FAST, "--permanent-patterns", "unauthorized|forbidden", "--", sys.executable, "-c", "import sys; sys.stderr.write('401 Unauthorized\\n'); sys.exit(1)"]) == 1
    assert "permanent pattern detected" in capsys.readouterr().err


def test_timeout_is_transient(capsys):
    assert cli.main(["run", "--retries", "1", "--timeout", "0.2", *FAST, "--", sys.executable, "-c", "import time; time.sleep(5)"]) == 2
    assert "rc=124" in capsys.readouterr().err


def test_parse_defaults():
    o = cli.parse(["--", "true"])
    assert (o["retries"], o["backoff"], o["timeout"]) == (3, [1.0, 3.0, 10.0], 0.0)
