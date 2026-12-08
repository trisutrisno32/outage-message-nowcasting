import pandas as pd, numpy as np, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'axes.edgecolor':'#999','axes.labelcolor':'#191919','xtick.color':'#666','ytick.color':'#666','axes.grid':True,'grid.color':'#e6e6e6','grid.linewidth':0.6,'axes.axisbelow':True})
COL={'DE':'#257de0','IT':'#f47230','NL':'#00b894','PL':'#f2a600'}; CC=['DE','IT','NL','PL']
u=pd.read_csv('uy_mc_final.csv')
fmap={'Fossil Hard coal':'Coal','Fossil Brown coal/Lignite':'Lignite','Fossil Gas':'Gas','Nuclear':'Nuclear','Fossil Oil':'Oil','Fossil Coal-derived gas':'Gas',
 'Hydro Pumped Storage':'Pumped hydro','Hydro Water Reservoir':'Hydro','Hydro Run-of-river and poundage':'Hydro'}
u['fuel']=u.ptype.map(fmap).fillna('Other'); th=u[u.fuel.isin(['Coal','Lignite','Gas','Nuclear','Oil'])]
# Fig 3
fig,ax=plt.subplots(1,2,figsize=(10,3.8),gridspec_kw={'width_ratios':[1,1.4]})
s=u.groupby('cc')[['phantom_TWh','late_TWh']].sum().loc[CC]; x=np.arange(4); w=0.38
b1=ax[0].bar(x-w/2-0.01,s.phantom_TWh,w,color='#257de0',label='Announced in real time, later removed',edgecolor='white',linewidth=2)
b2=ax[0].bar(x+w/2+0.01,s.late_TWh,w,color='#f47230',label='Revealed only ex post',edgecolor='white',linewidth=2)
for b in list(b1)+list(b2): ax[0].text(b.get_x()+b.get_width()/2,b.get_height()+1.5,f'{b.get_height():.0f}',ha='center',fontsize=8.5,color='#191919')
ax[0].set_xticks(x,CC); ax[0].set_ylabel('Unavailable energy (TWh), 2015–2025'); ax[0].set_title('(a) Gross revision flows',loc='left',fontsize=10.5)
ax[0].legend(frameon=False,fontsize=8,loc='upper left')
y=u.groupby(['cc','yr'])[['phantom_TWh','late_TWh']].sum().reset_index(); y['net']=y.phantom_TWh-y.late_TWh
for c in CC:
  d=y[y.cc==c]; ax[1].plot(d.yr,d.net,marker='o',ms=5,lw=2,color=COL[c],label=c)
ax[1].axhline(0,color='#999',lw=0.8); ax[1].set_ylabel('Net: removed − revealed (TWh)'); ax[1].set_title('(b) Net revision by year',loc='left',fontsize=10.5)
ax[1].legend(frameon=False,fontsize=8,ncol=4,loc='upper left')
plt.tight_layout(); plt.savefig('fig/fig3_revisions_mc.png',dpi=200); plt.close()
y.to_csv('T7_net_by_year_mc.csv',index=False)
# Fig 4
t=u[u.fuel!='Other'].groupby(['cc','fuel']).apply(lambda d: pd.Series({'n':len(d),'run':(d.h_run/d.h).mean()*100,'idle':(d.h_idle/d.h).mean()*100})).reset_index()
t=t[t.n>=20].copy(); t['out']=100-t.run-t.idle; t['lab']=t.cc+' · '+t.fuel; t=t.sort_values(['cc','run'])
fig,ax=plt.subplots(figsize=(9,5.2)); yy=np.arange(len(t))
ax.barh(yy,t.run,color='#257de0',label='Running',edgecolor='white',linewidth=2,height=0.75)
ax.barh(yy,t.idle,left=t.run,color='#f47230',label='Available, idle (reserve shutdown)',edgecolor='white',linewidth=2,height=0.75)
ax.barh(yy,t.out,left=t.run+t.idle,color='#00b894',label='Declared unavailable',edgecolor='white',linewidth=2,height=0.75)
for i,(r,id_) in enumerate(zip(t.run,t.idle)):
  ax.text(r/2,i,f'{r:.0f}',ha='center',va='center',fontsize=7.5,color='white')
  if id_>6: ax.text(r+id_/2,i,f'{id_:.0f}',ha='center',va='center',fontsize=7.5,color='#191919')
ax.set_yticks(yy,t.lab,fontsize=8.5); ax.set_xlabel('Share of reported hours (%)'); ax.grid(axis='y',visible=False); ax.set_xlim(0,100)
ax.legend(frameon=False,fontsize=8,ncol=3,loc='lower center',bbox_to_anchor=(0.45,1.0))
plt.tight_layout(); plt.savefig('fig/fig4_states_mc.png',dpi=200); plt.close()
t.to_csv('T8_states_fuel_mc.csv',index=False)
# Fig 5
g=th.groupby(['yr','cc']).apply(lambda d:((d.eaf_ex-d.cf)*d.cap).sum()/d.cap.sum()*100).unstack()
fig,ax=plt.subplots(figsize=(7.5,3.8))
for c in CC: ax.plot(g.index,g[c],marker='o',ms=5,lw=2,color=COL[c],label=c)
ax.set_ylabel('EAF − CF, thermal fleet (pp)'); ax.set_ylim(0,80); ax.legend(frameon=False,fontsize=8.5,ncol=4,loc='upper right')
ax.set_xticks(range(2015,2026)); plt.tight_layout(); plt.savefig('fig/fig5_gap_mc.png',dpi=200); plt.close()
g.round(1).to_csv('T9_gap_year_mc.csv'); print(g.round(1)); print(t[['lab','n','run','idle','out']].round(1).to_string(index=False)); print(y[y.cc=='PL'].round(1).to_string(index=False))
