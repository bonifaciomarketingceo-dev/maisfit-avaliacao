import json,re,datetime as dt
def carregar(path):
    d=json.load(open(path))
    if 'content' in d: d=d['content']
    tabs={}
    for s in d['sheets']:
        t=s['properties']['title']; rows=[]
        for b in s.get('data',[]):
            for r in b.get('rowData',[]):
                rows.append([ (v.get('formattedValue') or '') for v in r.get('values',[])])
        tabs[t]=rows
    return tabs
def num(s):
    s=str(s).strip()
    if s in ('','-'): return 0.0
    s=s.replace('R$','').replace(' ','').replace('\xa0','')
    neg=s.startswith('-') or s.startswith('(')
    s=s.strip('-()')
    if ',' in s: s=s.replace('.','').replace(',','.')
    try: v=float(s)
    except: return 0.0
    return -v if neg else v
def data(s):
    s=str(s).strip()
    m=re.match(r'(\d{1,2})/(\d{1,2})/(\d{4})$',s)
    if not m: return None
    a,b,y=map(int,m.groups())
    try: return dt.date(y,b,a)
    except: return None
def linhas(tab):
    out=[]
    for i,r in enumerate(tab):
        r=r+['']*(11-len(r))
        if i<8: continue
        if r[2] not in ('RECEITA','CUSTO FIXO','DESPESA VARIÁVEL'): continue
        out.append(dict(row=i+1,venc=data(r[0]),vendaS=r[1],tipo=r[2],cat=r[3],forn=r[4],desc=r[5],forma=r[6].upper(),status=r[7].upper(),pag=data(r[8]),valor=num(r[9]),obs=r[10]))
    return out
