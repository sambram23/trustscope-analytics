"""Generate a static preview from live SQL metrics, not a screenshot."""
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.gridspec import GridSpec
from matplotlib.patches import FancyBboxPatch
import pandas as pd
from db import connect,ROOT
from analytics import cohort,summary,trends,by_group

bg='#0c1828'; card='#14263b'; border='#293e57'; text='#e5f1fc'; muted='#9eb5cb'; teal='#40d6bd'; blue='#7299fb'; red='#fb7185'
con=connect()
try:
    w,p=cohort(); s=summary(con,w,p); daily=trends(con,w,p)
    policy=by_group(con,'policy',w,p); lang=by_group(con,'language',w,p)
    severity=by_group(con,'priority',w,p)
finally: con.close()
fig=plt.figure(figsize=(14,10),facecolor=bg,dpi=130)
fig.text(.045,.95,'TRUSTSCOPE',fontsize=17,fontweight='bold',color=teal)
fig.text(.045,.905,'Safety operations intelligence',fontsize=27,fontweight='bold',color=text)
fig.text(.045,.875,'SYNTHETIC DATA   •   SQL-backed analytics   •   90-day report cohort',fontsize=11,color=muted)
fig.text(.955,.950,'31 DEC 2026  /  UTC SNAPSHOT',ha='right',fontsize=10,color=muted)
vals=[('REPORTS',f'{int(s.reports):,}'),('OPEN BACKLOG',f'{int(s.backlog):,}'),('OPEN OVERDUE',f'{int(s.overdue):,}'),('REVIEW SLA',f'{s.sla_pct:.1f}%'),('AUDIT AGREEMENT',f'{s.agreement_pct:.1f}%')]
for i,(label,value) in enumerate(vals):
    x=.045+i*.184
    fig.add_artist(FancyBboxPatch((x,.755),.169,.087,boxstyle='round,pad=0.004,rounding_size=0.012',facecolor=card,edgecolor=border,transform=fig.transFigure))
    fig.text(x+.013,.816,label,fontsize=9,color=muted,fontweight='bold')
    fig.text(x+.013,.772,value,fontsize=24,color=red if i==2 else text,fontweight='bold')
gs=GridSpec(2,2,figure=fig,left=.065,right=.95,top=.70,bottom=.115,hspace=.47,wspace=.34)
def style(ax,title):
    ax.set_facecolor(bg); ax.set_title(title,loc='left',fontsize=13,color=text,fontweight='bold',pad=14)
    for sp in ax.spines.values(): sp.set_visible(False)
    ax.tick_params(axis='both',colors=muted,labelsize=9,length=0);ax.grid(axis='y',color=border,linewidth=.7,alpha=.8);ax.set_axisbelow(True)
ax=fig.add_subplot(gs[0,0]);style(ax,'Report volume by day')
d=pd.to_datetime(daily.report_day);ax.plot(d,daily.reports,color=teal,linewidth=1.8);ax.fill_between(d,daily.reports,0,color=teal,alpha=.13)
ax.set_ylim(0,max(daily.reports)*1.12);ax.xaxis.set_major_formatter(mdates.DateFormatter('%b %d'))
ax=fig.add_subplot(gs[0,1]);style(ax,'Cases by reported policy')
pv=policy.sort_values('reports');ax.barh(pv.policy,pv.reports,color=blue,height=.55);ax.grid(axis='y',visible=False);ax.grid(axis='x',color=border,linewidth=.7)
ax.set_xlim(0,pv.reports.max()*1.24)
for y,v in enumerate(pv.reports):ax.text(v+50,y,f'{v:,}',va='center',color=muted,fontsize=9)
ax=fig.add_subplot(gs[1,0]);style(ax,'Review SLA by priority (%)')
sv=severity.set_index('priority').reindex(['Critical','High','Standard']);bars=ax.bar(sv.index,sv.sla_pct,color=[red,'#fbbf24',teal],width=.56);ax.set_ylim(0,110)
for b,val in zip(bars,sv.sla_pct):ax.text(b.get_x()+b.get_width()/2,val+2,f'{val:.1f}%',ha='center',color=text,fontsize=10)
ax=fig.add_subplot(gs[1,1]);style(ax,'Audit agreement by language (%)')
lv=lang[lang.audited>=30].sort_values('agreement_pct');ax.barh(lv.language,lv.agreement_pct,color=teal,height=.55);ax.set_xlim(0,106);ax.grid(axis='y',visible=False);ax.grid(axis='x',color=border,linewidth=.7)
for y,v in enumerate(lv.agreement_pct):ax.text(v+1,y,f'{v:.1f}%',va='center',color=text,fontsize=9)
fig.text(.045,.045,'Independent portfolio project  •  No real content, users or platform data',fontsize=11,color=muted)
fig.text(.955,.045,'STATIC SQL PREVIEW',ha='right',fontsize=10,fontweight='bold',color=teal)
fig.savefig(ROOT/'docs/dashboard_preview.png',facecolor=bg,bbox_inches=None)
