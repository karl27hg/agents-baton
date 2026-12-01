#!/usr/bin/env python3
"""Development-only dispatch prototype. No App API, network, or existing DB input."""
from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from agents_baton import cli as baton
from agents_baton import boundaries


class Rejected(Exception):
    pass


class MockCrash(Exception):
    pass


@dataclass(frozen=True)
class MockApproval:
    reference: str = "mock-direct-user"
    origin: str = "simulated_direct_user"
    approved: bool = True

    def check(self):
        if not self.approved or self.origin != "simulated_direct_user" or not self.reference.strip():
            raise Rejected("approval_missing")


class MockHost:
    def __init__(self):
        self.states = {}
        self.deliveries = []
        self.outcome = "host_accepted"
        self.lose_ack = False

    def snapshot(self, thread):
        return {"host_id": "local", "thread_id": thread, "state": self.states.get(thread, "idle")}

    def send(self, envelope):
        if self.states.get(envelope["thread_id"], "idle") != "idle":
            return {"state": "rejected", "reference": "mock-busy"}
        self.deliveries.append(dict(envelope))
        if self.lose_ack:
            raise TimeoutError("mock ACK lost; outcome unknown")
        return {"state": self.outcome, "reference": "mock:" + envelope["receipt_id"]}


class Sandbox:
    """Owns a fresh DB; deliberately has no constructor argument for existing project data."""
    def __init__(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="baton-host-mock-")
        self.root = Path(self.temporary.name)
        self.db = self.root / "authority.sqlite3"
        self.authority_id = "mock-authority:" + str(uuid.uuid4())
        (self.root / "home").mkdir()
        (self.root / "tmp").mkdir()
        self.env = {
            "PATH": str(Path(sys.executable).parent) + os.pathsep + os.defpath,
            "HOME": str(self.root / "home"), "TMPDIR": str(self.root / "tmp"),
            "PYTHONDONTWRITEBYTECODE": "1", "LANG": "en_US.UTF-8", "TZ": "UTC",
            "GIT_CONFIG_NOSYSTEM": "1",
        }
        self._tokens = {}
        self._all_tokens = set()
        self.cli("init")
        for role in ("planning", "backend", "qa"):
            args = ["role", "boundary-set", role, "--agent-id", role + "-mock", "--scope", "Mock-only scope"]
            if role == "backend":
                args += ["--write-path", "src/backend"]
            self.cli(*args)
            self.cli("agent", "session-set", "--role", role, "--agent-id", role + "-mock",
                     "--thread-id", "mock-" + role, "--model", "mock-only")
            self.reserve(role)
        self.cli("shift", "start", "--all", "--duration", "30m")
        with baton.connect(self.db) as con:
            con.executescript("""
                create table mock_opt_ins (
                    job_id text not null references handoff_jobs(job_id), attempt integer not null,
                    sender_role text not null, sender_agent text not null, receiver_agent text not null,
                    thread_id text not null, generation integer not null, approval_ref text not null,
                    enabled integer not null, primary key(job_id, attempt)
                );
                create table mock_receipts (
                    receipt_id text primary key, job_id text not null references handoff_jobs(job_id),
                    attempt integer not null, target_role text not null, receiver_agent text not null,
                    sender_role text not null, sender_agent text not null, thread_id text not null,
                    generation integer not null, state text not null
                      check(state in ('pending','host_accepted','rejected','unknown')),
                    message_ref text not null default '', reason text not null default '',
                    created_at text not null, unique(job_id, attempt)
                );
                create table mock_events (
                    id integer primary key, receipt_id text references mock_receipts(receipt_id),
                    event_type text not null, reason text not null, created_at text not null
                );
            """)

    def cli(self, *args, role_token="", ok=True):
        command = [str(ROOT / "bin" / "baton"), "--db", str(self.db)]
        if role_token:
            command += ["--execution-token", self._tokens[role_token]]
        result = subprocess.run(command + list(args), cwd=self.root, env=self.env,
                                text=True, capture_output=True, timeout=30)
        if ok and result.returncode != 0:
            # CLI output may include sensitive arguments in future diagnostics.
            error = result.stderr
            for token in self._tokens.values():
                error = error.replace(token, "[redacted]")
            raise AssertionError("isolated CLI failed: " + error)
        if not ok and result.returncode == 0:
            raise AssertionError("isolated CLI unexpectedly accepted the operation")
        return result.stdout if ok else result

    def reserve(self, role):
        slot = json.loads(self.cli("agent", "execution-acquire", "--role", role,
                                  "--agent-id", role + "-mock", "--device-id", "mock-local",
                                  "--session-id", "mock-" + role, "--process-id", "mock-logical-run"))
        self._tokens[role] = slot["token"]
        self._all_tokens.add(slot["token"])

    def job(self, role="backend", depends_on="", milestone="", write_path="", gate=""):
        args = ["register", "--role", role, "--title", "Mock handoff", "--objective", "Read-only mock check",
                "--exit-criteria", "Record verified checks; no release approval"]
        if depends_on:
            args += ["--depends-on", depends_on]
        if milestone:
            args += ["--milestone", milestone]
        if write_path:
            args += ["--write-path", write_path]
        if gate:
            args += ["--depends-on-gate", gate]
        return self.cli(*args).split()[0]

    def claim(self, job, role="backend", ok=True):
        return self.cli("claim", job, "--role", role, "--claimed-by", role + "-mock", role_token=role, ok=ok)

    def finish(self, job, role="backend"):
        self.cli("finish", job, "--role", role, "--evidence", "Mock check completed", role_token=role)

    def close(self):
        self.temporary.cleanup()


