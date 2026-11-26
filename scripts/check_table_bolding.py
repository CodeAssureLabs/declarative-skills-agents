import re, sys
tex=open('declarative.tex').read()

def body(label):
    i=tex.index('\\label{%s}'%label)
    a=tex.index('\\toprule',i); b=tex.index('\\bottomrule',a)
    return tex[a:b]

def rows(label):
    out=[]
    for ln in body(label).split('\\\\'):
        ln=ln.strip()
        if not ln or ln.startswith('\\toprule') or 'Model &' in ln or ln.startswith('%'): continue
        ln=ln.replace('\\midrule','').replace('\\toprule','').strip()
        if not ln: continue
        cells=[c.strip() for c in ln.split('&')]
        if len(cells)<2: continue
        out.append(cells)
    return out

def num(c):
    if c is None: return None
    t=c
    t=re.sub(r'\\phantom\{[^}]*\}','',t)      # drop \phantom{...} BEFORE brace stripping
    t=t.replace('\\textbf{','')
    t=t.replace('}','').replace('\\%','').replace('\\$','').replace('$','').strip()
    m=re.match(r'^-?\d+\.?\d*',t)
    return float(m.group()) if m else None

def isb(c): return '\\textbf{' in (c or '')

problems=[]
def check(label, groups, colidx, mode, colname):
    """groups: list of list-of-rows. mode 'min' or 'max'."""
    for gi,g in enumerate(groups):
        vals=[(r,num(r[colidx])) for r in g if num(r[colidx]) is not None]
        if not vals: continue
        best=(min if mode=='min' else max)(v for _,v in vals)
        want={id(r) for r,v in vals if abs(v-best)<1e-9}
        got={id(r) for r,v in vals if isb(r[colidx])}
        # rows with no parsable number but bolded (e.g. n.r.) ignored
        if want!=got:
            wnames=[r[0]+'/'+(r[1] if len(r)>1 else '') for r,v in vals if id(r) in want]
            gnames=[r[0]+'/'+(r[1] if len(r)>1 else '') for r,v in vals if id(r) in got]
            problems.append(f"{label} [{colname}] block {gi+1}: should bold {wnames} (best={best}), actually bold {gnames}")

def blocks_of(label, n):
    r=rows(label); return [r[i:i+n] for i in range(0,len(r),n)]

# ---- Table 4 & 5: blocks of 3 (one model). Pass1 idx3 max, DBMatch idx6 max, Cost idx7 min
for lbl in ('tab:scaling','tab:scaling-embedding'):
    gs=blocks_of(lbl,3)
    # columns are now: Model, Agent, Pass1, 95% CI, DB Match, Cost/Task
    check(lbl,gs,2,'max','Pass1'); check(lbl,gs,4,'max','DBMatch'); check(lbl,gs,5,'min','Cost')
# ---- Table 6: each row is its own group, best of cols 2,3,4 (max)
r6=rows('tab:actions')
for row in r6:
    vals=[(i,num(row[i])) for i in (2,3,4)]
    best=max(v for _,v in vals)
    want={i for i,v in vals if abs(v-best)<1e-9}; got={i for i,_ in vals if isb(row[i])}
    if want!=got: problems.append(f"tab:actions row {row[0]}/{row[1]}: should bold cols {sorted(want)}, bold {sorted(got)}")
# ---- Table 7: blocks of 3, cols 3,4,5 min
gs=blocks_of('tab:safety',3)
for ci,cn in ((3,'Unauth'),(4,'Over-retry'),(5,'Pre-verify')): check('tab:safety',gs,ci,'min',cn)
# ---- Table 8: each row: min over cols 2,3,4
for row in rows('tab:compliance-paired'):
    vals=[(i,num(row[i])) for i in (2,3,4) if num(row[i]) is not None]
    best=min(v for _,v in vals)
    want={i for i,v in vals if abs(v-best)<1e-9}; got={i for i,_ in vals if isb(row[i])}
    if want!=got: problems.append(f"tab:compliance-paired row {row[0]}/{row[1]}: should bold {sorted(want)}, bold {sorted(got)}")

print("PROBLEMS:" if problems else "All bolding consistent with the stated rules.")
for p in problems: print("  -",p)

# ---- Table 9 (gate): whole table one group; Unauth min, Pass1 max, Cost min
g=[rows('tab:gate')]
check('tab:gate',g,2,'min','Unauth'); check('tab:gate',g,3,'max','Pass1'); check('tab:gate',g,4,'min','Cost')
# ---- Table 11 (capfloor): two blocks split on the \multicolumn header rows
r=[x for x in rows('tab:capfloor')]
b1=[x for x in r if x[0].startswith(('LFM','Granite','Gemma'))]
b2=[x for x in r if x[0].startswith(('Haiku','Gemini','DeepSeek'))]
for gi,g in ((1,[b1]),(2,[b2])):
    check(f'tab:capfloor b{gi}',g,3,'max','Pass1')
    check(f'tab:capfloor b{gi}',g,4,'max','Writes/task')
    check(f'tab:capfloor b{gi}',g,5,'max','Verify')
    check(f'tab:capfloor b{gi}',g,6,'min','Infra')
# ---- Table 1: per column max over cols 2..6
r1=rows('tab:tauk-baselines')
r1=[x for x in r1 if len(x)>=7 and not x[0].startswith('\\')]
for ci,cn in ((2,'Gold'),(3,'text-emb'),(4,'qwen-emb'),(5,'BM25'),(6,'Terminal')):
    check('tab:tauk-baselines',[r1],ci,'max',cn)

print()
print("FINAL:" , "problems remain" if problems else "every table consistent with its stated bolding rule")
for p_ in problems: print("  -",p_)
