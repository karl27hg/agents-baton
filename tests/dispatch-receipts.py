#!/usr/bin/env python3
"""Product CLI receipt integration; fresh authority DBs, no host message calls."""
import concurrent.futures
import json
from pathlib import Path
import sys
import subprocess
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.host_assisted_mock import Sandbox
from agents_baton import cli as baton


class Receipts(unittest.TestCase):
    def setUp(self):
        self.box = Sandbox()
        self.addCleanup(self.box.close)
        self.job = self.box.job()

    def cmd(self, command, entity, *args, ok=True, role="planning", agent="planning-mock", token=True):
        return self.box.cli("dispatch", command, entity, "--role", role, "--agent-id", agent, *args,
                            role_token=role if token else "", ok=ok)

    def configure(self):
        self.cmd("configure", self.job, "--to-agent", "backend-mock", "--thread-id", "mock-backend", "--approval-ref", "test-user-scope")

    def prepare(self, ok=True):
        result = self.cmd("prepare", self.job, "--host-state", "idle", "--approval-ref", "test-direct-scope", ok=ok)
        return json.loads(result) if ok else result

    def begin(self, receipt, ok=True):
        result = self.cmd("begin", receipt, "--host-state", "idle", "--approval-ref", "test-direct-scope", ok=ok)
        return json.loads(result) if ok else result

    def record(self, receipt, result="host_accepted", ok=True, reconcile=False):
        args = ["--result", result, "--reason", "test-host-fact"]
        if result == "host_accepted":
            args += ["--message-ref", "mock-message"]
        if reconcile:
            args += ["--reconcile"]
        output = self.cmd("record", receipt, *args, ok=ok)
        return json.loads(output) if ok else output

    def status(self, receipt):
        return json.loads(self.box.cli("dispatch", "status", receipt))

    def test_opt_in_default_off_and_identity_permissions(self):
        self.prepare(ok=False)
        args = ("--to-agent", "backend-mock", "--thread-id", "mock-backend", "--approval-ref", "test-scope")
        self.cmd("configure", self.job, *args, ok=False, token=False)
        self.cmd("configure", self.job, *args, ok=False, agent="other-agent")
        self.cmd("configure", self.job, *args, ok=False, role="qa", agent="qa-mock")
        self.configure()
        self.cmd("configure", self.job, "--disable", "--reason", "test-maintenance")
        self.prepare(ok=False)

    def test_prepare_begin_once_and_legacy_projection(self):
        self.configure()
        prepared = self.prepare()
        receipt = prepared["receipt_id"]
        self.assertTrue(prepared["created"])
        self.assertFalse(prepared["host_call_allowed"])
        self.assertEqual(prepared["state"], "prepared")
        self.assertFalse(self.prepare()["created"])
        self.record(receipt, ok=False)
        begun = self.begin(receipt)
        self.assertEqual(begun["state"], "sending")
        self.assertTrue(begun["requires_host_authorization"])
        self.begin(receipt, ok=False)
        recorded = self.record(receipt)
        self.record(receipt)
        self.assertFalse(recorded["completion_reported"])
        self.assertFalse(recorded["evidence_accepted"])
        with baton.connect(self.box.db) as con:
            rows = con.execute("select * from handoff_notifications where dispatch_receipt_id=?", (receipt,)).fetchall()
            self.assertEqual(len(rows), 1)
            self.assertEqual(recorded["notification_id"], rows[0]["id"])
        self.assertIn("host_accepted", self.box.cli("notify", "status", self.job))
        self.assertIn("host_accepted", self.box.cli("notify", "list"))
        audit = subprocess.run([str(ROOT / "bin/baton-report"), "--db", str(self.box.db), "audit", "--job", self.job, "--format", "json"],
                               cwd=self.box.root, env=self.box.env, capture_output=True, text=True, timeout=30)
        self.assertEqual(audit.returncode, 0, audit.stderr)
        events = json.loads(audit.stdout)
        self.assertTrue(any(row["source"] == "dispatch" for row in events))

    def test_legacy_record_retry_and_candidates_are_fenced(self):
        self.configure()
        receipt = self.prepare()["receipt_id"]
        self.assertIn("dispatch_prepared", self.box.cli("notify", "candidates", self.job, "--role", "planning", "--from-agent", "planning-mock"))
        self.box.cli("notify", "record", self.job, "--role", "planning", "--from-agent", "planning-mock",
                     "--to-agent", "backend-mock", "--status", "sent", "--message-ref", "mock-legacy", ok=False)
        self.begin(receipt)
        row = self.record(receipt)
        self.box.cli("notify", "retry", self.job, "--role", "planning", "--from-agent", "planning-mock",
                     "--to-agent", "backend-mock", "--notification", str(row["notification_id"]),
                     "--reason", "stale_unclaimed", "--status", "sent", ok=False)

    def test_legacy_success_blocks_new_prepare(self):
        self.configure()
        self.box.cli("notify", "record", self.job, "--role", "planning", "--from-agent", "planning-mock",
                     "--to-agent", "backend-mock", "--status", "sent", "--message-ref", "mock-legacy")
        self.prepare(ok=False)

    def test_simultaneous_prepare_and_begin(self):
        self.configure()
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: self.prepare(), range(2)))
        self.assertEqual(sum(result["created"] for result in results), 1)
        receipt = results[0]["receipt_id"]
        # Raw return codes are needed because one contender must succeed.
        def raw(_):
            return subprocess.run([str(ROOT / "bin/baton"), "--db", str(self.box.db), "--execution-token", self.box._tokens["planning"],
                                   "dispatch", "begin", receipt, "--role", "planning", "--agent-id", "planning-mock",
                                   "--host-state", "idle", "--approval-ref", "test-scope"], cwd=self.box.root,
                                  env=self.box.env, capture_output=True, text=True, timeout=30)
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(raw, range(2)))
        self.assertEqual(sum(result.returncode == 0 for result in results), 1)

    def test_legacy_record_competes_atomically_with_prepare(self):
        self.configure()
        common = [str(ROOT / "bin/baton"), "--db", str(self.box.db)]
        commands = [common + ["--execution-token", self.box._tokens["planning"], "dispatch", "prepare", self.job,
                             "--role", "planning", "--agent-id", "planning-mock", "--host-state", "idle", "--approval-ref", "test-scope"],
                    common + ["notify", "record", self.job, "--role", "planning", "--from-agent", "planning-mock",
                              "--to-agent", "backend-mock", "--status", "sent", "--message-ref", "mock-race"]]
        def call(command):
            return subprocess.run(command, cwd=self.box.root, env=self.box.env, capture_output=True, text=True, timeout=30)
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(call, commands))
        self.assertEqual(sum(result.returncode == 0 for result in results), 1)

    def test_dispatch_rechecks_busy_cr_write_gate_and_shift(self):
        self.configure()
        self.box.cli("role", "permission-add", "backend", "cr.review")
        cr = self.box.cli("cr", "create", "--title", "Product dispatch review", "--author-role", "qa",
                          "--reviewer-role", "backend", "--dir", str(self.box.root / "crs")).split()[0]
        self.box.cli("cr", "submit", cr, "--role", "qa", role_token="qa")
        self.box.cli("cr", "claim-review", cr, "--role", "backend", role_token="backend")
        self.assertIn("active CR review", self.prepare(ok=False).stderr)
        self.box.cli("cr", "release-review", cr, "--role", "backend", "--reason", "test released", role_token="backend")
        with baton.connect(self.box.db) as con:
            con.execute("update handoff_write_paths set write_paths='[\"src/frontend\"]' where job_id=?", (self.job,))
        self.assertIn("outside role", self.prepare(ok=False).stderr)
        with baton.connect(self.box.db) as con:
            con.execute("update handoff_write_paths set write_paths='[]' where job_id=?", (self.job,))
        self.box.cli("stop", "--role", "planning", "--reason", "test sender off duty")
        self.prepare(ok=False)
        self.box.cli("resume", "--role", "planning")
        self.box.cli("shift", "start", "--all", "--duration", "1s")
        time.sleep(1.1)
        self.prepare(ok=False)
        self.box.cli("shift", "extend", "--all", "--duration", "30m")
        self.box.cli("gate", "create", "product-dispatch-gate", "--role", "planning")
        gated = self.box.job(gate="product-dispatch-gate")
        self.job = gated
        self.configure()
        self.prepare(ok=False)
        self.box.cli("gate", "release", "product-dispatch-gate", "--role", "planning", "--evidence", "test gate released")
        self.assertTrue(self.prepare()["created"])

    def test_pending_unknown_and_reconciliation(self):
        self.configure()
        receipt = self.prepare()["receipt_id"]
        self.assertTrue(self.status(receipt)["needs_reconciliation"])
        self.assertFalse(self.prepare()["created"])
        self.begin(receipt)
        self.record(receipt, "unknown")
        self.begin(receipt, ok=False)
        self.record(receipt, ok=False)
        self.record(receipt, reconcile=True)
        self.record(receipt, reconcile=True)
        self.record(receipt, "rejected", ok=False)
        self.assertEqual(sum(event["event_type"] == "reconciled" for event in self.status(receipt)["events"]), 1)

    def test_receiver_capacity_next_watch_and_review_are_pinned(self):
        earlier = self.job
        self.job = self.box.job()
        self.configure()
        receipt = self.prepare()["receipt_id"]
        self.assertIn(self.job, self.box.cli("next", "--role", "backend", "--agent-id", "backend-mock"))
        self.box.claim(earlier, ok=False)
        self.box.cli("role", "permission-add", "backend", "cr.review")
        cr = self.box.cli("cr", "create", "--title", "Reserved receiver review", "--author-role", "qa",
                          "--reviewer-role", "backend", "--dir", str(self.box.root / "crs")).split()[0]
        self.box.cli("cr", "submit", cr, "--role", "qa", role_token="qa")
        self.box.cli("cr", "claim-review", cr, "--role", "backend", role_token="backend", ok=False)
        watched = self.box.cli("watch", "--role", "backend", "--agent-id", "backend-mock", "--timeout", "1", "--interval", "1")
        self.assertIn(self.job, watched)
        self.assertNotIn("cr_review", watched)
        self.assertIn("no_active_peer_session", self.box.cli("notify", "candidates", earlier, "--role", "planning", "--from-agent", "planning-mock"))
        self.begin(receipt)
        self.record(receipt)
        self.box.claim(earlier, ok=False)
        self.box.claim(self.job)
        self.box.finish(self.job)
        self.box.claim(earlier)

    def test_stop_busy_disable_and_late_facts(self):
        self.configure()
        self.cmd("prepare", self.job, "--host-state", "busy", "--approval-ref", "test-scope", ok=False)
        receipt = self.prepare()["receipt_id"]
        self.box.cli("stop", "--all", "--reason", "test-stop")
        self.begin(receipt, ok=False)
        self.record(receipt, "rejected")
        self.box.cli("resume", "--all")
        other = self.box.job()
        self.job = other
        self.configure()
        receipt = self.prepare()["receipt_id"]
        self.begin(receipt)
        self.box.claim(other)
        self.box.cli("stop", "--all", "--reason", "test-late")
        self.box.finish(other)
        result = self.record(receipt)
        self.assertTrue(result["completion_reported"])
        self.assertFalse(result["evidence_accepted"])

    def test_disable_after_prepare_blocks_begin(self):
        self.configure()
        receipt = self.prepare()["receipt_id"]
        self.cmd("configure", self.job, "--disable", "--reason", "cancel wake-up")
        self.begin(receipt, ok=False)
        self.record(receipt, "rejected")

    def test_generation_and_attempt_change(self):
        self.configure()
        self.box.cli("agent", "execution-release", "--role", "backend", "--token", self.box._tokens["backend"], "--stopped-evidence", "test drained")
        self.box.reserve("backend")
        self.prepare(ok=False)
        self.configure()
        receipt = self.prepare()["receipt_id"]
        # Simulate a stale external writer; normal release is fenced by the unresolved receipt.
        with baton.connect(self.box.db) as con:
            con.execute("update role_executions set generation=generation+1 where role_id='backend'")
        self.begin(receipt, ok=False)
        self.record(receipt, "rejected")
        with baton.connect(self.box.db) as con:
            con.execute("update handoff_jobs set attempt=attempt+1 where job_id=?", (self.job,))
        self.prepare(ok=False)

    def test_unresolved_receipts_fence_release_upgrade_and_endpoint(self):
        self.configure()
        receipt = self.prepare()["receipt_id"]
        self.box.cli("agent", "execution-release", "--role", "backend", "--token", self.box._tokens["backend"],
                     "--stopped-evidence", "must not release", ok=False)
        self.box.cli("agent", "session-end", "--agent-id", "backend-mock", "--reason", "must not replace", ok=False)
        self.box.cli("stop", "--all", "--reason", "test upgrade")
        payload = json.loads(self.box.cli("upgrade", "preflight", "--format", "json", ok=False).stdout)
        self.assertEqual(len(payload["unresolved_dispatches"]), 1)
        self.box.cli("migrate", ok=False)
        self.record(receipt, "rejected")
        self.box.cli("agent", "execution-release", "--role", "backend", "--token", self.box._tokens["backend"], "--stopped-evidence", "test reconciled")

    def test_misrouted_receipt_and_safe_metadata(self):
        self.configure()
        receipt = self.prepare()["receipt_id"]
        wrong = Sandbox()
        self.addCleanup(wrong.close)
        wrong.cli("dispatch", "status", receipt, ok=False)
        token = self.box._tokens["backend"]
        self.cmd("begin", receipt, "--host-state", "idle", "--approval-ref", token, ok=False)
        self.begin(receipt)
        self.cmd("record", receipt, "--result", "host_accepted", "--message-ref", token, ok=False)
        result = self.record(receipt)
        text = json.dumps(result)
        for known in self.box._tokens.values():
            self.assertNotIn(known, text)

    def downgrade19(self):
        for role, token in self.box._tokens.items():
            self.box.cli("agent", "execution-release", "--role", role, "--token", token, "--stopped-evidence", "test drained")
        self.box.cli("stop", "--all", "--reason", "test-upgrade-before-schema-change")
        with baton.connect(self.box.db) as con:
            con.execute("drop table dispatch_events")
            con.execute("drop table dispatch_scopes")
            con.execute("alter table handoff_notifications drop column dispatch_receipt_id")
            con.execute("drop table dispatch_receipts")
            con.execute("delete from schema_migrations where version=20")

    def test_migration_preserves_v19_workflow(self):
        self.downgrade19()
        with baton.connect(self.box.db) as con:
            before = con.execute("select * from handoff_jobs").fetchall()
            sessions = con.execute("select * from agent_sessions").fetchall()
        preflight = json.loads(self.box.cli("upgrade", "preflight", "--format", "json"))
        self.assertEqual(preflight["pending_migrations"], ["20:durable_dispatch_receipts"])
        self.box.cli("migrate")
        with baton.connect(self.box.db) as con:
            self.assertEqual(con.execute("select * from handoff_jobs").fetchall(), before)
            self.assertEqual(con.execute("select * from agent_sessions").fetchall(), sessions)
            self.assertEqual(con.execute("select count(*) from dispatch_receipts").fetchone()[0], 0)
        self.box.cli("migrate", "--check")

    def test_migration_collision_rolls_back(self):
        self.downgrade19()
        with baton.connect(self.box.db) as con:
            con.execute("create table dispatch_receipts (receipt_id text primary key)")
            con.execute("insert into dispatch_receipts values ('preserve-me')")
            before = list(con.iterdump())
        self.box.cli("migrate", ok=False)
        with baton.connect(self.box.db) as con:
            self.assertEqual(list(con.iterdump()), before)
            self.assertEqual(con.execute("select max(version) from schema_migrations").fetchone()[0], 19)


if __name__ == "__main__":
    unittest.main(verbosity=2)
