-- Optional, local only. Use a dedicated, approved direct PostgreSQL session.
-- Inspect one database. No raw statements, parameters, user names or addresses.
-- Do not share output as-is. This is a bounded sample of waiters, not a lock history.
BEGIN TRANSACTION READ ONLY;
SET LOCAL search_path = pg_catalog;
SET LOCAL statement_timeout = '2s';
SET LOCAL lock_timeout = '250ms';
WITH waiters AS MATERIALIZED (
    SELECT pid, backend_start, xact_start, wait_event
    FROM pg_catalog.pg_stat_activity
    WHERE datname = current_database()
      AND backend_type = 'client backend'
      AND wait_event_type = 'Lock'
      AND pid <> pg_backend_pid()
    ORDER BY xact_start NULLS LAST, pid
    LIMIT 20
), visibility AS (
    SELECT pg_has_role(current_user, 'pg_read_all_stats', 'USAGE') AS has_all_stats_role,
           current_setting('track_activities') AS observer_tracking
)
SELECT statement_timestamp() AS statement_started_at,
       v.has_all_stats_role, v.observer_tracking,
       w.pid AS waiter_pid, w.backend_start AS waiter_backend_start,
       w.xact_start AS waiter_xact_start, w.wait_event AS waiter_event,
       b.blocker_pid, a.backend_start AS blocker_backend_start,
       a.xact_start AS blocker_xact_start, a.state AS blocker_state,
       a.wait_event_type AS blocker_wait_type
FROM visibility AS v
LEFT JOIN waiters AS w ON true
LEFT JOIN LATERAL unnest(CASE WHEN w.pid IS NOT NULL
    THEN pg_blocking_pids(w.pid) END) AS b(blocker_pid) ON true
LEFT JOIN pg_stat_activity AS a ON a.pid = b.blocker_pid AND a.datname = current_database()
ORDER BY w.xact_start NULLS LAST, w.pid, b.blocker_pid;
ROLLBACK;
