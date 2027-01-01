"""Reproducible, text-free simulated Trust & Safety event exports."""
import csv
import math
import random
from datetime import datetime, timedelta
from pathlib import Path

AS_OF = datetime(2026, 12, 31)
START = AS_OF - timedelta(days=90)
POLICIES = ['Spam & scams','Harassment','Hate & discrimination','Privacy',
            'Child safety','Misleading information']
LANGUAGES = ['English','Hindi','Spanish','Arabic','Portuguese','Other']
DECISIONS = ['Remove','Restrict','No action']
ROOT = Path(__file__).resolve().parent
FIELDS = ['case_id','reported_at','policy','language','content_type','report_source',
          'priority','reviewed_at','decision','reviewer_team','audit_decision',
          'audit_day','appeal_filed_at','appeal_resolved_at','appeal_outcome']

def stamp(d):
    return d.isoformat(sep=' ', timespec='seconds') if d else ''

def generate(path, n=15000, seed=42, inject_errors=True):
    rng = random.Random(seed)
    rows = []
    for i in range(1, n+1):
        day = rng.randrange(90)
        reported = START+timedelta(days=day, minutes=rng.randrange(1440))
        # A simulated spam surge on days 69–76, not a real-world trend.
        policy = rng.choices(POLICIES, weights=[52,18,9,8,3,10] if 69<=day<=76
                             else [29,24,12,12,5,18])[0]
        language = rng.choices(LANGUAGES,[46,19,13,8,8,6])[0]
        priority = ('Critical' if policy=='Child safety' or rng.random()<.04 else
                    'High' if policy in ('Privacy','Hate & discrimination') or rng.random()<.25
                    else 'Standard')
        baseline = {'Critical':1.8,'High':10,'Standard':25}[priority]
        queue = round(min(240,rng.lognormvariate(math.log(baseline),.75)) *
                      (1.65 if 69<=day<=76 else 1) * (1.25 if language=='Other' else 1),2)
        reviewed = reported+timedelta(hours=queue)
        truth = rng.choices(DECISIONS, [44,18,38])[0]
        decision = truth if rng.random()<.9 else rng.choice([x for x in DECISIONS if x!=truth])
        team = rng.choice(['Team A','Team B','Team C','Team D'])
        if reviewed>AS_OF:
            reviewed = None
        audit_day = reviewed+timedelta(hours=rng.uniform(1,72)) if reviewed and rng.random()<.22 else None
        if audit_day and audit_day>AS_OF: audit_day=None
        filed = reviewed+timedelta(hours=rng.uniform(1,72)) if reviewed and decision!='No action' and rng.random()<.22 else None
        if filed and filed>AS_OF: filed=None
        resolved = filed+timedelta(hours=rng.uniform(2,144)) if filed else None
        if resolved and resolved>AS_OF: resolved=None
        outcome = ('Reversed' if decision!=truth else 'Upheld') if resolved else ('Pending' if filed else '')
        rows.append(dict(case_id=i,reported_at=stamp(reported),policy=policy,language=language,
                         content_type=rng.choice(['Video','Comment','Live chat']),
                         report_source=rng.choice(['User report','Automated flag','Trusted flagger']),
                         priority=priority,reviewed_at=stamp(reviewed),
                         decision=decision if reviewed else '', reviewer_team=team if reviewed else '',
                         audit_decision=truth if audit_day else '', audit_day=audit_day.date().isoformat() if audit_day else '',
                         appeal_filed_at=stamp(filed),appeal_resolved_at=stamp(resolved),appeal_outcome=outcome))
    if inject_errors and rows:
        rows.append(dict(rows[0]))  # duplicate event export
        bad = dict(rows[0], case_id=n+1, reported_at='not-a-date')
        rows.append(bad)
        if n>1: rows[1]['language'] = '  '+rows[1]['language'].lower()+'  '
    path = Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=FIELDS); w.writeheader(); w.writerows(rows)
    return len(rows)

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(); p.add_argument('--rows',type=int,default=15000)
    p.add_argument('--seed',type=int,default=42); p.add_argument('--output',type=Path,default=ROOT/'data/raw_cases.csv')
    a=p.parse_args()
    if a.rows<2: p.error('--rows must be at least two')
    print(f"Generated {generate(a.output,a.rows,a.seed):,} raw synthetic records to {a.output}")
