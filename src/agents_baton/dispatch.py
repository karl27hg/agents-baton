"""Durable local dispatch bookkeeping. Never sends messages or approves evidence."""
import json
import uuid


def migration(con):
    for sql in (
        """create table if not exists dispatch_scopes (
            job_id text not null references handoff_jobs(job_id), attempt integer not null,
            sender_role text not null references roles(role_id), sender_agent text not null,
            recipient_agent text not null, recipient_session_id text not null references agent_sessions(session_id),
            thread_id text not null, host_id text not null check(host_id='local'),
            generation integer not null, enabled integer not null check(enabled in (0,1)),
            approval_ref text not null, updated_at text not null, primary key(job_id,attempt)
        )""",
        """create table if not exists dispatch_receipts (
            receipt_id text primary key, job_id text not null references handoff_jobs(job_id),
            attempt integer not null, sender_role text not null references roles(role_id),
            sender_agent text not null, sender_session_id text not null references agent_sessions(session_id),
            target_role text not null references roles(role_id), recipient_agent text not null,
            recipient_session_id text not null references agent_sessions(session_id),
            thread_id text not null, host_id text not null check(host_id='local'), generation integer not null,
            state text not null check(state in ('prepared','sending','host_accepted','rejected','unknown')),
            approval_ref text not null, message_ref text not null default '', reason text not null default '',
            notification_id integer references handoff_notifications(id), created_at text not null, updated_at text not null,
            unique(job_id,attempt)
        )""",
        """create table if not exists dispatch_events (
            id integer primary key, receipt_id text references dispatch_receipts(receipt_id),
            job_id text not null references handoff_jobs(job_id), attempt integer not null,
            event_type text not null, actor_role text not null, actor_id text not null,
            detail text not null, created_at text not null
        )""",
    ):
        con.execute(sql)
    columns = {row['name'] for row in con.execute('pragma table_info(handoff_notifications)')}
    if 'dispatch_receipt_id' not in columns:
        con.execute('alter table handoff_notifications add column dispatch_receipt_id text references dispatch_receipts(receipt_id)')
    required = {
        'dispatch_scopes': {'job_id','attempt','sender_role','sender_agent','recipient_agent','recipient_session_id','thread_id','host_id','generation','enabled','approval_ref','updated_at'},
        'dispatch_receipts': {'receipt_id','job_id','attempt','sender_role','sender_agent','sender_session_id','target_role','recipient_agent','recipient_session_id','thread_id','host_id','generation','state','approval_ref','message_ref','reason','notification_id','created_at','updated_at'},
        'dispatch_events': {'id','receipt_id','job_id','attempt','event_type','actor_role','actor_id','detail','created_at'},
    }
    for table, names in required.items():
        columns = con.execute('select name,pk from pragma_table_info(?)', (table,)).fetchall()
        actual = {row['name'] for row in columns}
        expected_pk = {'dispatch_scopes': {'job_id': 1, 'attempt': 2},
                       'dispatch_receipts': {'receipt_id': 1}, 'dispatch_events': {'id': 1}}[table]
        if not names <= actual or {row['name']: row['pk'] for row in columns if row['pk']} != expected_pk:
            raise ValueError(f'incompatible existing {table}; migration refused without replacing data')
    for table in ('dispatch_scopes', 'dispatch_receipts'):
        indexes = con.execute('select name from pragma_index_list(?) where "unique"=1', (table,)).fetchall()
        if not any([row['name'] for row in con.execute('select name from pragma_index_info(?) order by seqno', (index['name'],))]
                   == ['job_id', 'attempt'] for index in indexes):
            raise ValueError(f'{table} lacks required unique job/attempt constraint')
    con.execute('create index if not exists idx_dispatch_recipient_capacity on dispatch_receipts(recipient_agent,state,job_id,attempt)')
    con.execute('create index if not exists idx_dispatch_unresolved on dispatch_receipts(state,sender_role,target_role)')


def audit(con, job_id, attempt, kind, role, agent, detail, stamp, receipt_id=None):
    con.execute("""insert into dispatch_events
        (receipt_id,job_id,attempt,event_type,actor_role,actor_id,detail,created_at)
        values (?,?,?,?,?,?,?,?)""", (receipt_id, job_id, attempt, kind, role, agent, json.dumps(detail), stamp))


def receipt_for_job(con, job_id, attempt):
    return con.execute('select * from dispatch_receipts where job_id=? and attempt=?', (job_id, attempt)).fetchone()


