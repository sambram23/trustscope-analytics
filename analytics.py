"""Parameterized analytical SQL; all dashboard metrics calculated in database."""
from db import execute
from decimal import Decimal
import pandas as pd
from generate import START, AS_OF

def query(con, sql, params=()):
    cur=execute(con,sql,params)
    try:
        rows = [[float(v) if isinstance(v, Decimal) else v for v in row] for row in cur.fetchall()]
        return pd.DataFrame(rows,columns=[d[0] for d in cur.description])
    finally: cur.close()

def cohort(start=START.date(), end=(AS_OF.date()), policy=None, language=None, priority=None):
    clauses=['report_day >= ?', 'report_day <= ?']; params=[str(start),str(end)]
    for field,values in [('policy',policy),('language',language),('priority',priority)]:
        if values:
            clauses.append(field+' IN ('+','.join('?' for _ in values)+')'); params.extend(values)
    return ' WHERE '+' AND '.join(clauses),params

# Ratios are computed from denominator-specific counts; NULL means no eligible population.
KPI = """
COUNT(*) AS reports, COUNT(reviewed_at) AS reviewed, COALESCE(SUM(open_case),0) AS backlog,
COALESCE(SUM(overdue_open),0) AS overdue, COALESCE(SUM(action_taken),0) AS actions,
AVG(queue_hours) AS mean_review_hours,
100.0*SUM(within_sla)/NULLIF(COUNT(reviewed_at),0) AS sla_pct,
COUNT(audit_decision) AS audited,
100.0*SUM(audit_agreement)/NULLIF(COUNT(audit_decision),0) AS agreement_pct,
SUM(over_action) AS over_actions, SUM(missed_action) AS missed_actions,
SUM(CASE WHEN audit_decision='No action' THEN 1 ELSE 0 END) AS audit_no_action,
SUM(CASE WHEN audit_decision<>'No action' THEN 1 ELSE 0 END) AS audit_action,
COUNT(appeal_outcome) AS appeals,
SUM(CASE WHEN appeal_outcome IN ('Upheld','Reversed') THEN 1 ELSE 0 END) AS resolved_appeals,
100.0*SUM(reversed)/NULLIF(SUM(CASE WHEN appeal_outcome IN ('Upheld','Reversed') THEN 1 ELSE 0 END),0) AS reversal_pct
"""
def summary(con,where,params):
    return query(con,'SELECT '+KPI+' FROM case_facts'+where,params).iloc[0]

def by_group(con,group,where,params):
    if group not in ['policy','language','priority','reviewer_team','content_type','report_source']:
        raise ValueError('unsupported grouping')
    return query(con,f'SELECT {group}, {KPI} FROM case_facts'+where+f' GROUP BY {group} ORDER BY reports DESC',params)

def trends(con,where,params):
    return query(con,"SELECT report_day, COUNT(*) reports, SUM(open_case) open_at_snapshot, SUM(action_taken) actions, "
                 "COUNT(reviewed_at) reviewed, AVG(queue_hours) mean_review_hours, "
                 "100.0*SUM(within_sla)/NULLIF(COUNT(reviewed_at),0) sla_pct "
                 "FROM case_facts"+where+" GROUP BY report_day ORDER BY report_day",params)

def policy_signals(con,where,params):
    # Rolling prior seven observed days per policy; no inference of causality.
    return query(con,"""WITH daily AS (
    SELECT report_day, policy, COUNT(*) reports FROM case_facts"""+where+"""
    GROUP BY report_day, policy), prior AS (
    SELECT *, AVG(reports) OVER(PARTITION BY policy ORDER BY report_day ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING) baseline,
    COUNT(*) OVER(PARTITION BY policy ORDER BY report_day ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING) history
    FROM daily)
    SELECT *, ROUND(CAST(100.0*(reports-baseline)/NULLIF(baseline,0) AS NUMERIC),1) AS change_pct FROM prior
    WHERE history=7 AND reports>=15 AND reports>=1.5*baseline
    ORDER BY change_pct DESC, report_day DESC LIMIT 20""",params)

def cases(con,where,params,overdue_only=False):
    return query(con,'''SELECT case_id, report_day, policy, language, priority, report_source, sla_hours,
       ROUND(CAST(age_hours AS NUMERIC),1) age_hours,
       ROUND(CAST(queue_hours AS NUMERIC),1) queue_hours,
       COALESCE(decision,'Open') decision, audit_decision, appeal_outcome, overdue_open
       FROM case_facts'''+where+(' AND overdue_open=1' if overdue_only else '')+
       ' ORDER BY overdue_open DESC, age_hours DESC, case_id LIMIT 1000',params)
