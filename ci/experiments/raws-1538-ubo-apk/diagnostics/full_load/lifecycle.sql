-- Read only one capture at a time. Replace the example nonce with that file's
-- exact emitted nonce. Results contain only constant labels/numeric values.
-- Release only these extracted rows, not the full system trace.
WITH
  boundaries AS (
    SELECT ts FROM android_logs
    WHERE tag='SandiumFullLoad' AND msg='QQFull-EXACT-NONCE-launch'
  ),
  launch AS (SELECT min(ts) AS ts FROM boundaries HAVING count(*)=1),
  owners AS (
    SELECT p.upid,p.pid
    FROM process p, launch l
    WHERE p.name IN ('io.github.sandeepbimt.raws','com.brave.browser')
      AND coalesce(p.start_ts,0) <= l.ts+8000000000
      AND coalesce(p.end_ts,9223372036854775807) > l.ts
  ),
  spans AS (
    SELECT s.ts,s.dur,s.name, t.name AS source,o.pid
    FROM slice s JOIN thread_track tt ON tt.id=s.track_id
    JOIN thread t ON t.utid=tt.utid JOIN owners o ON o.upid=t.upid
    WHERE s.name GLOB 'SandiumPage.*' OR s.name GLOB 'SandiumInit.*'
    UNION ALL
    SELECT s.ts,s.dur,s.name,'process async ATrace',o.pid
    FROM slice s JOIN process_track pt ON pt.id=s.track_id
    JOIN owners o ON o.upid=pt.upid
    WHERE s.name GLOB 'SandiumUbo.Storage*'
  )
SELECT spans.name,
       spans.source, spans.pid,
       round((spans.ts-launch.ts)/1e6,3) AS relative_to_android_launch_ms,
       CASE WHEN spans.dur>=0 THEN round(spans.dur/1e6,3) END AS duration_ms
FROM spans,launch
WHERE spans.ts BETWEEN launch.ts AND launch.ts+7500000000
ORDER BY spans.ts;
-- Never use zero for missing trace instrumentation. If primary-frame events
-- contain more than one navigation, report ambiguity; markers carry no URLs.
-- Read ftrace/surfaceflinger/renderer separately and verify per-process/frame
-- identity. Page JS and host-server clocks do not share this OS log timestamp.