def unresolved_rows(con):
    if not con.execute("select 1 from sqlite_master where type='table' and name='dispatch_receipts'").fetchone():
        return []
    columns = {row['name'] for row in con.execute("select name from pragma_table_info('dispatch_receipts')")}
    if not {'receipt_id','job_id','state','sender_role','target_role','created_at'} <= columns:
        # Old DBs can have unrelated name collisions; migration rehearsal must report/refuse them.
        has_history = con.execute("select 1 from sqlite_master where type='table' and name='schema_migrations'").fetchone()
        version = con.execute('select coalesce(max(version),0) from schema_migrations').fetchone()[0] if has_history else 0
        if version < 20:
            return []
        raise ValueError('invalid dispatch receipt schema; refusing unresolved-state inspection')
    return con.execute("select receipt_id,job_id,state,sender_role,target_role from dispatch_receipts where state in ('prepared','sending','unknown') order by created_at,receipt_id").fetchall()


def require_role_drained(con, role):
    if any(role in (row['sender_role'], row['target_role']) for row in unresolved_rows(con)):
        raise SystemExit('ERROR: reconcile unresolved dispatch receipts before changing or releasing this role execution')


def reserved_job_for_agent(con, agent, exclude=""):
    row = con.execute("""select r.job_id from dispatch_receipts r
        join handoff_jobs j on j.job_id=r.job_id and j.attempt=r.attempt
        where r.recipient_agent=? and r.job_id!=? and
          (r.state in ('prepared','sending','unknown') or
           (r.state='host_accepted' and j.status='open' and j.claimed_by is null))
        order by r.created_at,r.receipt_id limit 1""", (agent, exclude)).fetchone()
    return row['job_id'] if row else ''


def reject_legacy_mutation(con, job_id, attempt):
    if receipt_for_job(con, job_id, attempt):
        raise SystemExit('ERROR: dispatch owns this handoff attempt; use dispatch record/status, not notify record/retry')


def safe_metadata(con, *values):
    tokens = [row['token'] for row in con.execute('select token from role_executions where token is not null')]
    if any(token in value for token in tokens for value in values):
        raise SystemExit('ERROR: execution tokens cannot be stored in dispatch metadata')


def configure(con, job, role, agent, recipient, generation, approval_ref, stamp):
    if receipt_for_job(con, job['job_id'], job['attempt']):
        raise SystemExit('ERROR: receipt already exists; dispatch scope cannot be replaced for this attempt')
    safe_metadata(con, approval_ref)
    con.execute("""insert into dispatch_scopes
        (job_id,attempt,sender_role,sender_agent,recipient_agent,recipient_session_id,thread_id,
         host_id,generation,enabled,approval_ref,updated_at) values (?,?,?,?,?,?,?,'local',?,1,?,?)
        on conflict(job_id,attempt) do update set sender_role=excluded.sender_role,sender_agent=excluded.sender_agent,
        recipient_agent=excluded.recipient_agent,recipient_session_id=excluded.recipient_session_id,
        thread_id=excluded.thread_id,generation=excluded.generation,enabled=1,
        approval_ref=excluded.approval_ref,updated_at=excluded.updated_at""",
        (job['job_id'], job['attempt'], role, agent, recipient['agent_id'], recipient['session_id'],
         recipient['thread_id'], generation, approval_ref, stamp))
    audit(con, job['job_id'], job['attempt'], 'configured', role, agent,
          {'recipient_agent': recipient['agent_id'], 'generation': generation, 'approval_ref': approval_ref}, stamp)


def disable(con, job, role, agent, reason, stamp):
    safe_metadata(con, reason)
    changed = con.execute('update dispatch_scopes set enabled=0,updated_at=? where job_id=? and attempt=?',
                          (stamp, job['job_id'], job['attempt'])).rowcount
    if not changed:
        raise SystemExit('ERROR: no dispatch scope for this attempt')
    audit(con, job['job_id'], job['attempt'], 'disabled', role, agent, {'reason': reason}, stamp)


def prepare(con, job, scope, sender, approval_ref, stamp):
    safe_metadata(con, approval_ref)
    receipt_id = str(uuid.uuid4())
    con.execute("""insert into dispatch_receipts
        (receipt_id,job_id,attempt,sender_role,sender_agent,sender_session_id,target_role,recipient_agent,
         recipient_session_id,thread_id,host_id,generation,state,approval_ref,created_at,updated_at)
        values (?,?,?,?,?,?,?,?,?,?,'local',?,'prepared',?,?,?)""",
        (receipt_id, job['job_id'], job['attempt'], scope['sender_role'], scope['sender_agent'], sender['session_id'],
         job['target_role'], scope['recipient_agent'], scope['recipient_session_id'], scope['thread_id'],
         scope['generation'], approval_ref, stamp, stamp))
    audit(con, job['job_id'], job['attempt'], 'prepared', scope['sender_role'], scope['sender_agent'],
          {'approval_ref': approval_ref}, stamp, receipt_id)
    return con.execute('select * from dispatch_receipts where receipt_id=?', (receipt_id,)).fetchone()


