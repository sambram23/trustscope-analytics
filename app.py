"""TrustScope: interactive, SQL-backed Trust & Safety analytics dashboard."""
import os
from pathlib import Path
from datetime import timedelta
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from db import connect, ROOT
from generate import START, AS_OF, POLICIES, LANGUAGES, generate
from etl import load
from analytics import cohort, summary, by_group, trends, policy_signals, cases

st.set_page_config(page_title="TrustScope | Safety Operations",page_icon="🛡️",layout="wide")
st.markdown("""<style>
.block-container{padding-top:2rem;max-width:1500px}
[data-testid=stMetric]{background:#122238;border:1px solid #263b53;border-radius:14px;padding:16px}
[data-testid=stMetricLabel]{color:#a8bed4}
h1,h2,h3{letter-spacing:-.02em}
</style>""",unsafe_allow_html=True)

@st.cache_resource
def ensure_demo():
    # PostgreSQL is loaded explicitly by ETL. The default local mode bootstraps itself.
    if not os.getenv('DATABASE_URL') and not (ROOT/'data/trust_safety.db').exists():
        raw=ROOT/'data/raw_cases.csv'
        generate(raw)
        load(raw)
    return True

def number(n):
    return '—' if pd.isna(n) else f'{int(n):,}'
def pct(n):
    return '—' if pd.isna(n) else f'{float(n):.1f}%'
def hours(n):
    return '—' if pd.isna(n) else f'{float(n):.1f} h'
def chart(fig):
    fig.update_layout(template='plotly_dark',paper_bgcolor='#0c1828',plot_bgcolor='#0c1828',
                      margin=dict(l=10,r=10,t=20,b=10),height=320,legend_title_text='',
                      font=dict(color='#d7e8fa',size=12))
    fig.update_xaxes(showgrid=False); fig.update_yaxes(gridcolor='#233650')
    st.plotly_chart(fig,use_container_width=True)
def download(df,label,key):
    st.download_button(label, df.to_csv(index=False).encode('utf-8'),f'{key}.csv','text/csv',key=key)

st.title("TrustScope")
st.caption("TRUST & SAFETY  /  OPERATIONS INTELLIGENCE")
st.info("Simulated data only · Independent portfolio project · Not affiliated with YouTube or Google.")
st.sidebar.header("Analysis filters")
st.sidebar.caption("Report cohorts · UTC snapshot 31 Dec 2026")
dates=st.sidebar.date_input("Report date range",value=(START.date(), AS_OF.date()-timedelta(days=1)),min_value=START.date(),max_value=AS_OF.date())
policy=st.sidebar.multiselect("Policy category",POLICIES)
language=st.sidebar.multiselect("Content language",LANGUAGES)
priority=st.sidebar.multiselect("Priority",['Critical','High','Standard'])
st.sidebar.markdown("---")
st.sidebar.caption("All measures reflect the selected report cohort as of the snapshot. Empty selections include all categories.")
if len(dates)!=2:
    st.warning("Choose a start and end date."); st.stop()
where,params=cohort(dates[0],dates[1],policy,language,priority)
try:
    ensure_demo()
    con=connect()
    try:
        s=summary(con,where,params)
        daily=trends(con,where,params)
        policies=by_group(con,'policy',where,params)
        langs=by_group(con,'language',where,params)
        teams=by_group(con,'reviewer_team',where,params)
        priority_df=by_group(con,'priority',where,params)
        signals=policy_signals(con,where,params)
        case_data=cases(con,where,params)
    finally: con.close()
except Exception as e:
    st.error("Database unavailable. Run the ETL first, then check DATABASE_URL.")
    st.exception(e); st.stop()
if not s.reports:
    st.warning("No cases match these filters."); st.stop()
st.sidebar.success("PostgreSQL connected" if os.getenv('DATABASE_URL','').startswith(('postgres://','postgresql://')) else "SQLite demo connected")
cols=st.columns(5)
for col, label, value in zip(cols,['Reports','Open backlog','Overdue open','Review SLA','Avg. review time'],
    [number(s.reports),number(s.backlog),number(s.overdue),pct(s.sla_pct),hours(s.mean_review_hours)]):
    col.metric(label,value)
st.caption("SLA = reviewed cases within priority target ÷ reviewed cases; open overdue cases shown separately.")
overview,quality,signals_tab,explorer,method=st.tabs(['Operations','Quality & fairness','Emerging signals','Case explorer','Methodology'])
with overview:
    left,right=st.columns([1.65,1])
    with left:
        st.subheader("Report volume by day")
        chart(px.area(daily,x='report_day',y='reports',color_discrete_sequence=['#40d6bd'],
                      labels={'report_day':'Report date','reports':'Cases'}))
    with right:
        st.subheader("Report mix")
        chart(px.bar(policies.sort_values('reports'),x='reports',y='policy',orientation='h',
                     color_discrete_sequence=['#7299fb'],labels={'reports':'Cases','policy':''}))
    left,right=st.columns(2)
    with left:
        st.subheader("Review compliance by severity")
        chart(px.bar(priority_df,x='priority',y='sla_pct',color='priority',
                     color_discrete_map={'Critical':'#f87171','High':'#fbbf24','Standard':'#40d6bd'},
                     range_y=[0,100],labels={'priority':'Priority','sla_pct':'Within SLA (%)'}))
    with right:
        st.subheader("Unresolved queue by priority")
        q=priority_df.assign(not_overdue=priority_df.backlog-priority_df.overdue)
        chart(px.bar(q,x='priority',y=['not_overdue','overdue'],color_discrete_sequence=['#7299fb','#fb7185'],
                     labels={'priority':'Priority','value':'Open cases','variable':'Snapshot status'}))
    download(policies,'Download policy metrics','policy_metrics')
