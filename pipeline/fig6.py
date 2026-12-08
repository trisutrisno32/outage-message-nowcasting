import pandas as pd, numpy as np, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'axes.edgecolor':'#999','xtick.color':'#666','ytick.color':'#666','axes.grid':True,'grid.color':'#e6e6e6','grid.linewidth':0.6,'axes.axisbelow':True})
COL={'DE':'#257de0','IT':'#f47230','NL':'#00b894','PL':'#f2a600'}; CC=['DE','IT','NL','PL']
S=pd.read_csv('T13_leads.csv'); order=['0','h1','h6','da','h24','h168']; lab=['Real time','1 h','6 h','DA gate','24 h','1 week']
fig,ax=plt.subplots(1,2,figsize=(10,3.8)); x=np.arange(len(order))
for c in CC:
    d=S[S.cc==c].set_index('L').loc[order]
    ax[0].plot(x,d.late_share,marker='o',ms=5,lw=2,color=COL[c],label=c)
    ax[1].plot(x,d.gt1,marker='o',ms=5,lw=2,color=COL[c],label=c)
for a in ax: a.set_xticks(x,lab,fontsize=8.5)
ax[0].set_ylabel('% of ex-post unavailable energy'); ax[0].set_title('(a) Unavailability not yet published',loc='left',fontsize=10.5)
ax[1].set_ylabel('% of unit-years'); ax[1].set_title('(b) Unit-years with |EAF(L) − EAF ex post| > 1 pp',loc='left',fontsize=10.5)
ax[0].legend(frameon=False,fontsize=8.5,ncol=4,loc='upper left'); ax[0].set_ylim(0,35); ax[1].set_ylim(0,85)
fig.supxlabel('Belief time before the hour (lead time L)',fontsize=9.5,color='#333')
plt.tight_layout(); plt.savefig('fig/fig6_horizon.png',dpi=200)
