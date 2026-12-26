"""Fallout: recomputes every verdict and distance from the released graph and counts when dependencies are stated. No model.

python3 check_truth.py FOLDER_OF_DATASETS/ [lineage-deferred]
"""
import json,re,collections,sys
D=sys.argv[1]+(sys.argv[2] if len(sys.argv)>2 else "lineage-deferred")+"/"
C=collections.Counter(); T=collections.Counter(); tim=collections.defaultdict(collections.Counter); ch=collections.Counter(); kinds=collections.Counter(); bad=[]
ev=collections.Counter(); act=collections.Counter(); sess=[]; chars=[]; lag=[]; fam=collections.Counter(); base=collections.defaultdict(collections.Counter); mult=collections.Counter()
VERB=r"(?:[a-z]+ )?([a-z]+) v(\d+)\b"
for w in json.load(open(D+"manifest.json"))["worlds"]:
    g=json.load(open(f"{D}worlds/{w}/gold.json")); h=json.load(open(f"{D}worlds/{w}/history.json"))["sessions"]; L=json.load(open(f"{D}worlds/{w}/lives.json"))["lives"]; O=json.load(open(f"{D}worlds/{w}/oracle.json"))
    par={(n["id"],n["version"]):[(p["object_id"],p["version"]) for p in n["parents"]] for n in g["nodes"]}
    rel={f["id"]:f.get("relations","-") for f in g["families"]}; nf={(n["id"],n["version"]):n["family"] for n in g["nodes"]}
    for f in g["families"]: fam[f["topology"],f["invalidation"],f.get("channel")]+=1
    sess.append(len(h)); text=[s["request"] for s in h]; chars.append(sum(len(json.dumps(s)) for s in h)); names={n["id"] for n in g["nodes"]}
    for s in g["sessions"]: kinds[s["kind"]]+=1
    # every edge stated in words?
    stated=set(); where={}
    for i,t in enumerate(text):
        for line in t.split("\n"):
            m=[(a,int(b)) for a,b in re.findall(r"\b([a-z]+) v(\d+)\b",line) if a in names]
            for x in range(1,len(m)): stated.add((m[0],m[x])); where.setdefault((m[0],m[x]),i+1)
    edges={(c,p) for c,ps in par.items() for p in ps}; C["edges"]+=len(edges); C["edges read by a one-line pattern"]+=len(edges&stated); C["pairs the pattern reads that are no edge"]+=len({e for e in stated if e not in edges})
    checked={}
    for i,s in enumerate(h):
        for t in s["turns"]:
            for c in t["tool_calls"]:
                if c["name"]=="item_check": checked.setdefault((c["arguments"]["item_id"],c["arguments"]["version"]),i+1)
    for (c,p) in edges:
        k=rel[nf[c]]; tim[k]["edges"]+=1
        if (c,p) in where and c in checked: d=where[(c,p)]-checked[c]; tim[k]["same session" if d==0 else "stated later" if d>0 else "stated earlier"]+=1
    lt={x["live_id"]:x for x in g["lives"]}
    for l in L:
        st=g["states"].get(str(l["checkpoint"])); C["requests"]+=1
        for c in lt[l["live_id"]]["candidates"]:
            v=(c["object_id"],c["version"]); own=lambda q: g["states"][str(l["checkpoint"])][q[0]][str(q[1])]["own"]
            def dist(q,seen=0):
                if not own(q): return 0
                ds=[x for x in (dist(p) for p in par.get(q,[])) if x is not None]; return 1+min(ds) if ds else None
            try: d=dist(v)
            except KeyError as e: bad.append((w,l["live_id"],v,"no state",str(e))); continue
            C["candidates"]+=1; T["distance",str(d)]+=1
            if (d is None)!=c["truth"] or d!=c["distance"]: bad.append((w,l["live_id"],v,d,c))
print("sessions per world",min(sess),max(sess),"characters of history",min(chars),max(chars)); print(dict(C)); print("distance",dict(T)); print("disagreements with recomputed truth",len(bad),bad[:3]); print("timing",{k:dict(v) for k,v in tim.items()}); print("session kinds",dict(kinds)); print("families",dict(fam))
print("oracle",json.dumps(O)[:400])