class Coordinator:
    def __init__(self, sandbox, sender_role="planning", sender_agent="planning-mock", sender_token=None):
        self.box = sandbox
        self.role = sender_role
        self.agent = sender_agent
        self.token = sandbox._tokens.get(sender_role) if sender_token is None else sender_token

    def _safe_metadata(self, *values):
        if any(token in value for token in self.box._all_tokens for value in values):
            raise Rejected("secret_in_metadata")

    def _actor(self, con):
        try:
            baton.require_permission(con, self.role, "handoff.register")
            boundaries.require_owner(con, self.role, self.agent, execution=False)
            baton.require_notification_sender(con, self.agent, self.role)
        except (SystemExit, ValueError) as error:
            raise Rejected("sender_identity_or_permission") from error
        slot = con.execute("select token from role_executions where role_id=?", (self.role,)).fetchone()
        if not slot or not slot["token"] or slot["token"] != self.token:
            raise Rejected("sender_token")

    def configure(self, job_id, approval, receiver="backend-mock", thread="mock-backend", enabled=True):
        approval.check()
        self._safe_metadata(approval.reference, receiver, thread)
        with baton.connect(self.box.db) as con:
            baton.begin_immediate(con)
            self._actor(con)
            job = con.execute("select * from handoff_jobs where job_id=?", (job_id,)).fetchone()
            if not job:
                raise Rejected("unknown_job")
            slot = con.execute("select * from role_executions where role_id=?", (job["target_role"],)).fetchone()
            if not slot or not slot["token"]:
                raise Rejected("receiver_reservation")
            con.execute("""insert into mock_opt_ins
                (job_id,attempt,sender_role,sender_agent,receiver_agent,thread_id,generation,approval_ref,enabled)
                values (?,?,?,?,?,?,?,?,?)
                on conflict(job_id,attempt) do update set sender_role=excluded.sender_role,
                sender_agent=excluded.sender_agent,receiver_agent=excluded.receiver_agent,
                thread_id=excluded.thread_id,generation=excluded.generation,
                approval_ref=excluded.approval_ref,enabled=excluded.enabled""",
                (job_id, job["attempt"], self.role, self.agent, receiver, thread,
                 slot["generation"], approval.reference, int(enabled)))

    def _validate(self, con, job_id, approval, snapshot, authority):
        approval.check()
        if authority != self.box.authority_id:
            raise Rejected("wrong_authority")
        self._actor(con)
        job = con.execute("select * from handoff_jobs where job_id=?", (job_id,)).fetchone()
        if not job or job["status"] != "open":
            raise Rejected("job_not_open")
        scope = con.execute("select * from mock_opt_ins where job_id=? and attempt=?", (job_id, job["attempt"])).fetchone()
        if not scope or not scope["enabled"]:
            raise Rejected("opt_in_off")
        if (scope["sender_role"], scope["sender_agent"]) != (self.role, self.agent):
            raise Rejected("scope_sender")
        endpoint = baton.active_agent_session(con, scope["receiver_agent"])
        if not endpoint or (endpoint["role_id"], endpoint["host"], endpoint["thread_id"]) != (job["target_role"], "codex", scope["thread_id"]):
            raise Rejected("receiver_endpoint")
        if snapshot != {"host_id": "local", "thread_id": scope["thread_id"], "state": "idle"}:
            raise Rejected("host_not_idle_or_local")
        slot = con.execute("select * from role_executions where role_id=?", (job["target_role"],)).fetchone()
        if not slot or not slot["token"] or slot["generation"] != scope["generation"]:
            raise Rejected("receiver_generation")
        try:
            baton.require_workstream_assignment(con, scope["receiver_agent"], job["target_role"], job["workstream"], execution=False)
            boundaries.validate_handoff(con, job["target_role"], job_id)
            baton.require_linked_cr_integrity(con, job_id)
        except (SystemExit, ValueError) as error:
            raise Rejected("write_or_cr_contract") from error
        try:
            baton.require_agent_capacity(con, scope["receiver_agent"], handoff_id=job_id)
        except SystemExit as error:
            raise Rejected("receiver_busy") from error
        try:
            baton.require_notification_shift(con, job["target_role"], job_id)
        except SystemExit as error:
            raise Rejected("outside_shift") from error
        if not baton.active_shift_scope(con, job["target_role"]):
            raise Rejected("no_finite_shift")
        if baton.get_stop_control(con, self.role) or not baton.active_shift_scope(con, self.role):
            raise Rejected("sender_outside_shift")
        # Cooperate with legacy notification records; this prototype does not replace their writers.
        if con.execute("select 1 from handoff_notifications where job_id=? and attempt=? and delivery_status='sent'", (job_id, job["attempt"])).fetchone():
            raise Rejected("already_notified")
        return job, scope

    def prepare(self, job_id, approval, snapshot, authority):
        with baton.connect(self.box.db) as con:
            baton.begin_immediate(con)
            job, scope = self._validate(con, job_id, approval, snapshot, authority)
            existing = con.execute("select receipt_id from mock_receipts where job_id=? and attempt=?", (job_id, job["attempt"])).fetchone()
            if existing:
                return existing["receipt_id"], False
            receipt_id = str(uuid.uuid4())
            con.execute("""insert into mock_receipts
                (receipt_id,job_id,attempt,target_role,receiver_agent,sender_role,sender_agent,
                 thread_id,generation,state,created_at) values (?,?,?,?,?,?,?,?,?,'pending',?)""",
                (receipt_id, job_id, job["attempt"], job["target_role"], scope["receiver_agent"],
                 self.role, self.agent, scope["thread_id"], scope["generation"], baton.utc_now()))
            self._event(con, receipt_id, "prepared", "before_host_callback")
            return receipt_id, True

    def _event(self, con, receipt_id, kind, reason):
        con.execute("insert into mock_events(receipt_id,event_type,reason,created_at) values (?,?,?,?)",
                    (receipt_id, kind, reason, baton.utc_now()))

    def resolve(self, receipt_id, state, reference="", reason="", reconcile=False):
        self._safe_metadata(reference, reason)
        if state not in {"host_accepted", "rejected", "unknown"}:
            raise Rejected("invalid_result")
        with baton.connect(self.box.db) as con:
            baton.begin_immediate(con)
            self._actor(con)
            receipt = con.execute("select * from mock_receipts where receipt_id=?", (receipt_id,)).fetchone()
            if not receipt or (receipt["sender_role"], receipt["sender_agent"]) != (self.role, self.agent):
                raise Rejected("receipt_sender")
            if receipt["state"] == state:
                if (receipt["message_ref"], receipt["reason"]) != (reference, reason):
                    raise Rejected("conflicting_result")
                return
            if receipt["state"] != "pending" and not (receipt["state"] == "unknown" and reconcile and reason.strip() and state != "unknown"):
                raise Rejected("result_is_final_or_needs_reconciliation")
            if state == "host_accepted" and not reference.strip():
                raise Rejected("missing_host_reference")
            if state != "host_accepted" and not reason.strip():
                raise Rejected("missing_result_reason")
            # Late facts are retained even when the shift has stopped after the host callback.
            con.execute("update mock_receipts set state=?,message_ref=?,reason=? where receipt_id=?",
                        (state, reference, reason, receipt_id))
            self._event(con, receipt_id, "reconciled" if reconcile else "host_result", reason)

    def deliver(self, job_id, approval, host, authority=None, before_send=None, crash=""):
        authority = self.box.authority_id if authority is None else authority
        with baton.connect(self.box.db) as con:
            scope = con.execute("select thread_id from mock_opt_ins where job_id=? order by attempt desc limit 1", (job_id,)).fetchone()
        thread = scope["thread_id"] if scope else "unconfigured"
        receipt_id, new = self.prepare(job_id, approval, host.snapshot(thread), authority)
        if not new:
            return self.status(receipt_id)
        if crash == "after_prepare":
            raise MockCrash("pending receipt committed before callback")
        if before_send:
            before_send()
        try:
            with baton.connect(self.box.db) as con:
                baton.begin_immediate(con)
                job, scope = self._validate(con, job_id, approval, host.snapshot(thread), authority)
                receipt = con.execute("select * from mock_receipts where receipt_id=?", (receipt_id,)).fetchone()
                if receipt["state"] != "pending" or (job["attempt"], scope["generation"], scope["thread_id"]) != (receipt["attempt"], receipt["generation"], receipt["thread_id"]):
                    raise Rejected("receipt_changed")
                envelope = {"mock_only": True, "contract_version": 1, "receipt_id": receipt_id,
                            "authority_id": authority, "job_id": job_id, "attempt": job["attempt"],
                            "target_role": job["target_role"], "agent_id": scope["receiver_agent"],
                            "thread_id": thread, "host_id": "local", "generation": scope["generation"]}
        except Rejected as error:
            self.resolve(receipt_id, "rejected", reason=str(error))
            return self.status(receipt_id)
        try:
            result = host.send(envelope)
        except TimeoutError:
            self.resolve(receipt_id, "unknown", reason="ack_lost")
            return self.status(receipt_id)
        if crash == "after_send":
            raise MockCrash("host may have accepted; no result committed")
        state = result["state"]
        self.resolve(receipt_id, state, reference=result["reference"], reason="mock_host_result")
        return self.status(receipt_id)

    def status(self, receipt_id):
        with baton.connect(self.box.db) as con:
            receipt = con.execute("select * from mock_receipts where receipt_id=?", (receipt_id,)).fetchone()
            if not receipt:
                raise Rejected("unknown_receipt")
            job = con.execute("select status,attempt,claimed_by,closure_evidence from handoff_jobs where job_id=?", (receipt["job_id"],)).fetchone()
            reported = bool(job and job["attempt"] == receipt["attempt"] and job["claimed_by"] == receipt["receiver_agent"] and job["status"] == "finished" and (job["closure_evidence"] or "").strip())
            events = [dict(row) for row in con.execute("select event_type,reason from mock_events where receipt_id=? order by id", (receipt_id,))]
        return {"mock_only": True, "receipt_id": receipt_id, "host_state": receipt["state"],
                "workflow_state": job["status"] if job else "missing", "completion_reported": reported,
                "evidence_accepted": False, "needs_reconciliation": receipt["state"] in {"pending", "unknown"},
                "events": events}


def demo():
    box = Sandbox()
    try:
        job = box.job()
        coordinator, host, approval = Coordinator(box), MockHost(), MockApproval()
        coordinator.configure(job, approval)
        result = coordinator.deliver(job, approval, host)
        receipt_id = result["receipt_id"]
        coordinator.deliver(job, approval, host)
        box.claim(job)
        box.finish(job)
        return {"mock_only": True, "version": box.cli("--version").strip(),
                "host_callback_count": len(host.deliveries), "result": coordinator.status(receipt_id)}
    finally:
        box.close()


if __name__ == "__main__":
    print(json.dumps(demo(), indent=2))
