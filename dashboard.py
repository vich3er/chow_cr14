import json, matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt, numpy as np
from metrics import THR, META
plt.rcParams['font.family']='DejaVu Sans'
R=json.load(open('metrics_results.json')); d1,d2=list(R)
ms=[m for m,_,_ in META]; lab={m:n.split(' (')[0] for m,n,_ in META}
fig,(a,b)=plt.subplots(1,2,figsize=(13,5.2),gridspec_kw={'width_ratios':[1.25,1]})
y=np.arange(len(ms))[::-1]; h=.36
v1=[R[d1]['metrics'][m] for m in ms]; v2=[R[d2]['metrics'][m] for m in ms]
a.barh(y+h/2,v1,h,color='#9DB7D5',label=f'T1 ({d1})'); a.barh(y-h/2,v2,h,color='#2B6CB0',label=f'T2 ({d2})')
for yi,x1,x2 in zip(y,v1,v2):
    a.text(x1+.008,yi+h/2,f'{x1:.2f}',va='center',fontsize=8); a.text(x2+.008,yi-h/2,f'{x2:.2f}',va='center',fontsize=8)
for yi,m in zip(y,ms):
    a.plot([THR['chat'][m]]*2,[yi-.42,yi+.42],color='#C53030',lw=2); a.plot([THR['audit'][m]]*2,[yi-.42,yi+.42],color='#2F855A',lw=2,ls=':')
a.plot([],[],color='#C53030',lw=2,label='поріг: чат підтримки'); a.plot([],[],color='#2F855A',lw=2,ls=':',label='поріг: аудит')
a.set_yticks(y); a.set_yticklabels([f'{m} {lab[m]}' for m in ms],fontsize=9); a.set_xlim(.4,1.1); a.set_xlabel('значення метрики (0–1)')
a.set_title('Метрики якості знань: тренд T1 → T2',fontsize=11,fontweight='bold'); a.legend(fontsize=8,loc='upper center',bbox_to_anchor=(0.5,-0.14),ncol=2,framealpha=.9); a.grid(axis='x',alpha=.25)
cols=[('чат T1',d1,'chat'),('чат T2',d2,'chat'),('аудит T1',d1,'audit'),('аудит T2',d2,'audit')]
b.set_xlim(0,4); b.set_ylim(-.5,len(ms)-.5); b.invert_yaxis()
for j,(t,d,sc) in enumerate(cols):
    for i,m in enumerate(ms):
        ok=R[d]['metrics'][m]>=THR[sc][m]
        b.add_patch(plt.Rectangle((j+.04,i-.45),.92,.9,color='#C6F6D5' if ok else '#FED7D7'))
        b.text(j+.5,i,('✓ ' if ok else '✗ ')+f"{R[d]['metrics'][m]:.2f}",ha='center',va='center',fontsize=9)
b.set_xticks(np.arange(4)+.5); b.set_xticklabels([c[0] for c in cols],fontsize=9); b.xaxis.tick_top(); b.set_yticks([]); 
for s in b.spines.values(): s.set_visible(False)
b.set_title('Відповідність порогам сценаріїв',fontsize=11,fontweight='bold',pad=28)
pc=lambda d,s: sum(R[d]['metrics'][m]>=THR[s][m] for m in ms)
b.set_xlabel(f"Пройдено порогів: чат {pc(d1,'chat')}/8 → {pc(d2,'chat')}/8; аудит {pc(d1,'audit')}/8 → {pc(d2,'audit')}/8",fontsize=9)
plt.tight_layout(); plt.savefig('dashboard.png',dpi=160)
print(pc(d1,'chat'),pc(d2,'chat'),pc(d1,'audit'),pc(d2,'audit'))
