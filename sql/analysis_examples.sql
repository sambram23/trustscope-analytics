-- PostgreSQL examples; run against the dedicated loaded TrustScope database.
-- All results refer to the fixed synthetic snapshot.

-- 1. Operations KPI: SLA among completed reviews, not among all reports.
SELECT COUNT(*) AS total_reports, COUNT(reviewed_at) AS completed_reviews,
       SUM(open_case) AS backlog, SUM(overdue_open) AS overdue,
       ROUND(100.0 * SUM(within_sla) / NULLIF(COUNT(reviewed_at),0),2) AS sla_percentage
FROM case_facts;

-- 2. Queue bottlenecks by priority and policy.
SELECT priority, policy, COUNT(*) AS report_count,
       SUM(overdue_open) AS overdue_open,
       ROUND(CAST(AVG(queue_hours) AS NUMERIC),2) AS avg_review_hours
FROM case_facts
GROUP BY priority, policy
ORDER BY overdue_open DESC, avg_review_hours DESC;

-- 3. Audit agreement and appeal reversal use different denominators.
SELECT language, COUNT(audit_decision) AS audited,
       ROUND(100.0 * SUM(audit_agreement) / NULLIF(COUNT(audit_decision),0),2) AS agreement_pct,
       SUM(CASE WHEN appeal_outcome IN ('Upheld','Reversed') THEN 1 ELSE 0 END) AS resolved_appeals,
       ROUND(100.0 * SUM(reversed) / NULLIF(SUM(CASE WHEN appeal_outcome IN ('Upheld','Reversed') THEN 1 ELSE 0 END),0),2) AS reversal_pct
FROM case_facts
GROUP BY language
HAVING COUNT(audit_decision) >= 30
ORDER BY audited DESC;

-- 4. Volume anomaly signals with CTEs and window functions.
WITH daily AS (
    SELECT report_day, policy, COUNT(*) AS reports
    FROM cases GROUP BY report_day, policy
), baseline AS (
    SELECT *, AVG(reports) OVER (
        PARTITION BY policy ORDER BY report_day
        ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING) AS previous_mean,
        COUNT(*) OVER (
        PARTITION BY policy ORDER BY report_day
        ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING) AS history
    FROM daily
)
SELECT report_day, policy, reports, ROUND(previous_mean,1) AS previous_mean,
       ROUND(100.0*(reports-previous_mean)/NULLIF(previous_mean,0),1) AS increase_pct
FROM baseline
WHERE history=7 AND reports>=15 AND reports>=1.5*previous_mean
ORDER BY increase_pct DESC;

-- 5. Operational triage: oldest overdue cases, no automated enforcement.
SELECT case_id, policy, language, priority, sla_hours, age_hours
FROM case_facts
WHERE overdue_open=1
ORDER BY age_hours DESC;
