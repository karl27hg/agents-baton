#!/usr/bin/env python3
"""Two local client processes, one disposable Baton authority; no network or model."""
from __future__ import annotations

import concurrent.futures
from datetime import datetime, timezone
import json
import multiprocessing
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time


ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "bin" / "baton"
ROLE = "backend"
AGENT = "example-backend"
TIMEOUT = 30


def cli(db, workspace, env, args, token=""):
    command = [str(CLI), "--db", str(db)]
    if token:
        command += ["--execution-token", token]
    result = subprocess.run(
        command + list(args), cwd=workspace, env=env,
        capture_output=True, text=True, timeout=TIMEOUT,
    )
    return {"code": result.returncode, "stdout": result.stdout, "stderr": result.stderr}


def client_loop(connection, db, workspace, env):
    env = dict(env, BATON_AGENT_ID=AGENT)
    try:
        while True:
            request = connection.recv()
            if request is None:
                return
            try:
                result = cli(db, workspace, env, request["args"], request["token"])
            except subprocess.TimeoutExpired:
                # Never include command arguments: they can contain a reservation token.
                result = {"code": -1, "stdout": "", "stderr": "example CLI timeout"}
            connection.send(result)
    except EOFError:
        return
    finally:
        connection.close()


class Client:
    def __init__(self, name, db, workspace, env):
        self.name = name
        context = multiprocessing.get_context("spawn")
        self.connection, child = context.Pipe()
        self.process = context.Process(target=client_loop, args=(child, db, workspace, env))
        self.process.start()
        child.close()

    def request(self, *args, token=""):
        self.connection.send({"args": args, "token": token})
        if not self.connection.poll(TIMEOUT + 5):
            raise RuntimeError("example client response timeout")
        return self.connection.recv()

    def acquire(self):
        return self.request(
            "agent", "execution-acquire", "--role", ROLE, "--agent-id", AGENT,
            "--device-id", self.name, "--session-id", self.name + "-session",
            "--process-id", str(self.process.pid),
        )

    def close(self, crash=False):
        if self.process.is_alive():
            if crash:
                self.process.terminate()
            else:
                self.connection.send(None)
            self.process.join(timeout=5)
            if self.process.is_alive():
                self.process.kill()
                self.process.join(timeout=5)
        self.connection.close()
        if self.process.is_alive():
            raise RuntimeError("example client did not stop")


def require(condition, label):
    if not condition:
        raise AssertionError(label)


def passed(result, label):
    require(result["code"] == 0, label)
    return result


def rejected(result, text, label):
    require(result["code"] > 0 and text in result["stderr"], label)


