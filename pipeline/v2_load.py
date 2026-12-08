import pandas as pd, numpy as np, os
C=os.environ['CS_WORKDIR']+'/.cache'
E=pd.read_parquet(f'{C}/v2_dataset.parquet')
CUT=pd.Timestamp('2022-01-01'); te=(E.p1>=CUT).values; T=E[te].reset_index(drop=True)
os.makedirs('v2',exist_ok=True)
um=pd.read_parquet(f'{C}/umap.parquet'); uidx=dict(zip(um.unit,um.ui))
U=np.load(f'{C}/U.npy',mmap_mode='r'); G=np.load(f'{C}/G.npy',mmap_mode='r'); T0=pd.Timestamp('2015-01-01'); NH=U.shape[1]-1
hix=lambda s: ((pd.to_datetime(s)-T0)/pd.Timedelta('1h')).astype(int).clip(0,NH).values
BASE=['cc','ptype','atype','typ1','lead_s','ldur','lrem','lostfrac','full','lmcap','ph','pdow','emon','ehour','emin0','nint1','h_n']
CAT=['cc','ptype','atype','typ1']; FV3=[c for c in BASE if c!='h_n']+['h_n365','h_over','h_ext','h_cxl','h_nver']
for c in CAT: E[c]=E[c].astype('category'); T[c]=T[c].astype('category')
