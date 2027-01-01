import csv
import os
from pathlib import Path
import pytest
from db import connect, execute
from generate import generate, FIELDS
from etl import transform,load
from analytics import cohort,summary,by_group,trends,policy_signals,cases

@pytest.fixture
def raw(tmp_path):
    p=tmp_path/'raw.csv'; generate(p,500,42); return p

@pytest.fixture(params=['sqlite','postgres'])
def dburl(request,tmp_path):
    if request.param=='postgres':
        url=os.getenv('TEST_POSTGRES_URL')
        if not url: pytest.skip('TEST_POSTGRES_URL not set')
        return url
    return 'sqlite:///'+str(tmp_path/'db.sqlite')

def test_generator_deterministic(raw,tmp_path):
    other=tmp_path/'other.csv'; generate(other,500,42)
    assert raw.read_bytes()==other.read_bytes()

def test_transform_rejects_bad_and_duplicate(raw):
    t,r=transform(raw)
    assert r['input_records']==502
    assert r['accepted']==500 and r['rejected']==2
    assert len(set(x[0] for x in t['cases']))==500
    assert any('duplicate' in x['reason'] for x in r['rejections'])

def test_bad_columns(tmp_path):
    path=tmp_path/'bad.csv';path.write_text('case_id\n1\n')
    with pytest.raises(ValueError,match='columns'): transform(path)

def test_integrity_and_idempotence(raw,dburl):
    r=load(raw,dburl,None); load(raw,dburl,None)
    con=connect(dburl)
    try:
        for table,count in r['table_counts'].items():
            assert execute(con,f'SELECT COUNT(*) FROM {table}').fetchone()[0]==count
        assert execute(con,'SELECT COUNT(*) FROM case_facts').fetchone()[0]==500
    finally: con.close()

def test_aggregate_reconciliation(raw,dburl):
    load(raw,dburl,None); con=connect(dburl)
    try:
        w,p=cohort(); s=summary(con,w,p)
        assert s.reports==500 and s.reviewed+s.backlog==500
        assert s.overdue<=s.backlog
        assert s.audited<=s.reviewed
        assert 0<=float(s.sla_pct)<=100
        assert by_group(con,'policy',w,p).reports.sum()==500
        assert trends(con,w,p).reports.sum()==500
        assert len(cases(con,w,p))==500
        assert len(policy_signals(con,w,p))<=20
    finally: con.close()

def test_filter_is_parameterized(raw,dburl):
    load(raw,dburl,None); con=connect(dburl)
    try:
        w,p=cohort(policy=['Privacy']); s=summary(con,w,p)
        assert 0<s.reports<500
        w,p=cohort(policy=["Privacy' OR 1=1 --"])
        assert summary(con,w,p).reports==0
        assert by_group(con,'policy',w,p).empty
    finally: con.close()

def test_known_metrics(tmp_path,dburl):
    path=tmp_path/'fixture.csv'
    base=dict.fromkeys(FIELDS,'')
    base.update(reported_at='2026-12-29 00:00:00',policy='Privacy',language='English',
                content_type='Video',report_source='User report',priority='High')
    a=dict(base,case_id=1,reviewed_at='2026-12-29 12:00:00',decision='Remove',reviewer_team='Team A',
           audit_decision='No action',audit_day='2026-12-29',appeal_filed_at='2026-12-29 14:00:00',
           appeal_resolved_at='2026-12-30 00:00:00',appeal_outcome='Reversed')
    b=dict(base,case_id=2,reviewed_at='2026-12-30 12:00:00',decision='No action',reviewer_team='Team B',
           audit_decision='Remove',audit_day='2026-12-30')
    c=dict(base,case_id=3)
    d=dict(base,case_id=4,reported_at='2026-12-30 23:00:00')
    with path.open('w',newline='') as f:
        out=csv.DictWriter(f,fieldnames=FIELDS);out.writeheader();out.writerows([a,b,c,d])
    assert load(path,dburl,None)['accepted']==4
    con=connect(dburl)
    try:
        w,p=cohort();s=summary(con,w,p)
        assert (s.reports,s.reviewed,s.backlog,s.overdue)==(4,2,2,1)
        assert float(s.sla_pct)==50
        assert float(s.mean_review_hours)==24
        assert float(s.agreement_pct)==0
        assert s.over_actions==1 and s.missed_actions==1
        assert float(s.reversal_pct)==100
    finally: con.close()
