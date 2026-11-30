"""Mede a cobertura de linhas do backend sem dependências externas.

Uso (na raiz do repositório):  python scripts/cobertura.py
Executa toda a suíte do backend com um rastreador (sys.settrace) e conta, para
cada módulo de backend/app, as linhas executáveis que rodaram ao menos uma vez.
O módulo demo_ia.py (demonstração de linha de comando do assistente, usada
pelo scripts/testar-ia.*) é exibido, mas fica fora do total "sem demo".
"""
import os
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend"))
import sys
sys.path.insert(0, os.getcwd())
import unittest, types, threading
APP=os.path.abspath("app")
hits={}
def tracer(frame, event, arg):
    f=frame.f_code.co_filename
    if not f.startswith(APP): return None
    def local(fr, ev, a):
        if ev=="line": hits.setdefault(fr.f_code.co_filename,set()).add(fr.f_lineno)
        return local
    hits.setdefault(f,set()).add(frame.f_lineno)
    return local
sys.settrace(tracer); threading.settrace(tracer)
suite=unittest.defaultTestLoader.discover("tests", top_level_dir=".")
r=unittest.TextTestRunner(stream=open(os.devnull,"w")).run(suite)
sys.settrace(None)
def linhas(path):
    src=open(path).read(); code=compile(src,path,"exec"); out=set()
    def walk(c):
        for _,_,l in c.co_lines():
            if l: out.add(l)
        for k in c.co_consts:
            if isinstance(k,types.CodeType): walk(k)
    walk(code)
    # remove docstring-only / def lines executed at import are counted fine
    return out
tot=cov=0
print("testes:",r.testsRun,"falhas:",len(r.failures)+len(r.errors),"ignorados:",len(r.skipped))
for fn in sorted(os.listdir(APP)):
    if not fn.endswith(".py"): continue
    p=os.path.join(APP,fn); ex=linhas(p); h=hits.get(p,set())&ex
    tot+=len(ex); cov+=len(h)
    print(f"{fn:16s} {len(h):5d}/{len(ex):5d} {100*len(h)/max(1,len(ex)):5.1f}%")
print(f"TOTAL            {cov:5d}/{tot:5d} {100*cov/tot:5.1f}%")
demo=os.path.join(APP,"demo_ia.py")
if os.path.exists(demo):
    ex=linhas(demo); h=hits.get(demo,set())&ex
    print(f"TOTAL sem demo   {cov-len(h):5d}/{tot-len(ex):5d} {100*(cov-len(h))/(tot-len(ex)):5.1f}%")
