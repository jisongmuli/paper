"""Root-closed constant-width separation. Validate the bags against Graph's actual incidences."""
from collections import defaultdict
from pathlib import Path
import json
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"stage2"))
from extract import Graph, Node, valid_tree

def build(m, robust):
    classes={}; types=[]; nodes=[]; names=[]
    def cls(label,effect):
        classes[label]=len(types); types.append(effect)
        return label
    def node(label,owner,symbol,*args):
        names.append(label)
        nodes.append(Node(classes[owner],symbol,tuple(classes[c] for c in args)))
        return label
    arg=cls("arg",True); tail=cls("s0",True)
    node("argN",arg,"Arg"); node("initial",tail,"arg.state",arg)
    stages=[]; totals=[]
    for i in range(m):
        end=cls(f"s{i+1}",True); branches=[]
        for b in (0,1):
            key=f"{i}.{b}"
            r=cls("r"+key,True); p=cls("p"+key,False)
            rd=node("read"+key,r,"read"+key,tail)
            st=node("state"+key,end,"state",r)
            proj=node("proj"+key,p,"value",r)
            branches.append((r,p,rd,st,proj))
        q=None
        if robust:
            q=cls(f"q{i}",False); totals.append(q)
            for b in (0,1):
                node(f"erase{i}.{b}",q,"erase",branches[b][1])
        stages.append((tail,end,branches,q)); tail=end
    if robust:
        root=cls("root",True);node("final",root,"finish",tail,*totals)
    else: root=tail
    g=Graph(types,nodes,classes[root])
    nids={name:len(types)+i for i,name in enumerate(names)}
    ports={}; pos=len(types)+len(nodes)
    for name,n in zip(names,nodes):
        for j in range(len(n.args)):
            ports[name,j]=pos;pos+=1
    bags=[];edges=[]
    def bag(vertices,parent=None):
        n=len(bags);bags.append(set(vertices))
        if parent is not None:edges.append((parent,n))
        return n
    hub=[nids["final"]] if robust else []
    base=[nids["argN"],classes[arg],ports["initial",0],nids["initial"],classes["s0"]]
    last=None
    for x,y in zip(base,base[1:]):last=bag([x,y,*hub],last)
    for i,(start,end,branches,q) in enumerate(stages):
        anchor=[*hub,classes[q]] if robust else []
        paths=[[ports[rd,0],nids[rd],classes[r],ports[st,0],nids[st]] for r,p,rd,st,proj in branches]
        rest=paths[0]+[classes[end]]+paths[1][::-1]
        stagebags=[]
        for u,v in zip(rest,rest[1:]):
            last=bag([classes[start],u,v,*anchor],last);stagebags.append(last)
        last=next(b for b in stagebags if classes[end] in bags[b])
        for bit,(r,p,rd,st,proj) in enumerate(branches):
            leaf=next(b for b in stagebags if classes[r] in bags[b])
            path=[classes[r],ports[proj,0],nids[proj],classes[p]]
            for u,v in zip(path,path[1:]):leaf=bag([u,v,*anchor],leaf)
            if robust:
                er=f"erase{i}.{bit}"
                leaf=bag([classes[p],ports[er,0],classes[q]],leaf)
                bag([ports[er,0],nids[er],classes[q]],leaf)
        if robust:bag([classes[q],ports["final",i+1],*hub],stagebags[0])
    if robust:
        last=bag([classes[tail],ports["final",0],*hub],last)
        bag([classes[root],*hub],last)
    valid_tree(g,bags,edges)
    return g,bags,edges

def closure(g):
    live=set();stack=[g.root]
    while stack:
        c=stack.pop()
        if c in live:continue
        live.add(c)
        for i in g.members[c]:stack.extend(g.nodes[i].args)
    return live

def keys(g,live):
    # Every pure node in these two grammars is a unary projection or erasure.
    # Compute pure closure of each concrete effect's class through all such rules.
    pure=defaultdict(set);nexts=defaultdict(list)
    for n in g.nodes:
        if n.owner not in live:continue
        if not g.effectful[n.owner]:
            assert len(n.args)==1
            pure[n.args[0]].add(n.owner)
        elif n.symbol!="Arg":
            state,=[c for c in n.args if g.effectful[c]]
            needed=sum(1<<c for c in set(n.args) if not g.effectful[c])
            nexts[state].append((n.owner,needed))
    unlock={}
    for c in live:
        if g.effectful[c]:
            seen=set();todo=list(pure[c])
            while todo:
                q=todo.pop()
                if q not in seen:seen.add(q);todo.extend(pure[q])
            unlock[c]=sum(1<<q for q in seen)
    start=next(n.owner for n in g.nodes if n.symbol=="Arg")
    frontier=[(start,unlock[start])];states=defaultdict(set)
    while frontier:
        c,available=frontier.pop()
        if available in states[c]:continue
        states[c].add(available)
        frontier.extend((q,available|unlock[q]) for q,needed in nexts[c] if available&needed==needed)
    return len(states[g.root]),max(map(len,states.values()))

def check():
    out=[]
    for m in (4,8,16):
        old,_,_=build(m,False)
        g,bags,edges=build(m,True)
        live=closure(g)
        assert live==set(range(g.class_count))
        before=keys(old,set(range(old.class_count)));after=keys(old,closure(old))
        root,maximum=keys(g,live)
        assert before==(2**m,2**m) and after==(1,1) and root==maximum==2**m
        assert len(g.incidence)==8+23*m and len(g.edge_rules)==7+26*m
        row={"m":m,"legacy_full_sww":before[1],"legacy_pruned_sww":after[1],"classes":g.class_count,
             "live_classes":len(live),"vertices":len(g.incidence),"edges":len(g.edge_rules),"supplied_width":max(map(len,bags))-1,
             "root_keys_after_pruning":root,"sww_after_pruning":maximum,
             "decomposition":{"bags":[sorted(b) for b in bags],"edges":edges}}
        assert row["supplied_width"]==4
        out.append(row)
        print("pruned separation",m,row["vertices"],row["edges"],4,root)
    dest=ROOT/"v2-output";dest.mkdir(exist_ok=True)
    (dest/"separation.json").write_text(json.dumps(out)+"\n")
if __name__=="__main__":check()