def run_example():
    checks = []
    clients = []
    with tempfile.TemporaryDirectory(prefix="baton-two-clients-") as directory:
        workspace = Path(directory)
        db = workspace / "authority.sqlite3"
        (workspace / "home").mkdir()
        (workspace / "tmp").mkdir()
        env = {
            "PATH": str(Path(sys.executable).parent) + os.pathsep + os.defpath,
            "HOME": str(workspace / "home"), "TMPDIR": str(workspace / "tmp"),
            "PYTHONDONTWRITEBYTECODE": "1", "LANG": "en_US.UTF-8", "TZ": "UTC",
            "GIT_CONFIG_NOSYSTEM": "1",
        }

        def authority(*args):
            return passed(cli(db, workspace, env, args), "authority command failed")

        def job(title):
            return authority(
                "register", "--role", ROLE, "--title", title,
                "--objective", "Inspect only; no source edits.",
                "--exit-criteria", "Record this example's checks.",
            )["stdout"].split()[0]

        def claim(client, job_id, token=""):
            return client.request("claim", job_id, "--role", ROLE, "--claimed-by", AGENT, token=token)

        def finish(client, job_id, token):
            return passed(client.request(
                "finish", job_id, "--role", ROLE,
                "--evidence", "Isolated example check completed.", token=token,
            ), "completion report failed")

        def show(job_id):
            return json.loads(authority("handoff", "show", job_id, "--format", "json")["stdout"])

        authority("init")
        authority("role", "boundary-set", ROLE, "--agent-id", AGENT, "--scope", "Read-only example")
        first, queued = job("Initial work"), job("Queued work")
        try:
            for name in ("simulated-device-a", "simulated-device-b"):
                clients.append(Client(name, db, workspace, env))
            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(lambda client: client.acquire(), clients))
            winners = [index for index, result in enumerate(results) if result["code"] == 0]
            require(len(winners) == 1, "reservation race must have exactly one winner")
            winner_index = winners[0]
            winner, other = clients[winner_index], clients[1 - winner_index]
            rejected(results[1 - winner_index], "no automatic takeover", "loser must be fenced")
            slot = json.loads(results[winner_index]["stdout"])
            checks.append("concurrent reservation: exactly one winner")

            rejected(claim(other, first), "matching --execution-token", "missing token was accepted")
            rejected(claim(other, first, "example-invalid-token"), "matching --execution-token", "wrong token was accepted")
            require(show(first)["status"] == "open", "rejected claim changed state")
            checks.append("missing/wrong token: rejected without claiming")
            passed(claim(winner, first, slot["token"]), "owner claim failed")
            rejected(claim(winner, first, slot["token"]), "not open", "duplicate claim was accepted")
            require(show(first)["status"] == "in_progress", "duplicate claim changed state")
            checks.append("matching token: claim accepted; duplicate claim rejected")
            rejected(claim(winner, queued, slot["token"]), "active", "busy agent accepted another job")
            rejected(winner.request(
                "agent", "execution-release", "--role", ROLE, "--token", slot["token"],
                "--stopped-evidence", "Must reject while work is active.",
            ), "drain active workflow", "active workflow reservation was released")
            checks.append("active workflow: second job and premature release rejected")

            # The wrapper is idle here: this is loss after committed claim, not a crash mid-SQL.
            winner.close(crash=True)
            rejected(other.acquire(), "no automatic takeover", "client death caused automatic takeover")
            require(show(first)["status"] == "in_progress", "client death auto-completed work")
            restarted = Client(winner.name + "-restart", db, workspace, env)
            clients.append(restarted)
            rejected(restarted.acquire(), "no automatic takeover", "restart acquired another slot")
            checks.append("client death/restart: claim retained; no automatic takeover")
            # The coordinator retained the token in memory; Baton does not recover lost tokens.
            finish(restarted, first, slot["token"])
            require(show(first)["status"] == "finished", "restart report was not committed")
            restarted.close()
            authority(
                "agent", "execution-release", "--role", ROLE, "--token", slot["token"],
                "--stopped-evidence", "Example coordinator joined original and restarted child processes.",
            )
            checks.append("explicit reconciliation: report, stop confirmation, release")

            moved = json.loads(passed(other.acquire(), "new client reservation failed")["stdout"])
            require(moved["generation"] == slot["generation"] + 1, "generation did not advance")
            rejected(claim(other, queued, slot["token"]), "matching --execution-token", "old token was accepted")
            passed(claim(other, queued, moved["token"]), "new token claim failed")
            checks.append("explicit handover: generation advanced; old token rejected")

            after_expiry = job("Work after deadline")
            authority("shift", "start", "--role", ROLE, "--duration", "1s")
            # A bounded wait for the real deadline avoids modifying workflow tables for expiry.
            time.sleep(1.2)
            rejected(claim(other, after_expiry, moved["token"]), "shift expired", "claim after deadline was accepted")
            require(show(after_expiry)["status"] == "open", "expired shift changed queued work")
            finish(other, queued, moved["token"])
            checks.append("deadline: new claim rejected; already-claimed late report accepted")
            authority("shift", "extend", "--role", ROLE, "--duration", "1h")
            passed(claim(other, after_expiry, moved["token"]), "claim after extension failed")
            finish(other, after_expiry, moved["token"])
            checks.append("explicit shift extension: queued work resumes")
            other.close()
            authority(
                "agent", "execution-release", "--role", ROLE, "--token", moved["token"],
                "--stopped-evidence", "Example coordinator joined the second client process.",
            )
            reservations = authority("agent", "execution-list")
            require(slot["token"] not in reservations["stdout"] and moved["token"] not in reservations["stdout"], "token leaked in execution-list")
            require(not any(row["active"] for row in json.loads(reservations["stdout"])), "reservation still active")
            checks.append("cleanup: no active reservation; execution-list omits tokens")
            return {
                "status": "passed", "scope": "two local processes, one authority DB; no network",
                "version": authority("--version")["stdout"].strip(),
                "checked_at": datetime.now(timezone.utc).isoformat(),
                "checks": checks,
            }
        finally:
            for client in clients:
                client.close()


if __name__ == "__main__":
    print(json.dumps(run_example(), indent=2))
