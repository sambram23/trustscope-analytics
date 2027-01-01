"""Read a CSV export, normalize/validate records, and transactionally load SQL."""
import argparse
import json
from datetime import datetime, timedelta
from pathlib import Path
import pandas as pd
from db import connect, initialize, execute, bulk_insert, ROOT
from generate import AS_OF, START, POLICIES, LANGUAGES, DECISIONS, FIELDS

SLA={'Critical':4,'High':24,'Standard':48}
SCHEMA={
    'cases':['case_id','reported_at','report_day','policy','language','content_type','report_source','priority','sla_hours','age_hours'],
    'reviews':['case_id','reviewed_at','queue_hours','decision','reviewer_team'],
    'audits':['case_id','audit_decision','audit_day'],
    'appeals':['case_id','filed_at','resolved_at','outcome']
}

def parse(value, required=False):
    if not value:
        if required: raise ValueError('missing timestamp')
        return None
    d=datetime.fromisoformat(value)
    if d.tzinfo is not None: raise ValueError('expected UTC timestamp without offset')
    return d

def ts(d):
    return d.isoformat(sep=' ',timespec='seconds') if d else None

def transform(path):
    frame=pd.read_csv(path,dtype=str,keep_default_na=False)
    if not set(FIELDS).issubset(frame.columns): raise ValueError('missing required columns')
    for col in FIELDS: frame[col]=frame[col].str.strip()
    canonical={x.casefold():x for x in LANGUAGES}
    frame['language']=frame['language'].map(lambda v:canonical.get(v.casefold(),v))
    tables={k:[] for k in SCHEMA}
    rejected=[]; seen=set()
    for row in frame[FIELDS].to_dict('records'):
        try:
            cid=int(row['case_id'])
            if cid<=0: raise ValueError('invalid case ID')
            if cid in seen: raise ValueError('duplicate case ID')
            reported=parse(row['reported_at'],True)
            reviewed=parse(row['reviewed_at']); filed=parse(row['appeal_filed_at']); resolved=parse(row['appeal_resolved_at'])
            if not START<=reported<=AS_OF: raise ValueError('outside reporting window')
            if row['policy'] not in POLICIES or row['language'] not in LANGUAGES or row['priority'] not in SLA:
                raise ValueError('invalid category')
            if row['content_type'] not in ['Video','Comment','Live chat'] or row['report_source'] not in ['User report','Automated flag','Trusted flagger']:
                raise ValueError('invalid content type or report source')
            if reviewed and not reported<=reviewed<=AS_OF: raise ValueError('invalid review time')
            if reviewed and (row['decision'] not in DECISIONS or row['reviewer_team'] not in ['Team A','Team B','Team C','Team D']): raise ValueError('invalid review')
            if not reviewed and any(row[k] for k in ['decision','reviewer_team','audit_decision','audit_day','appeal_filed_at','appeal_resolved_at','appeal_outcome']):
                raise ValueError('review required')
            if bool(row['audit_decision'])!=bool(row['audit_day']): raise ValueError('incomplete audit')
            if row['audit_day']:
                ad=datetime.fromisoformat(row['audit_day']).date()
                if not reviewed.date()<=ad<=AS_OF.date() or row['audit_decision'] not in DECISIONS: raise ValueError('invalid audit')
            if filed and (not reviewed<=filed<=AS_OF or row['decision']=='No action'): raise ValueError('invalid appeal')
            if resolved and (not filed or not filed<=resolved<=AS_OF): raise ValueError('invalid appeal resolution')
            if (filed and row['appeal_outcome'] not in (['Upheld','Reversed'] if resolved else ['Pending'])) or (not filed and row['appeal_outcome']):
                raise ValueError('invalid appeal status')
            tables['cases'].append((cid,ts(reported),reported.date().isoformat(),row['policy'],row['language'],row['content_type'],row['report_source'],row['priority'],SLA[row['priority']],round((AS_OF-reported).total_seconds()/3600,4)))
            if reviewed: tables['reviews'].append((cid,ts(reviewed),round((reviewed-reported).total_seconds()/3600,4),row['decision'],row['reviewer_team']))
            if row['audit_day']: tables['audits'].append((cid,row['audit_decision'],row['audit_day']))
            if filed: tables['appeals'].append((cid,ts(filed),ts(resolved),row['appeal_outcome']))
            seen.add(cid)
        except (ValueError,TypeError,AttributeError) as exc:
            rejected.append({'case_id':row['case_id'],'reason':str(exc)})
    report={'dataset':'Synthetic demonstration only','as_of_utc':ts(AS_OF),'input_records':len(frame),
            'accepted':len(tables['cases']),'rejected':len(rejected),'table_counts':{k:len(v) for k,v in tables.items()},'rejections':rejected}
    return tables,report

def load(path, url=None, report_path=ROOT/'reports/etl_report.json'):
    tables,report=transform(path)
    if not tables['cases']: raise ValueError('no valid records; database unchanged')
    con=connect(url)
    try:
        initialize(con)
        # Full snapshot replacement, dedicated demonstration database only.
        for table in reversed(list(SCHEMA)): execute(con,f'DELETE FROM {table}')
        for table,cols in SCHEMA.items(): bulk_insert(con,table,cols,tables[table])
        con.commit()
    except Exception: con.rollback(); raise
    finally: con.close()
    if report_path:
        report_path=Path(report_path); report_path.parent.mkdir(parents=True,exist_ok=True)
        report_path.write_text(json.dumps(report,indent=2))
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--input',type=Path,default=ROOT/'data/raw_cases.csv'); p.add_argument('--database-url',default=None)
    a=p.parse_args()
    print(json.dumps(load(a.input,a.database_url),indent=2))
