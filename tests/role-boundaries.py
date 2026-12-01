#!/usr/bin/env python3
"""Real CLI integration checks; every database/workspace is test-local."""
import concurrent.futures
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / 'bin/baton'


class Boundaries(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='baton-role-boundary-')
        self.db = Path(self.tmp.name) / 'baton.sqlite3'
        self.env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
        for key in ('BATON_DB','BATON_AGENT_ID','BATON_AGENT_ID_FILE','BATON_EXECUTION_TOKEN','BATON_WORKSPACE_ROOT','HANDOFF_AGENT_ID','HANDOFF_AGENT_ID_FILE'):
            self.env.pop(key, None)
        self.run_cli('init')

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *args, ok=True, token=''):
        argv = [str(CLI), '--db', str(self.db)]
        if token:
            argv += ['--execution-token', token]
        result = subprocess.run(argv + list(args), cwd=self.tmp.name, env=self.env, capture_output=True, text=True)
        if ok:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def boundary(self, role='backend', agent='backend-one', *paths):
        args = ['role','boundary-set',role,'--agent-id',agent,'--scope','Own backend sources']
        for path in paths:
            args += ['--write-path',path]
        return self.run_cli(*args)

    def job(self, role='backend', path=None):
        args = ['register','--role',role,'--title','Scoped work','--objective','Perform registered work','--exit-criteria','Evidence matches scope']
        if path:
            args += ['--write-path',path]
        return self.run_cli(*args).stdout.split()[0]

    def session(self, agent, thread, ok=True):
        return self.run_cli('agent','session-set','--role','backend','--agent-id',agent,'--thread-id',thread,'--model','test-model',ok=ok)

    def acquire(self, device, ok=True):
        result = self.run_cli('agent','execution-acquire','--role','backend','--agent-id','backend-one','--device-id',device,'--session-id','cli-session','--process-id','123',ok=ok)
        return json.loads(result.stdout) if ok else result

    def test_owner_and_scope(self):
        self.boundary('backend','backend-one','src/backend')
        self.session('backend-one','thread1')
        self.session('backend-two','thread2',ok=False)
        self.run_cli('agent','workstream-add','api','--role','backend','--agent-id','backend-two',ok=False)
        self.run_cli('role','boundary-set','frontend','--agent-id','backend-one','--scope','Frontend',ok=False)
        self.run_cli('role','boundary-set','frontend','--agent-id','frontend-one','--scope','Frontend','--write-path','src',ok=False)
        self.run_cli('role','boundary-set','frontend','--agent-id','frontend-one','--scope','Frontend','--write-path','SRC/Backend',ok=False)
        self.run_cli('role','boundary-set','frontend','--agent-id','frontend-one','--scope','Frontend','--write-path','src/backend-extra')
        for path in ('src/../frontend','.git/config','src/backend/*','/tmp/source','src/backend//file'):
            self.run_cli('role','boundary-set','qa','--agent-id','qa-one','--scope','QA','--write-path',path,ok=False)
        self.run_cli('register','--role','backend','--title','Outside','--objective','Outside','--exit-criteria','Done','--write-path','src/frontend',ok=False)
        job = self.job(path='src/backend/api.py')
        payload = json.loads(self.run_cli('handoff','show',job,'--format','json').stdout)
        self.assertEqual(payload['write_paths'], ['src/backend/api.py'])
        self.assertEqual(payload['write_enforcement'], 'declaration_only_no_filesystem_sandbox')
        self.run_cli('claim',job,'--role','backend','--claimed-by','backend-two',ok=False)
        self.run_cli('claim',job,'--role','backend','--claimed-by','backend-one')
        self.run_cli('role','boundary-set','backend','--agent-id','backend-one','--scope','Narrowed',ok=False)
        self.run_cli('finish',job,'--role','backend','--evidence','Done')
        self.run_cli('role','boundary-set','backend','--agent-id','backend-one','--scope','Read only')
        pending = self.job()
        self.run_cli('claim',pending,'--role','backend','--claimed-by','backend-one')

    def test_scope_rechecked_after_change(self):
        self.boundary('backend','backend-one','src/backend')
        job = self.job(path='src/backend/api.py')
        self.boundary()
        self.run_cli('claim',job,'--role','backend','--claimed-by','backend-one',ok=False)
        with sqlite3.connect(self.db) as con:
            self.assertEqual(con.execute('select status from handoff_jobs where job_id=?',(job,)).fetchone()[0], 'open')

    def test_reservation_fences_transitions_and_move(self):
        self.boundary()
        slot = self.acquire('mac')
        self.acquire('windows',ok=False)
        job = self.job()
        self.run_cli('claim',job,'--role','backend','--claimed-by','backend-one',ok=False)
        self.run_cli('claim',job,'--role','backend','--claimed-by','backend-one',token=slot['token'])
        self.run_cli('finish',job,'--role','backend','--evidence','Done',ok=False)
        self.run_cli('agent','execution-release','--role','backend','--token',slot['token'],'--stopped-evidence','Stopped',ok=False)
        self.run_cli('finish',job,'--role','backend','--evidence','Done',token=slot['token'])
        self.run_cli('agent','execution-release','--role','backend','--token',slot['token'],'--stopped-evidence','Operator verified old process stop')
        moved = self.acquire('windows')
        self.assertEqual(moved['generation'], slot['generation']+1)
        job2 = self.job()
        self.run_cli('claim',job2,'--role','backend','--claimed-by','backend-one',token=slot['token'],ok=False)
        self.run_cli('claim',job2,'--role','backend','--claimed-by','backend-one',token=moved['token'])
        self.run_cli('agent','execution-release','--role','backend','--token',slot['token'],'--stopped-evidence','Old assertion',ok=False)
        audit = json.loads(self.run_cli('agent','execution-list').stdout)
        self.assertTrue(audit[0]['active'])
        self.assertNotIn('token',audit[0])

    def test_review_reservation_and_write_handoff(self):
        self.boundary('sm','sm-one')
        self.boundary('backend','backend-one','src/backend')
        cr = self.run_cli('cr','create','--title','Reviewed change','--author-role','planning','--reviewer-role','sm','--dir',str(Path(self.tmp.name)/'crs')).stdout.split()[0]
        self.run_cli('cr','submit',cr,'--role','planning')
        reservation = json.loads(self.run_cli('agent','execution-acquire','--role','sm','--agent-id','sm-one','--device-id','mac','--session-id','review-session','--process-id','review-process').stdout)
        self.run_cli('cr','claim-review',cr,'--role','sm','--claimed-by','sm-one',ok=False)
        self.run_cli('cr','claim-review',cr,'--role','sm','--claimed-by','sm-one',token=reservation['token'])
        self.run_cli('cr','approve',cr,'--role','sm','--claimed-by','sm-one','--evidence','Reviewed',ok=False)
        self.run_cli('cr','approve',cr,'--role','sm','--claimed-by','sm-one','--evidence','Reviewed',token=reservation['token'])
        self.run_cli('cr','create-handoff',cr,'--by-role','sm','--title','Outside','--role','backend','--objective','Implement','--exit-criteria','Done','--write-path','src/frontend',token=reservation['token'],ok=False)
        result = self.run_cli('cr','create-handoff',cr,'--by-role','sm','--title','Backend','--role','backend','--objective','Implement','--exit-criteria','Done','--write-path','src/backend/api.py',token=reservation['token'])
        job = result.stdout.split()[1]
        self.run_cli('claim',job,'--role','backend','--claimed-by','backend-one')
        with sqlite3.connect(self.db) as con:
            self.assertEqual(json.loads(con.execute('select write_paths from handoff_write_paths where job_id=?',(job,)).fetchone()[0]), ['src/backend/api.py'])

    def test_concurrent_slot_one_winner(self):
        self.boundary()
        def reserve(device):
            return subprocess.run([str(CLI),'--db',str(self.db),'agent','execution-acquire','--role','backend','--agent-id','backend-one','--device-id',device,'--session-id',device,'--process-id','123'],env=self.env,cwd=self.tmp.name,capture_output=True,text=True)
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(reserve, ['mac','windows']))
        self.assertEqual(sum(result.returncode == 0 for result in results),1)

    def cr(self):
        return self.run_cli('cr','create','--title','Boundary review','--author-role','planning','--reviewer-role','sm','--dir',str(Path(self.tmp.name)/'crs')).stdout.split()[0]

    def test_reviewer_identity_for_all_decisions(self):
        self.boundary('sm','sm-one')
        cr = self.cr()
        self.run_cli('cr','submit',cr,'--role','planning')
        self.run_cli('cr','approve',cr,'--role','sm','--claimed-by','sm-one')
        commands = [
            ('seal',cr,'--role','sm','--evidence','Reviewed'),
            ('create-handoff',cr,'--by-role','sm','--title','Implement','--role','backend','--objective','Implement','--exit-criteria','Done'),
            ('link-handoff',cr,'missing','--role','sm','--reason','Reviewed'),
            ('supersede-handoff',cr,'missing','--replacement','other','--role','sm','--reason','Reviewed'),
            ('mark-implemented',cr,'--role','sm','--evidence','Reviewed'),
        ]
        self.env['BATON_AGENT_ID'] = 'wrong-owner'
        for command in commands:
            result = self.run_cli('cr',*command,ok=False)
            self.assertIn('bound to agent sm-one', result.stderr)
        # Explicit identity takes precedence over the environment, and role-only fallback remains valid.
        self.run_cli('cr','seal',cr,'--role','sm','--claimed-by','sm-one','--evidence','Reviewed')
        self.env.pop('BATON_AGENT_ID')
        self.run_cli('cr','seal',cr,'--role','sm','--evidence','Reviewed')

    def test_review_claim_respects_stop_and_deadline_but_allows_late_report(self):
        self.boundary('sm','sm-one')
        cr = self.cr()
        self.run_cli('cr','submit',cr,'--role','planning')
        for scope in ('--all','--role'):
            options = [scope] if scope == '--all' else [scope,'sm']
            self.run_cli('stop',*options,'--reason','Maintenance')
            result = self.run_cli('cr','claim-review',cr,'--role','sm','--claimed-by','sm-one',ok=False)
            self.assertIn('stopped',result.stderr)
            self.run_cli('cr','approve',cr,'--role','sm','--evidence','Unclaimed review',ok=False)
            self.run_cli('resume',*options)
        self.run_cli('shift','start','--role','sm','--duration','1h')
        with sqlite3.connect(self.db) as con:
            con.execute("update handoff_controls set work_until='2000-01-01 00:00:00.000000 UTC' where scope='role:sm'")
        self.assertIn('shift expired',self.run_cli('cr','claim-review',cr,'--role','sm',ok=False).stderr)
        self.run_cli('shift','extend','--role','sm','--duration','1h')
        self.run_cli('cr','claim-review',cr,'--role','sm')
        self.run_cli('stop','--all','--reason','End shift')
        self.run_cli('cr','release-review',cr,'--role','sm','--reason','Late release')
        self.run_cli('resume','--all')
        self.run_cli('cr','claim-review',cr,'--role','sm')
        self.run_cli('stop','--all','--reason','End shift')
        self.run_cli('cr','approve',cr,'--role','sm','--evidence','Late decision')

    def test_endpoint_end_cannot_bypass_reservation(self):
        self.boundary()
        self.session('backend-one','thread1')
        slot = self.acquire('mac')
        for token in ('',slot['token']):
            result = self.run_cli('agent','session-end','--agent-id','backend-one','--reason','Replace',token=token,ok=False)
            self.assertIn('reservation is active',result.stderr)
        self.run_cli('agent','session-set','--role','backend','--agent-id','backend-one','--thread-id','thread2','--model','test','--replace',token=slot['token'],ok=False)
        self.run_cli('agent','session-set','--role','backend','--agent-id','backend-one','--thread-id','thread1','--model','test',token=slot['token'])
        self.run_cli('agent','execution-release','--role','backend','--token',slot['token'],'--stopped-evidence','Process stopped')
        self.run_cli('agent','session-end','--agent-id','backend-one','--reason','Replace')
        self.session('backend-one','thread2')

    def test_legacy_declaration_requires_explicit_authorized_review(self):
        self.boundary('backend','backend-one','src/backend')
        job = self.job()
        with sqlite3.connect(self.db) as con:
            con.execute('delete from handoff_write_paths where job_id=?',(job,))
        payload = json.loads(self.run_cli('handoff','show',job,'--format','json').stdout)
        self.assertEqual(payload['write_declaration'],'legacy_undeclared')
        self.assertIn('declare-writes',self.run_cli('claim',job,'--role','backend',ok=False).stderr)
        args = ['handoff','declare-writes',job,'--reason','Reviewed old contract']
        self.run_cli(*args,'--role','backend','--read-only',ok=False)
        self.run_cli(*args,'--role','sm','--write-path','src/frontend',ok=False)
        self.run_cli(*args,'--role','sm','--write-path','src/backend/api.py')
        self.run_cli('claim',job,'--role','backend')
        self.run_cli(*args,'--role','sm','--read-only',ok=False)
        self.run_cli('finish',job,'--role','backend','--evidence','Late report kept')
        self.run_cli(*args,'--role','sm','--read-only',ok=False)
        readonly = self.job()
        with sqlite3.connect(self.db) as con:
            con.execute('delete from handoff_write_paths where job_id=?',(readonly,))
        self.run_cli('handoff','declare-writes',readonly,'--role','sm','--reason','Read only audit','--read-only')
        payload = json.loads(self.run_cli('handoff','show',readonly,'--format','json').stdout)
        self.assertEqual(payload['write_declaration'],'read_only')
        self.run_cli('claim',readonly,'--role','backend')

    def test_revision_grant_is_only_for_current_cr_body(self):
        cr = self.cr()
        self.run_cli('cr','submit',cr,'--role','planning')
        revision = self.run_cli('cr','request-revision',cr,'--role','sm','--reason','Clarify design').stdout.split()[2]
        payload = json.loads(self.run_cli('handoff','show',revision,'--format','json').stdout)
        self.assertEqual(payload['write_declaration'],'cr_body_only')
        self.assertEqual(payload['write_paths'],[])
        self.assertEqual(payload['cr_body_grant']['cr_id'],cr)
        arbitrary = self.job()
        self.run_cli('handoff','declare-writes',arbitrary,'--role','sm','--reason','Invalid grant','--cr-body',cr,ok=False)
        self.run_cli('claim',revision,'--role','planning')
        self.run_cli('cr','resubmit',cr,'--role','planning','--claimed-by','wrong-author',ok=False)
        self.run_cli('cr','resubmit',cr,'--role','planning','--evidence','Body revised')
        self.run_cli('finish',revision,'--role','planning','--evidence','Resubmitted')
        with sqlite3.connect(self.db) as con:
            con.execute("update handoff_jobs set status='open',claimed_by=null where job_id=?",(revision,))
        self.assertIn('no longer active',self.run_cli('claim',revision,'--role','planning',ok=False).stderr)

    def test_preflight_reservation_and_migration_rehearsal_are_readonly(self):
        self.boundary()
        slot = self.acquire('mac')
        self.run_cli('stop','--all','--reason','Upgrade')
        with sqlite3.connect(self.db) as con:
            before = list(con.iterdump())
        result = self.run_cli('upgrade','preflight','--format','json',ok=False)
        payload = json.loads(result.stdout)
        self.assertEqual(payload['status'],'not_ready')
        self.assertTrue(payload['migration_rehearsal_ok'])
        self.assertEqual(len(payload['active_executions']),1)
        self.assertNotIn(slot['token'],result.stdout)
        self.run_cli('migrate',ok=False)
        with sqlite3.connect(self.db) as con:
            self.assertEqual(list(con.iterdump()),before)
        self.run_cli('agent','execution-release','--role','backend','--token',slot['token'],'--stopped-evidence','Stopped')
        self.run_cli('upgrade','preflight')
        self.legacy(conflict=True)
        with sqlite3.connect(self.db) as con:
            before = list(con.iterdump())
        payload = json.loads(self.run_cli('upgrade','preflight','--format','json',ok=False).stdout)
        self.assertFalse(payload['migration_rehearsal_ok'])
        self.assertIn('role boundary conflict',payload['migration_error'])
        with sqlite3.connect(self.db) as con:
            self.assertEqual(list(con.iterdump()),before)

    def test_schema18_migration_preserves_declarations_and_history(self):
        self.boundary('backend','backend-one','src/backend')
        job = self.job(path='src/backend/api.py')
        self.run_cli('stop','--all','--reason','Upgrade')
        with sqlite3.connect(self.db) as con:
            con.execute('alter table handoff_notifications drop column dispatch_receipt_id')
            for table in ('dispatch_events', 'dispatch_scopes', 'dispatch_receipts'):
                con.execute('drop table '+table)
            con.execute('drop table handoff_cr_body_grants')
            con.execute('delete from schema_migrations where version>=19')
            before = con.execute('select * from handoff_jobs').fetchall()
        result = json.loads(self.run_cli('upgrade','preflight','--format','json').stdout)
        self.assertEqual(result['pending_migrations'],['19:delegation_safety_contracts','20:durable_dispatch_receipts'])
        self.run_cli('migrate')
        with sqlite3.connect(self.db) as con:
            self.assertEqual(con.execute('select * from handoff_jobs').fetchall(),before)
            self.assertEqual(con.execute('select max(version) from schema_migrations').fetchone()[0],20)
        payload = json.loads(self.run_cli('handoff','show',job,'--format','json').stdout)
        self.assertEqual(payload['write_paths'],['src/backend/api.py'])

    def test_concurrent_first_binding_and_work_capacity(self):
        def first_bind(agent):
            return self.run_raw('agent','session-set','--role','backend','--agent-id',agent,'--thread-id',agent,'--model','test')
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(first_bind,['first-agent','second-agent']))
        self.assertEqual(sum(result.returncode == 0 for result in results),1)
        self.boundary('sm','sm-one')
        cr = self.cr()
        self.run_cli('cr','submit',cr,'--role','planning')
        job = self.job(role='sm')
        commands = [('claim',job,'--role','sm','--claimed-by','sm-one'),
                    ('cr','claim-review',cr,'--role','sm','--claimed-by','sm-one')]
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda args: self.run_raw(*args),commands))
        self.assertEqual(sum(result.returncode == 0 for result in results),1)

    def run_raw(self, *args):
        return subprocess.run([str(CLI),'--db',str(self.db),*args],cwd=self.tmp.name,env=self.env,capture_output=True,text=True)

    def test_project_migration_refuses_active_reservation(self):
        self.boundary()
        slot = self.acquire('mac')
        self.run_cli('stop','--all','--reason','Upgrade')
        args = ['project','migrate','--project-root',self.tmp.name,'--source-db',str(self.db)]
        result = self.run_cli(*args,'--check')
        self.assertIn('active_executions: 1',result.stdout)
        token = next(line.split(': ',1)[1] for line in result.stdout.splitlines() if line.startswith('plan_token: '))
        result = self.run_cli(*args,'--apply','--plan-token',token,ok=False)
        self.assertIn('execution reservations are active',result.stderr)
        self.assertFalse((Path(self.tmp.name)/'.baton'/'baton.sqlite3').exists())
        self.assertNotIn(slot['token'],result.stdout+result.stderr)

    def legacy(self, conflict=False):
        with sqlite3.connect(self.db) as con:
            con.execute('alter table handoff_notifications drop column dispatch_receipt_id')
            for table in ('dispatch_events','dispatch_scopes','dispatch_receipts','handoff_cr_body_grants','role_executions','role_boundaries','handoff_write_paths'):
                con.execute('drop table '+table)
            con.execute('delete from schema_migrations where version>=18')
            for agent in ('backend-one','backend-two') if conflict else ('backend-one',):
                con.execute("insert into agent_sessions(session_id,agent_id,role_id,host,thread_id,model,status,created_at,updated_at) values (?,?, 'backend','codex',?,'test','active','2026','2026')",(agent,agent,agent))

    def test_migration_preserves_unambiguous_identity(self):
        job = self.job()
        self.legacy()
        self.run_cli('migrate')
        self.run_cli('migrate','--check')
        with sqlite3.connect(self.db) as con:
            self.assertEqual(con.execute('select agent_id from role_boundaries where role_id="backend"').fetchone()[0],'backend-one')
            self.assertEqual(con.execute('select count(*) from agent_sessions').fetchone()[0],1)
            self.assertEqual(con.execute('select status from handoff_jobs where job_id=?',(job,)).fetchone()[0],'open')
            self.assertEqual(con.execute('select write_paths from role_boundaries').fetchone()[0],'[]')

    def test_migration_conflict_rolls_back(self):
        self.legacy(conflict=True)
        with sqlite3.connect(self.db) as con:
            before = con.execute('select * from agent_sessions order by session_id').fetchall()
        error = self.run_cli('migrate',ok=False)
        self.assertIn('role boundary conflict',error.stderr)
        with sqlite3.connect(self.db) as con:
            self.assertEqual(con.execute('select max(version) from schema_migrations').fetchone()[0],17)
            self.assertEqual(con.execute('select * from agent_sessions order by session_id').fetchall(),before)
            self.assertFalse(con.execute("select 1 from sqlite_master where name='role_boundaries'").fetchone())


if __name__ == '__main__':
    unittest.main(verbosity=2)