with quality:
    st.subheader("Decision quality")
    cols=st.columns(4)
    for col,label,value in zip(cols,['Audited decisions','Audit agreement','Resolved appeals','Reversal rate'],
        [number(s.audited),pct(s.agreement_pct),number(s.resolved_appeals),pct(s.reversal_pct)]):
        col.metric(label,value)
    st.caption("Audit agreement uses independently assigned simulated reference decisions. Appeal reversal rate excludes pending appeals.")
    left,right=st.columns(2)
    with left:
        st.subheader("Agreement by language")
        eligible=langs[langs.audited>=30].copy()
        chart(px.bar(eligible,x='language',y='agreement_pct',hover_data=['audited'],
                     color_discrete_sequence=['#40d6bd'],range_y=[0,100],labels={'language':'Language','agreement_pct':'Agreement (%)'}))
    with right:
        st.subheader("Review team comparison")
        valid=teams[teams.audited>=30].copy()
        chart(px.bar(valid,x='reviewer_team',y='agreement_pct',hover_data=['audited'],
                     color_discrete_sequence=['#7299fb'],range_y=[0,100],labels={'reviewer_team':'Team','agreement_pct':'Agreement (%)'}))
    st.subheader("Directional decision errors")
    denom1=s.audit_no_action; denom2=s.audit_action
    c1,c2=st.columns(2)
    c1.metric("Over-action proxy",pct(100*s.over_actions/denom1) if denom1 else '—')
    c2.metric("Missed-action proxy",pct(100*s.missed_actions/denom2) if denom2 else '—')
    st.caption("Over-action: action taken when audit says no action. Missed-action: no action despite audit requiring action. Audit selection and case mix matter; group differences are not evidence of discrimination.")
    qtable=langs[['language','audited','agreement_pct','appeals','resolved_appeals','reversal_pct']].copy()
    qtable.loc[qtable.audited<30,'agreement_pct']=None
    qtable.loc[qtable.resolved_appeals<30,'reversal_pct']=None
    st.dataframe(qtable,hide_index=True,use_container_width=True,column_config={
         'agreement_pct':st.column_config.NumberColumn('Agreement %',format='%.1f'),
         'reversal_pct':st.column_config.NumberColumn('Reversal %',format='%.1f')})
    st.caption("Rates withheld for groups with fewer than 30 eligible observations; sample size is visible.")
    download(qtable,'Download quality breakdown','quality_metrics')
with signals_tab:
    st.subheader("Potential shifts in report volume")
    st.caption("SQL window function compares policy volume with the preceding seven observed days. Signals require ≥15 reports, seven baseline observations and ≥50% increase. Investigate, do not automatically enforce.")
    if signals.empty: st.info("No signals met the threshold in this cohort.")
    else:
        st.dataframe(signals,hide_index=True,use_container_width=True,column_config={
             'baseline':st.column_config.NumberColumn('Prior 7-day mean',format='%.1f'),
             'change_pct':st.column_config.NumberColumn('Increase %',format='%.1f')})
        download(signals,'Download signals','signals')
with explorer:
    st.subheader("Case investigation")
    overdue_only=st.checkbox("Show overdue open cases only")
    if overdue_only: case_data=case_data[case_data.overdue_open==1]
    st.caption("Up to 1,000 cases, overdue first, then oldest. IDs and teams are fictional.")
    st.dataframe(case_data,hide_index=True,use_container_width=True)
    download(case_data,'Download displayed cases','case_sample')
with method:
    st.subheader("Data, metrics and guardrails")
    st.markdown("""
- **Pipeline:** seeded simulated CSV export → pandas normalization and validation → relational SQL tables → joined view and parameterized analytics → Streamlit.
- **Snapshot:** reported between 2 Oct and 30 Dec 2026 UTC; decisions and appeals observable through 31 Dec 2026, 00:00 UTC. Date filter selects report cohorts, not historical backlog snapshots.
- **Priority SLA targets:** critical 4h, high 24h, standard 48h; illustrative, not YouTube policy.
- **Agreement:** exact matching review and audit decisions / audited cases. This measures agreement, not real-world moderation accuracy.
- **Reversal:** reversed appeals / resolved appeals. Appeal filing is selective, so it is not an unbiased error estimate.
- **Limitations:** no user identities, harmful text, real platform data, or automated enforcement. Signals and group differences require human investigation; simulated distributions are not evidence about real users.
""")
