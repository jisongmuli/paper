"""Checks the public solve/verify interface and both mathematical certificate scopes."""
from copy import deepcopy
from fractions import Fraction
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/"stage2"))
from extract import Graph,Node,solve,validate_proof,validate_witness,read_price,class_simple

def rejected(action):
    try:action()
    except ValueError:return
    raise AssertionError("incorrect certificate accepted")

def cli(*args,ok=True):
    r=subprocess.run([sys.executable,str(ROOT/"stage2/cli.py"),*map(str,args)],capture_output=True,text=True)
    if (r.returncode==0)!=ok:raise AssertionError((args,r.stdout,r.stderr))
    return r.stdout

def check():
    passed=[]
    with TemporaryDirectory() as temp:
        folder=Path(temp);f=ROOT/"v2/fixtures"; result=folder/"result.json"
        for mode in ([],["--proof"]):
            cli("solve",f/"rational.json","--decomposition",f/"rational-td.json","--out",result,*mode)
            cli("verify",f/"rational.json",result)
            obj=json.loads(result.read_text())
            assert read_price(obj["witness"]["cost"])==Fraction(1,2**7400)+Fraction(1,5**3200)
            passed.append("4465-digit reduced denominator: "+("full" if mode else "compact"))
        result.write_text(json.dumps(obj,sort_keys=True))
        cli("verify",f/"rational.json",result);passed.append("field-order invariance")
        proof=obj["statistics"]["proof"]; assert proof["kind"]=="optimal"
        for label,alter in [
          ("missing leaf",lambda p:p["tables"][0].clear()),
          ("duplicate key",lambda p:p["tables"][0].append(p["tables"][0][0])),
          ("wrong table price",lambda p:p["tables"][-1][0].__setitem__(2,"0")),
          ("altered normalized bag",lambda p:p["nice_decomposition"][0]["bag"].append(0)),
          ("wrong witness price",lambda p:p["witness"].update(cost="0"))]:
            obj2=deepcopy(obj);alter(obj2["statistics"]["proof"]);obj2["witness"]=obj2["statistics"]["proof"]["witness"]
            result.write_text(json.dumps(obj2));cli("verify",f/"rational.json",result,ok=False);passed.append("reject "+label)
        revisit=json.loads((ROOT/"v2-output/revisit.json").read_text())
        graphpath=folder/"cyclic.json";graphpath.write_text(json.dumps(revisit["graph"]))
        cli("solve",graphpath,ok=False)
        cli("solve",graphpath,"--scope","simple","--proof","--out",result)
        cli("verify",graphpath,result,"--scope","simple"); cli("verify",graphpath,result,ok=False)
        passed.append("simple infeasibility certificate and global domain rejection")
        other=json.loads(result.read_text()); other["statistics"]["proof"]["tables"][0]=[]
        result.write_text(json.dumps(other));cli("verify",graphpath,result,"--scope","simple",ok=False)
        passed.append("reject damaged simple infeasibility table")
    # One pure operator depends directly on two different effects and repeats one input.
    nodes=[Node(0,"Arg",()),Node(1,"advance",(0,)),Node(2,"combine",(0,1,0)),Node(3,"root",(1,2))]
    g=Graph([True,True,False,True],nodes,3)
    for scope in ("global","simple"):
        other=Graph(g.effectful,nodes,3,scope=scope);cert,stats=solve(other,with_tables=True)
        assert validate_witness(other,cert)==4 and class_simple(other,cert)
        validate_proof(other,stats["proof"])
    passed.append("pure multiple direct effects with repeated positions")
    g=Graph([True,True,False,True],nodes[:-1]+[Node(3,"root",(0,2))],3)
    cert,stats=solve(g,with_tables=True);assert cert is None;validate_proof(g,stats["proof"])
    passed.append("foreign direct effect makes multi-input pure use unsafe")
    # Occurrence-specific legal short witness and suboptimal full witness, from the independent review.
    g=Graph([True,False,True,True,True],[Node(c,s,tuple(a),Fraction(w)) for c,s,a,w in
         [(0,"Arg",[],0),(1,"constant",[],"7/3"),(1,"project",[3],0),(2,"early",[0,1],1),
          (3,"lateA",[2],1),(3,"lateB",[2],3),(4,"finish",[3,1,1],1)]],4)
    base={"version":1,"kind":"feasible","cost":"16/3","root":5,"statewalk":[0,2,3,5],
          "nodes":[{"enode":i,"children":c} for i,c in [(0,[]),(1,[]),(3,[0,1]),(4,[2]),(2,[3]),(6,[3,1,4])]]}
    assert validate_witness(g,base)==Fraction(16,3)
    costly=deepcopy(base);costly["nodes"][3]["enode"]=5;costly["cost"]="22/3"
    assert validate_witness(g,costly)==Fraction(22,3)
    _,stats=solve(g,with_tables=True);stats["proof"]["witness"]=costly
    rejected(lambda:validate_proof(g,stats["proof"]));passed.append("safe split choices and feasible suboptimal short certificate")
    for label,alter in [("false walk",lambda b:b.update(statewalk=[0,3,5])),
                        ("bad cost",lambda b:b.update(cost="17/3")),
                        ("duplicate term",lambda b:b["nodes"].append(b["nodes"][1])),
                        ("unreachable term",lambda b:b["nodes"][5].update(children=[3,1,1])),
                        ("forward reference",lambda b:b["nodes"][5].update(children=[3,5,1]))]:
        b=deepcopy(base);alter(b);rejected(lambda:validate_witness(g,b));passed.append("reject "+label)
    (ROOT/"v2-output/regressions.json").write_text(json.dumps(passed,indent=2)+"\n")
    print("v2 certificate and boundary regression groups:",len(passed),"PASS")
if __name__=="__main__":check()

