CREATE VIEW IF NOT EXISTS case_facts AS
SELECT c.*, r.reviewed_at, r.queue_hours, r.decision, r.reviewer_team,
       a.audit_decision, a.audit_day, p.outcome AS appeal_outcome,
       p.filed_at, p.resolved_at,
       CASE WHEN r.case_id IS NULL THEN 1 ELSE 0 END AS open_case,
       CASE WHEN r.case_id IS NULL AND c.age_hours > c.sla_hours THEN 1 ELSE 0 END AS overdue_open,
       CASE WHEN r.case_id IS NOT NULL AND r.queue_hours <= c.sla_hours THEN 1 ELSE 0 END AS within_sla,
       CASE WHEN r.case_id IS NOT NULL AND r.decision <> 'No action' THEN 1 ELSE 0 END AS action_taken,
       CASE WHEN a.case_id IS NOT NULL AND a.audit_decision = r.decision THEN 1 ELSE 0 END AS audit_agreement,
       CASE WHEN a.case_id IS NOT NULL AND a.audit_decision = 'No action' AND r.decision <> 'No action' THEN 1 ELSE 0 END AS over_action,
       CASE WHEN a.case_id IS NOT NULL AND a.audit_decision <> 'No action' AND r.decision = 'No action' THEN 1 ELSE 0 END AS missed_action,
       CASE WHEN p.outcome = 'Reversed' THEN 1 ELSE 0 END AS reversed
FROM cases c
LEFT JOIN reviews r ON c.case_id=r.case_id
LEFT JOIN audits a ON c.case_id=a.case_id
LEFT JOIN appeals p ON c.case_id=p.case_id;
