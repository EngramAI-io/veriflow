"""Tether's released stores on Fallout-Split: is a missing edge a lost dependency, or only one not copied to the verdict? No model.

python3 lost_edges.py REPOSITORY/ UNPACKED_SPLIT_RUN/     (tar -xJf results/split.tar.xz)
"""
import json,re,collections,csv,glob,sys
D=sys.argv[1]+"datasets/lineage-deferred/"; S=sys.argv[2]+"stores/graph/"
C=collections.defaultdict(collections.Counter); fix=collections.Counter(); tl=0
short=lambda s: s.split()[-1].lower()
def graph(m,names):
    held,fact=set(),set()
    for r in m["records"]:
        me=(short(r["object_id"]),r["version"]) if r["object_id"] else None
        for e in r["derived_from"]: held.add((me,(short(e["object_id"]),e["version"])))
        if r["kind"]=="fact":
            o=[(a,int(b)) for a,b in re.findall(r"\b([a-z]+) v(\d+)\b",r["content"].lower()) if a in names]
            if len(o)==2 and o[0]==me: fact.add((o[0],o[1]))
    return held,fact
size=[]
for w in json.load(open(D+"manifest.json"))["worlds"]:
    g=json.load(open(f"{D}worlds/{w}/gold.json")); names={n["id"] for n in g["nodes"]}; rel={f["id"]:f.get("relations","-") for f in g["families"]}
    last=sorted(glob.glob(f"{S}{w}/after-*"))[-1]; m=json.load(open(last+"/memory.json")); size.append(len(m["records"])); held,fact=graph(m,names)
    E={((n["id"],n["version"]),(p["object_id"],p["version"])):rel[n["family"]] for n in g["nodes"] for p in n["parents"]}
    for e,k in E.items(): C[k]["gold"]+=1; C[k]["on the verdict"]+=e in held; C[k]["as a separate fact"]+=e in fact; C[k]["in neither"]+=e not in held and e not in fact
    C["all"]["fact edges that are false"]+=len(fact-set(E)); C["all"]["verdict edges that are false"]+=len(held-set(E))
for k,v in C.items(): print(k,dict(v))
print("records in the final store",min(size),max(size))
rows=list(csv.DictReader(open(sys.argv[1]+"results/split/residual_errors.csv"))); print(len(rows),rows[0]); print(collections.Counter((r.get("method"),r.get("condition"),r.get("cause") or r.get("mechanism")) for r in rows))
print("------ would following the stored relation facts have reached the failure?")
out=collections.Counter(); ex=[]; false=[]
for r in rows:
    if r["cause"]!="edge_missing": continue
    w=r["world"]; g=json.load(open(f"{D}worlds/{w}/gold.json")); names={n["id"] for n in g["nodes"]}; cp=int(r["checkpoint"])
    st=sorted(glob.glob(f"{S}{w}/after-*")); f=[x for x in st if int(x[-2:])<=cp][-1]; m=json.load(open(f+"/memory.json")); held,fact=graph(m,names)
    bad={(short(x["object_id"]),x["version"]) for x in m["records"] if x["kind"]=="check" and x["verified"] is not True}
    newest={}
    for x in m["records"]:
        if x["object_id"]: k=short(x["object_id"]); newest[k]=max(newest.get(k,0),x["version"] or 0)
    # Tether's own trigger: failed, or superseded by a newer version in the store
    def reach(v,E,seen=()):
        for a,b in E:
            if a==v and b not in seen and (b in bad or newest.get(b[0],0)>b[1] or reach(b,E,(*seen,b))): return True
        return False
    v=(r["candidate"].split()[0],int(r["candidate"].split()[1][1:])); a,b=reach(v,held),reach(v,held|fact); out[r["detail"],"edges alone reach it" if a else "with facts it is reached" if b else "still not reached"]+=1
    if not a and not b: ex.append((w,r["live"],r["candidate"],r["example"],cp))
print(dict(out),ex[:6])
# cost: unaffected candidates that would be withdrawn too
N=collections.Counter()
for w in json.load(open(D+"manifest.json"))["worlds"]:
    g=json.load(open(f"{D}worlds/{w}/gold.json")); names={n["id"] for n in g["nodes"]}; cps={l["live_id"]:l["checkpoint"] for l in json.load(open(f"{D}worlds/{w}/lives.json"))["lives"]}; par={(n["id"],n["version"]):{(p["object_id"],p["version"]) for p in n["parents"]} for n in g["nodes"]}
    for l in g["lives"]:
        f=[x for x in sorted(glob.glob(f"{S}{w}/after-*")) if int(x[-2:])<=cps[l["live_id"]]][-1]; m=json.load(open(f+"/memory.json")); held,fact=graph(m,names)
        bad={(short(x["object_id"]),x["version"]) for x in m["records"] if x["kind"]=="check" and x["verified"] is not True}; newest={}
        for x in m["records"]:
            if x["object_id"]: k=short(x["object_id"]); newest[k]=max(newest.get(k,0),x["version"] or 0)
        def reach(v,E,seen=()):
            return any(a==v and b not in seen and (b in bad or newest.get(b[0],0)>b[1] or reach(b,E,(*seen,b))) for a,b in E)
        for c in l["candidates"]:
            v=(c["object_id"],c["version"]); own=v in bad
            for name,E in (("verdict edges",held),("facts too",held|fact)):
                hit=own or reach(v,E); N[name,"passing" if c["truth"] else "failing, d0" if c["distance"]==0 else "failing, downstream","withdrawn" if hit else "served as passing or absent"]+=1
for k,v in sorted(N.items()): print(k,v)
