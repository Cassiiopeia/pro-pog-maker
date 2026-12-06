import sys, collections
from pro_pog_maker.core.scan import scan_folder
cl = scan_folder(r"E:\StealSeriesGG", game="League", limit=400, workers=12)
print(len(cl))
c = collections.Counter()
for x in cl:
    k=len(x.kills); d=len(x.deaths)
    c[(x.trigger, 'K%d'%min(k,3), 'D%d'%min(d,2))]+=1
for k,v in c.most_common(20): print(v,k)
print("---examples")
seen=set()
for x in cl:
    key=(x.trigger, len(x.kills)>1, bool(x.deaths))
    if key in seen: continue
    seen.add(key)
    print(x.path, x.duration, x.trigger, [(e.type,round(e.t,1)) for e in x.events])
