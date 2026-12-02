"""Finite BFS quotient and bounded Z3 check for the four-class revisit obstruction."""
from collections import deque
from pathlib import Path
import json
import sys
import z3
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"stage2"))
from extract import Graph,Node,solve,validate_witness,validate_proof,class_simple

def reachable(simple):
    # Future tests in this instance inspect only tail and presence of B for P(B).
    todo=deque([(0,(0,))]);visited=set()
    while todo:
        tail,path=todo.popleft()
        if tail==3:return list(path)
        key=tail,frozenset(path)
        if key in visited:continue
        visited.add(key)
        options=[1] if tail==0 else [0]
        if tail==0 and 1 in path:options.append(3)
        for x in options:
            if not simple or x not in path:todo.append((x,path+(x,)))
    return None

def smt(length,simple):
    s=z3.Solver();walk=[z3.Int(f"s{i}") for i in range(length)]
    s.add(walk[0]==0,walk[-1]==3)
    for i in range(1,length):
        a,b=walk[i-1:i+1]
        s.add(z3.Or(z3.And(a==0,b==1),z3.And(a==1,b==0),
                    z3.And(a==0,b==3,z3.Or(*[v==1 for v in walk[:i]]))))
    if simple:s.add(z3.Distinct(*walk))
    return str(s.check())

def check():
    g=Graph([True,True,False,True],
            [Node(0,"Arg",()), Node(1,"read",(0,)),Node(0,"state",(1,)),
             Node(2,"value",(1,)),Node(3,"finish",(0,2))],3,scope="simple")
    dag={"kind":"feasible","version":1,"nodes":[{"enode":i,"children":cs} for i,cs in enumerate([[],[0],[1],[1],[2,3]])],
         "root":4,"cost":"5","statewalk":[0,1,2,4]}
    assert validate_witness(g,dag)==5 and not class_simple(g,dag)
    simple,report=solve(g,with_tables=True)
    assert simple is None
    validate_proof(g,report["proof"])
    full=reachable(False); restricted=reachable(True)
    checks={str(k):{"simple":smt(k,True),"unrestricted":smt(k,False)} for k in range(1,5)}
    assert full==[0,1,0,3] and restricted is None and all(v["simple"]=="unsat" for v in checks.values())
    assert [v["unrestricted"] for v in checks.values()]==["unsat"]*3+["sat"]
    dest=ROOT/"v2-output";dest.mkdir(exist_ok=True)
    (dest/"revisit.json").write_text(json.dumps({"graph":g.to_dict(),"simple_proof":report["proof"],"original_witness":dag,
         "unrestricted_bfs":full,"simple_bfs":restricted,"z3":checks},indent=2)+"\n")
    print("revisit: unrestricted cost 5; simple infeasible; BFS, Z3 and full DP certificate agree")
if __name__=="__main__":check()

