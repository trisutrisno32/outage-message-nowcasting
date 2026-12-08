import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
fig,ax=plt.subplots(figsize=(10,4.6)); ax.set_xlim(0,100); ax.set_ylim(0,46); ax.axis('off')
def box(x,y,w,h,title,body,fc):
    ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0.4,rounding_size=1.2',fc=fc,ec='#999',lw=0.8))
    ax.text(x+w/2,y+h-2.2,title,ha='center',va='top',fontsize=9,weight='bold',color='#191919')
    ax.text(x+w/2,y+h-6.2,body,ha='center',va='top',fontsize=7.6,color='#333',linespacing=1.35)
def arr(x0,y0,x1,y1):
    ax.add_patch(FancyArrowPatch((x0,y0),(x1,y1),arrowstyle='-|>',mutation_scale=12,color='#666',lw=1.1))
B='#e7f1fb'; O='#f9ece7'; G='#e5f4e4'; Y='#f9eeda'
box(1,25,19,19,'ENTSO-E File Library','Outage messages 15.1.A–D\n(all versions, status,\npublication time)\nGeneration per unit 16.1.A\nUnit master data\n(installed capacity)',B)
box(25,27,20,15,'Bitemporal relation','m = (u, e, v, s, [a,b), c, τ)\nvalid time [a,b)\npublication time τ',Y)
box(51,34,19,10,'Real-time view','aᴿᵀ(h) = a(h, t = h)\nlatest version with τ < h',O)
box(51,21.5,19,10,'Ex-post view','aᴱᴾ(h) = a(h, t → ∞)\nfinal versions only',O)
box(75,25,24,19,'Unit-hour table','aᴿᵀ, aᴱᴾ, generation g,\ninstalled capacity K\n(min over active facts;\nhour-start rule)',B)
box(25,1,30,15,'C2: information timing','EAFᴿᵀ − EAFᴱᴾ = Δ\nannounced-then-removed vs\nrevealed-late energy; publication lag',G)
box(58,1,26,15,'C3: state-hour accounting','running / available-idle /\ndeclared unavailable;\nEAF − CF gap',G)
box(87,1,12,15,'Checks','validation vs\ncurated data;\nrobustness',G)
arr(20.6,34.5,24.4,34.5); arr(45.6,36,50.4,39); arr(45.6,32,50.4,27); arr(70.6,39,74.4,37); arr(70.6,26.5,74.4,30)
ax.plot([87,87],[24.4,19.5],color='#666',lw=1.1); ax.plot([40,93],[19.5,19.5],color='#666',lw=1.1)
for x in (40,71,93): arr(x,19.5,x,16.6)
plt.tight_layout(); plt.savefig('fig/fig1_pipeline.png',dpi=200)
