"""Does each annotated RECON entry state the fact that the released graph assigns to it? Reads the dataset only, no model output.

python3 narrated.py DATASET_FOLDER/
"""
import json,glob,re,collections
import sys
root=sys.argv[1]; flag=json.load(open(root+"flagged_questions.json"))["results"]
H=re.compile(r"^\[Day \d+, \d\d:\d\d\]",re.M)
stop=set("the a an of and or to in on at for by with that this is was were are any all from be been his her its their as it which not no after before".split())
W=lambda s:{w[:6] for w in re.findall(r"[a-z0-9]{3,}",s.lower())}-stop
num=lambda e:int(re.sub(r"\D","",e))
def facts(s):
    """entry number -> texts the graph says it states"""
    f=collections.defaultdict(list)
    for k,v in s.items():
        if not isinstance(v,list): continue
        for x in v:
            if not isinstance(x,dict): continue
            for l in x.get("links",[]) or []: f[num(l["entry_id"])].append(("chain",l["description"]))
            if "conclusions_invalidated" in x and x.get("trigger_entry_id"): f[num(x["trigger_entry_id"])].append(("notice"," ".join(x["conclusions_invalidated"])))
            for p,y in x.items():
                if isinstance(y,dict) and "statement_entry_id" in y: f[num(y["statement_entry_id"])].append(("statement",y.get("claim") or y.get("opinion") or ""))
                if isinstance(y,dict) and "evidence_entry_id" in y: f[num(y["evidence_entry_id"])].append(("corroboration",y.get("reason") or y.get("finding") or ""))
            if "original_entry_id" in x: f[num(x["original_entry_id"])].append(("original",x["original_finding"])); f[num(x["revision_entry_id"])].append(("revision",x["revised_finding"]))
    return f
if __name__=="__main__":
    S=collections.defaultdict(list); ph=collections.Counter(); av=collections.defaultdict(collections.Counter); alls=collections.Counter(); nofact=collections.Counter(); keys=collections.Counter()
    for d in sorted(glob.glob(root+"*/case_*")):
        case=d.split("dataset/")[1]; dom=case.split("/")[0]; s=json.load(open(d+"/skeleton.json")); t=open(d+"/case_file.txt").read(); m=list(H.finditer(t)); T=[t[a.start():(m[i+1].start() if i+1<len(m) else len(t))] for i,a in enumerate(m)]
        f=facts(s)
        for n,v in f.items():
            for k,x in v:
                w=W(x); c=len(w&W(T[n-1]))/max(1,len(w)); S[k,dom].append(c)
                if k=="chain": ph[dom,"placeholder" if re.search(r"investigative sequence",T[n-1],re.I) else "other"]+=1
        for q in json.load(open(d+"/questions.json")):
            r=q["required_entries"]
            if q["type"] not in("chain_reconstruction","cascade_propagation","source_conflict") or q["format"]=="freeform" or flag[q["id"]]["flagged"] or not r or not all(re.fullmatch(r"log_\d+",e) for e in r): continue
            alls[q["type"],dom]+=1; cov=[]
            for e in r:
                c=[len(W(x)&W(T[num(e)-1]))/max(1,len(W(x))) for _,x in f.get(num(e),[])]
                if not c: nofact[q["type"],dom]+=1
                cov.append(max(c) if c else -1)
            av[q["type"]][case]+= min(cov)>=.5
    for k,v in sorted(S.items()): v.sort(); print(k,"entries",len(v),"mean share of the fact's words in the text %.2f"%(sum(v)/len(v)),"median %.2f"%v[len(v)//2],"at least half %.2f"%(sum(x>=.5 for x in v)/len(v)))
    print("chain entries",dict(ph)); print("eligible",dict(alls)); print("references without a listed fact",dict(nofact))
    for k,v in av.items(): print(k,"questions whose every reference states its fact:",sum(v.values()),dict(v))
