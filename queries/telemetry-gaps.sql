-- Timing aggregates only. Run against TraceLab v0.0.2 syfi_coding_trace.duckdb.
-- TraceLab (SyFI Lab, University of Washington), https://tracelab.cs.washington.edu/
-- CC BY 4.0 https://creativecommons.org/licenses/by/4.0/
-- Hermes Labs grouped positive gaps into five bins. No session identifiers are returned.
--
-- Download syfi_coding_trace.duckdb from https://github.com/uw-syfi/TraceLab/releases/tag/v0.0.2
-- SHA-256 a7bab286bc640844560850965ccf47975cf66407154132abaab90f27ec9be744
-- From this repository's root, with DuckDB installed and the verified file in that directory:
--   duckdb -readonly syfi_coding_trace.duckdb < queries/telemetry-gaps.sql
-- Bin 0 is the total. Bins 1-5 are (0,5], (5,15], (15,30], (30,60], (60,infinity) minutes.
-- A session may occur in several bins. Do not add the session counts.
-- Use the median from bin 0. Each tested cap is above that median.
--
-- Follow TraceLab's round order, https://github.com/uw-syfi/TraceLab/blob/5c6550b0d08beff983e9159fe2575e7a2334c8c1/artifacts/session/session_timing_distribution/analyze.py#L149-L158
-- For the chronological control, replace the window ordering with
-- ORDER BY e.timestamp, r.round_pk, e.event_index and rerun the query.
-- Within each round use timestamp order,
-- breaking ties by the original event position. Null timestamps are excluded.
SELECT count(*) AS rounds, count(DISTINCT session_id) AS sessions FROM rounds;

WITH events AS (
    SELECT r.session_id, e.event_type,
           epoch_us(e.timestamp) - lag(epoch_us(e.timestamp)) OVER (
               PARTITION BY r.session_id
               ORDER BY r.round_pk, e.timestamp, e.event_index
           ) AS gap_us
    FROM rounds AS r JOIN timing_events AS e USING (round_pk)
    WHERE r.session_id IS NOT NULL AND r.session_id <> ''
      AND e.timestamp IS NOT NULL
), flow AS (
    SELECT count(*) AS user_messages,
           countif(gap_us IS NULL) AS missing_previous,
           countif(gap_us = 0) AS zero_gap,
           countif(gap_us < 0) AS negative_gap
    FROM events WHERE event_type = 'user_message'
), waits AS (
    -- Filter after lag so the preceding event can be of any type.
    SELECT session_id, gap_us,
           CASE WHEN gap_us <= 300000000  THEN 1
                WHEN gap_us <= 900000000  THEN 2
                WHEN gap_us <= 1800000000 THEN 3
                WHEN gap_us <= 3600000000 THEN 4
                ELSE 5 END AS bin
    FROM events
    WHERE event_type = 'user_message' AND gap_us > 0
), bins AS (
    SELECT coalesce(bin, 0) AS bin, count(*) AS gaps, sum(gap_us) AS total_us,
           median(gap_us) AS median_us, count(DISTINCT session_id) AS sessions,
           quantile_disc(gap_us, 0.90) AS p90_us,
           sum(least(gap_us, 3600000000)) AS hour_cap_us
    FROM waits
    GROUP BY GROUPING SETS ((), (bin))
)
SELECT * FROM bins CROSS JOIN flow ORDER BY bin;
