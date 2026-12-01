#!/usr/bin/env python3
"""Mock transport with real project-local Baton guards; never touches operational DBs."""
import concurrent.futures
import json
from pathlib import Path
import sys
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.host_assisted_mock import Coordinator, MockApproval, MockCrash, MockHost, Rejected, Sandbox
from agents_baton import cli as baton


class HostAssistedMock(unittest.TestCase):
    def setUp(self):
        self.box = Sandbox()
        self.addCleanup(self.box.close)
        self.coordinator = Coordinator(self.box)
        self.host = MockHost()
        self.approval = MockApproval()
        self.job = self.box.job()

    def enable(self):
        self.coordinator.configure(self.job, self.approval)

    def deliver(self, **options):
        return self.coordinator.deliver(self.job, self.approval, self.host, **options)

    def receipt(self):
        with baton.connect(self.box.db) as con:
            return con.execute("select receipt_id from mock_receipts where job_id=?", (self.job,)).fetchone()[0]

    def assert_rejected(self, code, callback):
        with self.assertRaisesRegex(Rejected, "^" + code + "$"):
            callback()
        self.assertEqual(len(self.host.deliveries), 0)

    def test_default_off_and_forwarded_approval(self):
        self.assert_rejected("opt_in_off", self.deliver)
        self.enable()
        for approval in (MockApproval(approved=False), MockApproval(origin="forwarded_agent")):
            self.assert_rejected("approval_missing", lambda: self.coordinator.deliver(self.job, approval, self.host))
        self.coordinator.configure(self.job, self.approval, enabled=False)
        self.assert_rejected("opt_in_off", self.deliver)

    def test_authority_sender_and_endpoint(self):
        self.enable()
        self.assert_rejected("wrong_authority", lambda: self.deliver(authority="other-authority"))
        wrong = Coordinator(self.box, sender_agent="other-agent")
        self.assert_rejected("sender_identity_or_permission", lambda: wrong.deliver(self.job, self.approval, self.host))
        worker = Coordinator(self.box, sender_role="backend", sender_agent="backend-mock")
        self.assert_rejected("sender_identity_or_permission", lambda: worker.deliver(self.job, self.approval, self.host))
        self.coordinator.configure(self.job, self.approval, receiver="qa-mock")
        self.assert_rejected("receiver_endpoint", self.deliver)
        self.coordinator.configure(self.job, self.approval, thread="missing-endpoint")
        self.assert_rejected("receiver_endpoint", self.deliver)

    def test_reservation_generation_and_tokens(self):
        self.enable()
        wrong = Coordinator(self.box, sender_token="invalid")
        self.assert_rejected("sender_token", lambda: wrong.deliver(self.job, self.approval, self.host))
        old = self.box._tokens["backend"]
        self.box.cli("agent", "execution-release", "--role", "backend", "--token", old, "--stopped-evidence", "Mock logical run drained")
        self.assert_rejected("receiver_generation", self.deliver)
        self.box.reserve("backend")
        self.assert_rejected("receiver_generation", self.deliver)
        self.enable()
        accepted = self.deliver()
        self.assertEqual(accepted["host_state"], "host_accepted")
        self.box._tokens["backend"] = old
        self.box.claim(self.job, ok=False)
        with baton.connect(self.box.db) as con:
            self.assertEqual(con.execute("select status from handoff_jobs where job_id=?", (self.job,)).fetchone()[0], "open")

    def test_busy_host_and_receiver(self):
        self.enable()
        self.host.states["mock-backend"] = "active"
        self.assert_rejected("host_not_idle_or_local", self.deliver)
        self.host.states["mock-backend"] = "idle"
        busy = self.box.job()
        self.box.claim(busy)
        self.assert_rejected("receiver_busy", self.deliver)

    def test_sender_role_stop_blocks_new_dispatch_but_not_late_facts(self):
        self.enable()
        with self.assertRaises(MockCrash):
            self.deliver(crash="after_prepare")
        receipt = self.receipt()
        self.box.cli("stop", "--role", "planning", "--reason", "Mock coordinator off duty")
        self.assert_rejected("sender_outside_shift", self.deliver)
        self.coordinator.resolve(receipt, "rejected", reason="operator_confirmed_no_send")
        self.assertEqual(self.coordinator.status(receipt)["host_state"], "rejected")

    def test_active_review_is_busy(self):
        self.enable()
        self.box.cli("role", "permission-add", "backend", "cr.review")
        cr = self.box.cli("cr", "create", "--title", "Mock review", "--author-role", "qa",
                          "--reviewer-role", "backend", "--dir", str(self.box.root / "crs")).split()[0]
        self.box.cli("cr", "submit", cr, "--role", "qa", role_token="qa")
        self.box.cli("cr", "claim-review", cr, "--role", "backend", "--claimed-by", "backend-mock", role_token="backend")
        self.assert_rejected("receiver_busy", self.deliver)

    def test_gate_release_requires_authorized_action(self):
        self.box.cli("gate", "create", "mock-validation", "--role", "planning")
        gated = self.box.job(gate="mock-validation")
        self.coordinator.configure(gated, self.approval)
        self.assert_rejected("job_not_open", lambda: self.coordinator.deliver(gated, self.approval, self.host))
        self.box.cli("gate", "release", "mock-validation", "--role", "planning", "--evidence", "Authorized mock validation")
        result = self.coordinator.deliver(gated, self.approval, self.host)
        self.assertEqual(result["host_state"], "host_accepted")
        self.assertFalse(result["completion_reported"])

    def test_nonlocal_snapshot_and_attempt_scope(self):
        self.enable()
        self.host.snapshot = lambda thread: {"host_id": "remote", "thread_id": thread, "state": "idle"}
        self.assert_rejected("host_not_idle_or_local", self.deliver)
        self.host = MockHost()
        # Synthetic new-attempt metadata checks that an old opt-in never carries over.
        with baton.connect(self.box.db) as con:
            con.execute("update handoff_jobs set attempt=attempt+1 where job_id=?", (self.job,))
        self.assert_rejected("opt_in_off", self.deliver)

    def test_host_changes_to_busy_at_callback(self):
        self.enable()
        original = self.host.send
        def race(envelope):
            self.host.states["mock-backend"] = "active"
            return original(envelope)
        self.host.send = race
        result = self.deliver()
        self.assertEqual(result["host_state"], "rejected")
        self.assertEqual(len(self.host.deliveries), 0)

    def test_stop_and_endpoint_change_between_prepare_and_send(self):
        self.enable()
        result = self.deliver(before_send=lambda: self.box.cli("stop", "--role", "backend", "--reason", "Mock stop"))
        self.assertEqual(result["host_state"], "rejected")
        self.assertEqual(len(self.host.deliveries), 0)
        self.box.cli("resume", "--role", "backend")
        another = self.box.job()
        self.coordinator.configure(another, self.approval)
        def replace():
            self.box.cli("agent", "execution-release", "--role", "backend", "--token", self.box._tokens["backend"], "--stopped-evidence", "Mock drained")
            self.box.cli("agent", "session-set", "--role", "backend", "--agent-id", "backend-mock", "--thread-id", "mock-replaced", "--model", "mock-only", "--replace")
            self.box.reserve("backend")
        result = self.coordinator.deliver(another, self.approval, self.host, before_send=replace)
        self.assertEqual(result["host_state"], "rejected")
        self.assertEqual(len(self.host.deliveries), 0)

    def test_expiry_no_finite_shift_and_milestone(self):
        self.enable()
        self.box.cli("shift", "start", "--all", "--duration", "1s")
        time.sleep(1.1)
        self.assert_rejected("outside_shift", self.deliver)
        self.box.cli("resume", "--all")
        with baton.connect(self.box.db) as con:
            con.execute("delete from handoff_controls")
        self.assert_rejected("no_finite_shift", self.deliver)
        self.box.cli("shift", "start", "--all", "--duration", "30m")
        self.box.cli("milestone", "create", "--role", "planning", "--title", "Mock milestone")
        milestone = json.loads(self.box.cli("milestone", "list", "--format", "json"))[0]["milestone_id"]
        linked = self.box.job(milestone=milestone)
        self.coordinator.configure(linked, self.approval)
        with baton.connect(self.box.db) as con:
            con.execute("update milestones set status='completed' where milestone_id=?", (milestone,))
        self.assert_rejected("outside_shift", lambda: self.coordinator.deliver(linked, self.approval, self.host))

    def test_blocked_dependency_and_changed_write_contract(self):
        self.enable()
        blocked = self.box.job(depends_on=self.job)
        self.coordinator.configure(blocked, self.approval)
        self.assert_rejected("job_not_open", lambda: self.coordinator.deliver(blocked, self.approval, self.host))
        with baton.connect(self.box.db) as con:
            con.execute("update handoff_write_paths set write_paths=? where job_id=?", (json.dumps(["src/frontend"]), self.job))
        self.assert_rejected("write_or_cr_contract", self.deliver)

    def test_simultaneous_coordinators_and_duplicate(self):
        self.enable()
        def send_once(_):
            return Coordinator(self.box).deliver(self.job, self.approval, self.host)
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(send_once, range(2)))
        self.assertEqual(len({result["receipt_id"] for result in results}), 1)
        self.assertEqual(len(self.host.deliveries), 1)
        self.deliver()
        self.assertEqual(len(self.host.deliveries), 1)

    def test_crash_after_prepare_persists_without_resend(self):
        self.enable()
        with self.assertRaises(MockCrash):
            self.deliver(crash="after_prepare")
        recovered = Coordinator(self.box).deliver(self.job, self.approval, self.host)
        self.assertEqual(recovered["host_state"], "pending")
        self.assertTrue(recovered["needs_reconciliation"])
        self.assertEqual(len(self.host.deliveries), 0)

    def test_crash_after_send_persists_without_resend(self):
        self.enable()
        with self.assertRaises(MockCrash):
            self.deliver(crash="after_send")
        recovered = Coordinator(self.box).deliver(self.job, self.approval, self.host)
        self.assertEqual(recovered["host_state"], "pending")
        self.assertFalse(recovered["completion_reported"])
        self.assertEqual(len(self.host.deliveries), 1)

    def test_ack_loss_reconciliation_and_idempotent_report(self):
        self.enable()
        self.host.lose_ack = True
        unknown = self.deliver()
        self.assertEqual(unknown["host_state"], "unknown")
        self.deliver()
        self.assertEqual(len(self.host.deliveries), 1)
        receipt = unknown["receipt_id"]
        with self.assertRaises(Rejected):
            self.coordinator.resolve(receipt, "host_accepted", reference="mock-proof")
        self.coordinator.resolve(receipt, "host_accepted", reference="mock-proof", reason="mock_operator_checked", reconcile=True)
        self.coordinator.resolve(receipt, "host_accepted", reference="mock-proof", reason="mock_operator_checked", reconcile=True)
        with self.assertRaises(Rejected):
            self.coordinator.resolve(receipt, "rejected", reason="overwrite")
        status = self.coordinator.status(receipt)
        self.assertEqual(sum(event["event_type"] == "reconciled" for event in status["events"]), 1)
        self.assertFalse(status["completion_reported"])

    def test_claim_restart_late_report_and_late_host_record(self):
        self.enable()
        with self.assertRaises(MockCrash):
            self.deliver(crash="after_send")
        receipt = self.receipt()
        self.box.claim(self.job)
        self.box.claim(self.job, ok=False)
        self.box.cli("stop", "--all", "--reason", "End mock shift")
        restarted = Coordinator(self.box)
        restarted.resolve(receipt, "host_accepted", reference="mock-proof", reason="late_host_fact")
        self.box.finish(self.job)
        status = restarted.status(receipt)
        self.assertTrue(status["completion_reported"])
        self.assertFalse(status["evidence_accepted"])
        with self.assertRaises(Rejected):
            restarted.deliver(self.job, self.approval, self.host)
        self.assertEqual(len(self.host.deliveries), 1)

    def test_host_final_is_not_completion_or_validation(self):
        self.enable()
        validation = self.box.job(role="qa", depends_on=self.job)
        successor = self.box.job(depends_on=validation)
        accepted = self.deliver()
        self.host.states["mock-backend"] = "final"
        self.assertFalse(accepted["completion_reported"])
        self.assertFalse(self.coordinator.status(accepted["receipt_id"])["completion_reported"])
        self.box.claim(successor, ok=False)
        self.box.claim(self.job)
        self.box.finish(self.job)
        self.assertTrue(self.coordinator.status(accepted["receipt_id"])["completion_reported"])
        self.assertFalse(self.coordinator.status(accepted["receipt_id"])["evidence_accepted"])
        self.box.claim(successor, ok=False)
        self.box.claim(validation, role="qa")
        self.box.finish(validation, role="qa")
        self.box.claim(successor)

    def test_safe_payload_and_real_schema_unchanged(self):
        self.enable()
        result = self.deliver()
        with baton.connect(self.box.db) as con:
            safe = json.dumps([result, self.host.deliveries, [dict(row) for row in con.execute("select * from mock_opt_ins")],
                               [dict(row) for row in con.execute("select * from mock_receipts")], [dict(row) for row in con.execute("select * from mock_events")]])
            self.assertEqual(con.execute("select max(version) from schema_migrations").fetchone()[0], baton.LATEST_SCHEMA_VERSION)
        for token in self.box._tokens.values():
            self.assertNotIn(token, safe)
        self.assertTrue(self.host.deliveries[0]["mock_only"])

    def test_tokens_cannot_be_inserted_as_metadata(self):
        token = self.box._tokens["backend"]
        self.assert_rejected("secret_in_metadata", lambda: self.coordinator.configure(self.job, MockApproval(reference=token)))
        self.enable()
        accepted = self.deliver()
        with self.assertRaisesRegex(Rejected, "^secret_in_metadata$"):
            self.coordinator.resolve(accepted["receipt_id"], "host_accepted", reference="leak:" + token)
        self.assertNotIn(token, json.dumps(self.coordinator.status(accepted["receipt_id"])))


if __name__ == "__main__":
    unittest.main(verbosity=2)
