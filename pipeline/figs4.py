import pandas as pd, numpy as np, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'axes.edgecolor':'#999','axes.labelcolor':'#191919','xtick.color':'#666','ytick.color':'#666','axes.grid':True,'grid.color':'#e6e6e6','grid.linewidth':0.6,'axes.axisbelow':True})
COL={'DE':'#257de0','IT':'#f47230','NL':'#00b894','PL':'#f2a600'}; CC=['DE','IT','NL','PL']
m=pd.read_csv('T4_mechanism.csv')
# Fig 1: gross vs net revisions
fig,ax=plt.subplots(1,2,figsize=(10,3.8),gridspec_kw={'width_ratios':[1,1.4]})
s=m.groupby('cc')[['phantom_TWh','late_TWh']].sum().loc[CC]
x=np.arange(4); w=0.38
b1=ax[0].bar(x-w/2-0.01,s.phantom_TWh,w,color='#257de0',label='Announced in real time, later removed',edgecolor='white',linewidth=2)
b2=ax[0].bar(x+w/2+0.01,s.late_TWh,w,color='#f47230',label='Revealed only ex post',edgecolor='white',linewidth=2)
for b in list(b1)+list(b2): ax[0].text(b.get_x()+b.get_width()/2,b.get_height()+1.5,f'{b.get_height():.0f}',ha='center',fontsize=8.5,color='#191919')
ax[0].set_xticks(x,CC); ax[0].set_ylabel('Unavailable energy (TWh)'); ax[0].set_title('(a) Gross revision flows',loc='left',fontsize=10.5)
ax[0].legend(frameon=False,fontsize=8,loc='upper left')
for c in CC:
  d=m[m.cc==c].set_index('yr').reindex(range(2015,2026)).reset_index(); ax[1].plot(d.yr,d.phantom_TWh-d.late_TWh,marker='o',ms=5,lw=2,color=COL[c],label=c)
ax[1].axhline(0,color='#999',lw=0.8); ax[1].set_ylabel('Net: removed − revealed (TWh)'); ax[1].set_title('(b) Net revision by year',loc='left',fontsize=10.5)
ax[1].legend(frameon=False,fontsize=8,ncol=4,loc='upper left')
plt.tight_layout(); plt.savefig('fig/fig1_revisions.png',dpi=200)
# Fig 2: state decomposition by country x fuel
t=pd.read_csv('T2_country_fuel.csv'); t=t[t.unit_years>=20]
t['lab']=t.cc+' · '+t.fuel; t=t.sort_values(['cc','sh_run'])
fig,ax=plt.subplots(figsize=(9,5.2)); y=np.arange(len(t))
ax.barh(y,t.sh_run,color='#257de0',label='Running',edgecolor='white',linewidth=2,height=0.75)
ax.barh(y,t.sh_idle,left=t.sh_run,color='#f47230',label='Available, idle (economic reserve)',edgecolor='white',linewidth=2,height=0.75)
t['sh_out2']=100-t.sh_run-t.sh_idle; ax.barh(y,t.sh_out2,left=t.sh_run+t.sh_idle,color='#00b894',label='Declared unavailable',edgecolor='white',linewidth=2,height=0.75)
for i,(r,id_,o) in enumerate(zip(t.sh_run,t.sh_idle,t.sh_out)):
  ax.text(r/2,i,f'{r:.0f}',ha='center',va='center',fontsize=7.5,color='white')
  if id_>6: ax.text(r+id_/2,i,f'{id_:.0f}',ha='center',va='center',fontsize=7.5,color='#191919')
ax.set_yticks(y,t.lab,fontsize=8.5); ax.set_xlabel('Share of reported hours (%)'); ax.grid(axis='y',visible=False)
ax.legend(frameon=False,fontsize=8,ncol=3,loc='lower center',bbox_to_anchor=(0.45,1.0))
plt.tight_layout(); plt.savefig('fig/fig2_states.png',dpi=200)
print('ok')