def begin(con, receipt, approval_ref, stamp):
    safe_metadata(con, approval_ref)
    if receipt['state'] != 'prepared':
        raise SystemExit('ERROR: dispatch begin requires prepared state; never resend an uncertain dispatch')
    changed = con.execute("update dispatch_receipts set state='sending',approval_ref=?,updated_at=? where receipt_id=? and state='prepared'",
                          (approval_ref, stamp, receipt['receipt_id'])).rowcount
    if changed != 1:
        raise SystemExit('ERROR: dispatch begin lost a concurrent state transition')
    audit(con, receipt['job_id'], receipt['attempt'], 'sending', receipt['sender_role'], receipt['sender_agent'],
          {'approval_ref': approval_ref}, stamp, receipt['receipt_id'])


def record(con, receipt, state, reference, reason, reconcile, stamp):
    safe_metadata(con, reference, reason)
    if receipt['state'] == state:
        if (receipt['message_ref'], receipt['reason']) != (reference, reason):
            raise SystemExit('ERROR: conflicting repeated dispatch result')
        return False
    allowed = receipt['state'] == 'sending' or (receipt['state'] == 'prepared' and state == 'rejected')
    allowed = allowed or (receipt['state'] == 'unknown' and reconcile and reason and state != 'unknown')
    if not allowed:
        raise SystemExit('ERROR: final result cannot be overwritten; unknown requires explicit reconciliation and reason')
    if state == 'host_accepted' and not reference:
        raise SystemExit('ERROR: host_accepted requires --message-ref')
    if state != 'host_accepted' and not reason:
        raise SystemExit('ERROR: rejected/unknown requires --reason')
    con.execute('update dispatch_receipts set state=?,message_ref=?,reason=?,updated_at=? where receipt_id=?',
                (state, reference, reason, stamp, receipt['receipt_id']))
    audit(con, receipt['job_id'], receipt['attempt'], 'reconciled' if reconcile else 'recorded',
          receipt['sender_role'], receipt['sender_agent'], {'state': state, 'message_ref': reference, 'reason': reason},
          stamp, receipt['receipt_id'])
    return True


def project_notification(con, receipt, stamp):
    sender = con.execute('select * from agent_sessions where session_id=?', (receipt['sender_session_id'],)).fetchone()
    recipient = con.execute('select * from agent_sessions where session_id=?', (receipt['recipient_session_id'],)).fetchone()
    if con.execute("select 1 from handoff_notifications where job_id=? and attempt=? and delivery_status='sent'",
                   (receipt['job_id'], receipt['attempt'])).fetchone():
        raise SystemExit('ERROR: conflicting successful legacy notification; reconcile delivery records before proceeding')
    attempt = con.execute('select coalesce(max(delivery_attempt),0)+1 from handoff_notifications where job_id=? and attempt=?',
                          (receipt['job_id'], receipt['attempt'])).fetchone()[0]
    cursor = con.execute("""insert into handoff_notifications
        (job_id,sender_session_id,recipient_session_id,sender_agent_id,sender_model,recipient_agent_id,
         recipient_thread_id,recipient_model,transport,delivery_status,message_ref,detail,created_at,
         attempt,delivery_attempt,dispatch_receipt_id)
        values (?,?,?,?,?,?,?,?,?,'sent',?,?,?,?,?,?)""",
        (receipt['job_id'], sender['session_id'], recipient['session_id'], receipt['sender_agent'], sender['model'],
         receipt['recipient_agent'], receipt['thread_id'], recipient['model'], recipient['host'], receipt['message_ref'],
         receipt['reason'], stamp, receipt['attempt'], attempt, receipt['receipt_id']))
    con.execute('update dispatch_receipts set notification_id=? where receipt_id=?', (cursor.lastrowid, receipt['receipt_id']))


def status(con, receipt, authority_db):
    job = con.execute('select * from handoff_jobs where job_id=?', (receipt['job_id'],)).fetchone()
    reported = bool(job and job['attempt'] == receipt['attempt'] and job['claimed_by'] == receipt['recipient_agent']
                    and job['status'] == 'finished' and (job['closure_evidence'] or '').strip())
    events = [dict(row) for row in con.execute('select event_type,actor_role,actor_id,detail,created_at from dispatch_events where receipt_id=? order by id',
                                               (receipt['receipt_id'],))]
    return {**dict(receipt), 'authority_db': authority_db, 'requires_host_authorization': True,
            'workflow_state': job['status'] if job else 'missing', 'completion_reported': reported,
            'evidence_accepted': False, 'needs_reconciliation': receipt['state'] in {'prepared', 'sending', 'unknown'},
            'events': events}


def envelope(receipt, authority_db):
    return {'protocol_version': 1, 'receipt_id': receipt['receipt_id'], 'authority_db': authority_db,
            'job_id': receipt['job_id'], 'attempt': receipt['attempt'], 'role': receipt['target_role'],
            'agent_id': receipt['recipient_agent'], 'thread_id': receipt['thread_id'], 'host_id': receipt['host_id'],
            'generation': receipt['generation'], 'requires_host_authorization': True, 'action': 'wake_hint_not_claim'}
