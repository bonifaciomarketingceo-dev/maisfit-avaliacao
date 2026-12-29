#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_catraca.py  (Mais Fit)
Le os relatorios de ACESSOS da catraca na pasta ENTRADA do Drive (Excel ou PDF),
monta os dados da catraca (por dia) e injeta as chaves "catraca" e "catracaMeta"
no dados.json do repositorio (que o robo da avaliacao ja gerou).

Roda no GitHub Actions depois do publish.yml. Usa a mesma conta de servico (GOOGLE_SA_KEY).
NAO mexe na avaliacao: so acrescenta as chaves da catraca no dados.json.

>>> MUDANCA 04/11/2026 (destrava a virada de mes) <<<
- O mes/ano NAO e mais chumbado. E detectado automaticamente pelo relatorio de dia
  unico MAIS RECENTE da ENTRADA (detect_target_ym).
- A base estimada dos dias 01-13 (SEED_0113) e a meta embutida so valem para OUTUBRO/2026.
  Em qualquer outro mes o dia a dia comeca vazio e vem so dos relatorios oficiais.
- O historico de dias oficiais (catraca_hist.json) passa a guardar o mes de referencia
  ("ym"), pra NAO misturar o dia 14 de outubro com o dia 14 de novembro. Quando o mes
  vira, o historico comeca limpo automaticamente.

Modo teste local:  python3 build_catraca.py --local <pasta_com_relatorios> [dados.json]
"""
import os, sys, io, re, json, datetime, unicodedata, hashlib

ENTRADA_FOLDER_ID = "1WDVNwprb6h9z_WhxhtGXFG6JlTJySiw9"  # pasta ENTRADA (mesma da avaliacao)
MES = None          # detectado automaticamente em main() (mes do relatorio mais recente)
ANO = None          # detectado automaticamente em main()
DADOS_PATH = "dados.json"
LAST_SEEN_PATH = "last_seen.json"   # memoria do ultimo dia de cada aluno (fica no repo)
REGRA_KEY = "__regra__"; REGRA_VAL = "autorizado_conta_v2"   # marca da regra na memoria
HIST_PATH = "catraca_hist.json"     # historico dos dias oficiais (14+); arquivo proprio que o
                                    # publish.yml da avaliacao NAO sobrescreve (so o dados.json e sobrescrito)

SEED = json.loads(r"""{"seed":{"1":{"rot":"01/10/2026 &middot; Quinta-feira","uni":307,"pass":713,"med":"2,3","pico":"19h","perfil":[["Plano não informado na catraca",255],["Plano Família",26],["Autorizado (Xeú)",15],["Anual/Recorrente",6],["Ex-Cross",5]],"horas":{"5":45,"6":44,"7":59,"8":57,"9":61,"10":26,"11":35,"12":22,"13":16,"14":19,"15":31,"16":44,"17":52,"18":58,"19":75,"20":53,"21":16,"22":0,"23":0}},"2":{"rot":"02/10/2026 &middot; Sexta-feira","uni":269,"pass":631,"med":"2,3","pico":"18h","perfil":[["Plano não informado na catraca",222],["Plano Família",21],["Anual/Recorrente",12],["Autorizado (Xeú)",9],["Ex-Cross",5]],"horas":{"5":47,"6":51,"7":62,"8":43,"9":43,"10":19,"11":39,"12":21,"13":19,"14":14,"15":26,"16":36,"17":55,"18":68,"19":45,"20":33,"21":10,"22":0,"23":0}},"3":{"rot":"03/10/2026 &middot; Sábado","uni":81,"pass":190,"med":"2,3","pico":"11h","perfil":[["Plano não informado na catraca",64],["Autorizado (Xeú)",6],["Anual/Recorrente",5],["Plano Família",4],["Ex-Cross",2]],"horas":{"5":0,"6":1,"7":10,"8":30,"9":41,"10":49,"11":56,"12":0,"13":0,"14":0,"15":0,"16":0,"17":1,"18":2,"19":0,"20":0,"21":0,"22":0,"23":0}},"4":{"rot":"04/10/2026 &middot; Domingo","uni":50,"pass":94,"med":"1,9","pico":"10h","perfil":[["Plano não informado na catraca",40],["Autorizado (Xeú)",6],["Plano Família",2],["Anual/Recorrente",2]],"horas":{"5":0,"6":1,"7":0,"8":16,"9":24,"10":32,"11":21,"12":0,"13":0,"14":0,"15":0,"16":0,"17":0,"18":0,"19":0,"20":0,"21":0,"22":0,"23":0}},"5":{"rot":"05/10/2026 &middot; Segunda-feira","uni":328,"pass":770,"med":"2,3","pico":"18h","perfil":[["Plano não informado na catraca",279],["Plano Família",20],["Anual/Recorrente",11],["Autorizado (Xeú)",10],["Ex-Cross",8]],"horas":{"5":38,"6":37,"7":55,"8":36,"9":38,"10":37,"11":35,"12":42,"13":26,"14":23,"15":43,"16":39,"17":68,"18":86,"19":73,"20":63,"21":31,"22":0,"23":0}},"6":{"rot":"06/10/2026 &middot; Terça-feira","uni":346,"pass":790,"med":"2,3","pico":"18h","perfil":[["Plano não informado na catraca",289],["Plano Família",28],["Autorizado (Xeú)",15],["Ex-Cross",7],["Anual/Recorrente",7]],"horas":{"5":51,"6":73,"7":60,"8":49,"9":39,"10":19,"11":39,"12":31,"13":18,"14":21,"15":41,"16":40,"17":70,"18":96,"19":70,"20":42,"21":31,"22":0,"23":0}},"7":{"rot":"07/10/2026 &middot; Quarta-feira","uni":323,"pass":791,"med":"2,4","pico":"18h","perfil":[["Plano não informado na catraca",267],["Plano Família",27],["Autorizado (Xeú)",12],["Anual/Recorrente",10],["Ex-Cross",7]],"horas":{"5":50,"6":50,"7":64,"8":42,"9":53,"10":31,"11":34,"12":26,"13":29,"14":40,"15":51,"16":46,"17":62,"18":73,"19":57,"20":68,"21":15,"22":0,"23":0}},"8":{"rot":"08/10/2026 &middot; Quinta-feira","uni":313,"pass":716,"med":"2,3","pico":"18h","perfil":[["Plano não informado na catraca",260],["Plano Família",24],["Autorizado (Xeú)",12],["Anual/Recorrente",9],["Ex-Cross",8]],"horas":{"5":43,"6":50,"7":63,"8":38,"9":39,"10":40,"11":41,"12":35,"13":30,"14":17,"15":47,"16":41,"17":57,"18":64,"19":47,"20":41,"21":23,"22":0,"23":0}},"9":{"rot":"09/10/2026 &middot; Sexta-feira","uni":239,"pass":517,"med":"2,2","pico":"17h","perfil":[["Plano não informado na catraca",194],["Plano Família",15],["Autorizado (Xeú)",15],["Anual/Recorrente",9],["Ex-Cross",6]],"horas":{"5":32,"6":41,"7":55,"8":51,"9":24,"10":28,"11":25,"12":21,"13":11,"14":12,"15":20,"16":43,"17":57,"18":42,"19":32,"20":20,"21":3,"22":0,"23":0}},"10":{"rot":"10/10/2026 &middot; Sábado","uni":4,"pass":19,"med":"4,8","pico":"6h","perfil":[["Aluno regular",3],["Funcionário/IF",1]],"horas":{"5":1,"6":6,"7":0,"8":0,"9":0,"10":0,"11":2,"12":5,"13":3,"14":0,"15":0,"16":0,"17":2,"18":0,"19":0,"20":0,"21":0,"22":0,"23":0},"incompleto":true},"11":{"rot":"11/10/2026 &middot; Domingo","uni":49,"pass":144,"med":"2,9","pico":"10h","perfil":[["Plano não informado na catraca",38],["Plano Família",7],["Autorizado (Xeú)",3],["Ex-Cross",1]],"horas":{"5":0,"6":0,"7":0,"8":42,"9":30,"10":43,"11":27,"12":2,"13":0,"14":0,"15":0,"16":0,"17":0,"18":0,"19":0,"20":0,"21":0,"22":0,"23":0}},"12":{"rot":"12/10/2026 &middot; Segunda-feira","uni":133,"pass":305,"med":"2,3","pico":"9h","perfil":[["Plano não informado na catraca",106],["Autorizado (Xeú)",12],["Plano Família",10],["Anual/Recorrente",4],["Ex-Cross",1]],"horas":{"5":0,"6":0,"7":6,"8":69,"9":86,"10":73,"11":55,"12":14,"13":2,"14":0,"15":0,"16":0,"17":0,"18":0,"19":0,"20":0,"21":0,"22":0,"23":0}},"13":{"rot":"13/10/2026 &middot; Terça-feira","uni":344,"pass":850,"med":"2,5","pico":"18h","perfil":[["Plano não informado na catraca",285],["Plano Família",23],["Autorizado (Xeú)",15],["Ex-Cross",11],["Anual/Recorrente",10]],"horas":{"5":54,"6":55,"7":62,"8":42,"9":42,"10":23,"11":47,"12":30,"13":22,"14":20,"15":40,"16":44,"17":72,"18":115,"19":71,"20":85,"21":26,"22":0,"23":0}}},"meta":{"p585":584,"sumindo":[530,9,70],"sumindoStatus":"oficial"}}""")
SEED_0113 = SEED["seed"]      # dias 1..13 (estimativa de OUTUBRO/2026) + dia 10 livre
CATMETA   = SEED["meta"]      # p585, sumindo, sumindoStatus (fallback)

WD = ["Segunda-feira","Terça-feira","Quarta-feira","Quinta-feira","Sexta-feira","Sábado","Domingo"]

def _seed_keys():
    # A base 01-13 so existe para Outubro/2026. Em outro mes o dia a dia comeca vazio.
    return set(SEED_0113) if (ANO, MES) == (2026, 10) else set()

# ---------- nomes: normalizacao + membro/nao-membro ----------
def _strip_accents(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))

_MARKER_STOP = {"aut","xeu","x","func","funcionario","autorizado","shell","marcelo","if"}

def _norm_key(raw):
    s = _strip_accents((raw or "").casefold())
    cut = s.find("(")
    if cut != -1: s = s[:cut]
    s = re.sub(r"\s+"," ",s).strip()
    toks = s.split(" ")
    while toks and (toks[-1] in _MARKER_STOP or toks[-1].isdigit()):
        toks.pop()
    return " ".join(toks).strip()

def _display(raw):
    s = raw or ""
    cut = s.find("(")
    if cut != -1: s = s[:cut]
    s = re.sub(r"\s+"," ",s).strip()
    toks = s.split(" ")
    while toks and (_strip_accents(toks[-1].casefold()) in _MARKER_STOP or toks[-1].isdigit()):
        toks.pop()
    return " ".join(toks).strip()

def _is_nonmember(raw):
    r = _strip_accents((raw or "").casefold())
    if "func" in r: return True
    # 15/11 (Xeu): autorizados ("Aut. Xeu") CONTAM como alunos na catraca. Nao sao "nao-membro".
    if "marcelo" in r and "xeu" in r: return True
    if re.search(r"\bshell\b", r): return True
    return False

def _is_junk(key):
    return (not key) or (set(key) <= set("- "))

# ---------- extrair (nome, data) de um relatorio ----------
def parse_excel_named(data):
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True, read_only=True)
    aname = next((s for s in wb.sheetnames if s.startswith("Acessos")), wb.sheetnames[0])
    ws = wb[aname]
    out=[]; header=False
    for r in ws.iter_rows(values_only=True):
        a = r[0] if r else None
        h = r[1] if r and len(r)>1 else None
        if a == "Nome-Completo":
            header=True; continue
        if not header: continue
        if a is None: continue
        name=str(a).strip()
        if not name: continue
        if isinstance(h, datetime.datetime): d=h.date()
        elif isinstance(h, datetime.date): d=h
        else: continue
        out.append((name,d))
    wb.close()
    return out

def parse_pdf_named(data, forced_date):
    out=[]
    try:
        import pdfplumber
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            for pg in pdf.pages:
                for tbl in (pg.extract_tables() or []):
                    for row in tbl:
                        if not row: continue
                        name=row[0]
                        if name is None: continue
                        name=str(name).strip()
                        if not name or name=="Nome-Completo": continue
                        if set(name) <= set("- "): continue
                        out.append((name, forced_date))
    except Exception:
        pass
    return out

def named_rows(name, data):
    if name.lower().endswith(".pdf"):
        day = fn_day(name)          # pula relatorio de PERIODO (sem dia unico)
        if day is None: return []
        return parse_pdf_named(data, datetime.date(ANO, MES, day))
    return parse_excel_named(data)

# ---------- recalcular "alunos sumindo" (membros) ----------
# Baldes medidos a partir do ultimo dia com dado (ref):
#   verde  = veio ha <=6 dias | amarelo = 7 a 9 dias | vermelho = 10+ dias
# REGRA 30/11 (Guilherme): os baldes contam SO quem veio no MES do painel (mesma base do
# cartao "Pessoas unicas no mes"/unicosMes). Assim verde+amarelo+vermelho == unicosMes.
def compute_sumido(reports, prev_last_seen=None, mes_ref=None):
    # PRIVACIDADE: o repo e PUBLICO -> a memoria NAO guarda nome.
    # A chave de cada aluno e um hash do nome normalizado (sem PII).
    people = {}   # hash -> {"last":date, "nonmember":bool}
    if prev_last_seen:
        # REGRA 15/11 (Xeu): autorizados contam como alunos. Memoria gravada com a regra antiga
        # (sem a marca REGRA_KEY) pode ter autorizado marcado como "nao aluno" -> zera essas marcas;
        # funcionarios/shell sao marcados de novo pelos relatorios lidos abaixo.
        regra_nova = (prev_last_seen.get(REGRA_KEY) == REGRA_VAL)
        for k,v in prev_last_seen.items():
            if k == REGRA_KEY: continue
            try:
                people[k] = {"last": datetime.date.fromisoformat(v["last"]),
                             "nonmember": (not v.get("member",True)) if regra_nova else False}
            except Exception:
                pass
    for name, data in reports:
        if not is_catraca_report(name): continue
        try:
            linhas = named_rows(name, data)
        except Exception as e:
            sys.stderr.write("aviso: nomes ignorados (%s): %r\n" % (name, e))
            continue
        for raw, d in linhas:
            key = _norm_key(raw)
            if _is_junk(key): continue
            h = hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]
            nm = _is_nonmember(raw)
            p = people.get(h)
            if p is None:
                people[h] = {"last":d, "nonmember":nm}
            else:
                if d > p["last"]: p["last"]=d
                p["nonmember"] = p["nonmember"] or nm
    if not people:
        return None, None, None
    ref = max(p["last"] for p in people.values())
    g=y=r=0
    for p in people.values():
        if p["nonmember"]: continue
        if mes_ref and (p["last"].year, p["last"].month) != tuple(mes_ref):
            continue   # nao veio no mes do painel -> fora da conta (regra 30/11)
        da = (ref - p["last"]).days
        if da <= 6: g+=1
        elif da <= 9: y+=1
        else: r+=1
    last_seen = {h:{"last":p["last"].isoformat(),"member":(not p["nonmember"])}
                 for h,p in people.items()}
    last_seen[REGRA_KEY] = REGRA_VAL
    return [g,y,r], last_seen, ref

# ---------- parsing de um relatorio (Excel ou PDF) ----------
def parse_excel_bytes(data):
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True)
    per = []
    for ws in wb.worksheets:
        of=None; ts=[]
        for r in ws.iter_rows(values_only=True):
            a = r[0] if r else None
            h = r[1] if r and len(r)>1 else None
            if isinstance(a,str):
                m = re.search(r'total\s*(?:de\s*alunos\s*:?\s*(\d+)|:?\s*(\d+)\s*alunos)', a, re.I)
                if m: of = int(m.group(1) or m.group(2))
            if isinstance(h, datetime.datetime): ts.append(h)
        per.append((of, ts))
    with_total = [p for p in per if p[0] is not None]
    if with_total: return with_total[0]
    return max(per, key=lambda p: len(p[1]), default=(None,[]))

def parse_pdf_bytes(data):
    oficial=None; times=[]
    text=""
    try:
        import pdfplumber
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            for pg in pdf.pages:
                text += (pg.extract_text() or "") + "\n"
    except Exception:
        text = ""
    m = re.search(r'total\s*(?:de)?\s*alunos\s*:?\s*(\d+)', text, re.I)
    if m: oficial = int(m.group(1))
    for mt in re.finditer(r'(\d{1,2})[:h](\d{2})', text):
        hh=int(mt.group(1))
        if 0<=hh<=23: times.append(datetime.datetime(2000,1,1,hh,int(mt.group(2))))
    return oficial, times

def parse_report(name, data):
    low = name.lower()
    if low.endswith(".pdf"): return parse_pdf_bytes(data)
    return parse_excel_bytes(data)

def build_day_entry(date, oficial, times):
    horas = {str(h):0 for h in range(5,24)}
    for t in times:
        if 5<=t.hour<=23: horas[str(t.hour)] += 1
    pico = max(range(5,23), key=lambda h: horas[str(h)]) if times else 0
    passg = len(times)
    med = round(passg/oficial,1) if oficial else 0
    rot = "%02d/%02d/%d &middot; %s" % (date.day, date.month, date.year, WD[date.weekday()])
    return {"rot":rot,"uni":oficial,"pass":passg,"med":str(med).replace('.',','),
            "pico":"%dh"%pico,"perfil":[],"horas":horas,"oficial":True}

def is_catraca_report(name):
    n = name.lower()
    if not n.endswith((".xlsx", ".xlsm", ".pdf")):
        return False                 # so Excel/PDF; outro formato (ex.: .html) nao derruba o robo
    return ("acesso" in n and "catraca" in n) or ("relatorio de acessos" in n)

def fn_day(name):
    # pula relatorio de PERIODO: "(01 a 13-10)" / "01 a 13"
    if re.search(r'\d+\s*a\s*\d+', name): return None
    m = re.search(r'\((\d{1,2})-(\d{1,2})\)', name)     # (DD-MM)
    if m and int(m.group(2)) == MES: return int(m.group(1))
    m = re.search(r'(\d{4})-(\d{2})-(\d{2})', name)      # YYYY-MM-DD
    if m and int(m.group(2)) == MES: return int(m.group(3))
    return None

# ---------- DETECCAO AUTOMATICA do mes/ano alvo ----------
def detect_target_ym(reports):
    """Mes/ano = a MAIOR data entre os relatorios de catraca de DIA UNICO da ENTRADA.
    Ignora relatorios de PERIODO ("NN a NN"). Usa a data do nome (YYYY-MM-DD) e,
    se nao houver, as datas reais de dentro do arquivo. Retorna (ano, mes) ou None."""
    dates = []
    for name, data in reports:
        if not is_catraca_report(name):
            continue
        if re.search(r'\d+\s*a\s*\d+', name):   # relatorio de PERIODO
            continue
        m = re.search(r'(\d{4})-(\d{2})-(\d{2})', name)   # data no nome do arquivo
        if m:
            try:
                dates.append(datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3))))
            except Exception:
                pass
            continue
        # sem data no nome: usa as datas internas (Excel traz datas reais; PDF usa ano 2000 -> ignora)
        try:
            _of, times = parse_report(name, data)
            for t in times:
                if t.year >= 2025:
                    dates.append(t.date())
        except Exception:
            pass
    if not dates:
        return None
    mx = max(dates)
    return (mx.year, mx.month)

# ---------- montar o bloco catraca ----------
def build_catraca(reports, prev_last_seen=None, prev_cat=None):   # reports: list of (name, bytes)
    seed_keys = _seed_keys()
    cat = dict(SEED_0113) if seed_keys else {}    # Outubro: base 01-13; outro mes: vazio
    # mantem os dias oficiais ja calculados antes (mesmo mes), mesmo que o relatorio
    # daquele dia ja tenha saido da ENTRADA (a ENTRADA pode ser esvaziada):
    if prev_cat:
        for k, v in prev_cat.items():
            if k not in seed_keys and isinstance(v, dict) and v.get("oficial"):
                cat[k] = v
    for name, data in reports:
        if not is_catraca_report(name):
            continue
        try:
            oficial, times = parse_report(name, data)
        except Exception as e:
            sys.stderr.write("aviso: relatorio ignorado (%s): %r\n" % (name, e))
            continue
        if oficial is None:
            continue
        dts = sorted(set(t.date() for t in times if t.year == ANO))
        if len(dts) > 1:
            continue                 # relatorio de PERIODO (ex.: 01 a 13) -> a base cobre
        if len(dts) == 1:
            d = dts[0]
        else:
            day = fn_day(name)       # PDF: data vem do nome do arquivo
            if day is None:
                continue
            d = datetime.date(ANO, MES, day)
        if d.month != MES:
            continue
        cat[str(d.day)] = build_day_entry(d, oficial, times)
    oficiais = sum(1 for v in cat.values() if v.get("oficial"))
    meta = dict(CATMETA)   # fallback: ultimo numero real conhecido (seed), ja "oficial"
    last_seen = None
    # ---- RECALCULO AUTOMATICO dos "alunos sumindo" (nomes + ultima visita) ----
    try:
        sm, ls, ref = compute_sumido(reports, prev_last_seen, (ANO, MES))
        if sm is not None:
            meta["sumindo"] = sm
            meta["sumindoStatus"] = "oficial"
            last_seen = ls
    except Exception as e:
        sys.stderr.write("aviso: recalculo do sumido falhou (%r) - mantem ultimo numero\n" % e)
    if oficiais >= 15:
        meta["sumindoStatus"] = "oficial"
    # ---- CARTAO DO MES (15/11): pessoas unicas no mes (alunos + autorizados) + "atualizado ate" ----
    try:
        if last_seen:
            pref = "%04d-%02d" % (ANO, MES)
            meta["unicosMes"] = sum(1 for k, v in last_seen.items()
                                    if k != REGRA_KEY and isinstance(v, dict)
                                    and v.get("member", True) and str(v.get("last", "")).startswith(pref))
        dias_ok = [int(k) for k, v in cat.items() if isinstance(v, dict) and v.get("rot") and not v.get("incompleto")]
        if dias_ok:
            meta["atualizadoAte"] = "%02d/%02d" % (max(dias_ok), MES)
    except Exception as e:
        sys.stderr.write("aviso: cartao do mes falhou (%r)\n" % e)
    return cat, meta, last_seen

# ---------- Google Drive ----------
def drive_service():
    from google.oauth2 import service_account
    from googleapiclient.discovery import build
    info = json.loads(os.environ["GOOGLE_SA_KEY"])
    creds = service_account.Credentials.from_service_account_info(
        info, scopes=["https://www.googleapis.com/auth/drive.readonly"])
    return build("drive","v3",credentials=creds,cache_discovery=False)

CATRACA_ARQUIVO_ID = "1KikZHm5XyqUA-MxWKpiTltKkEyxgVsmn"   # Mais Fit > Catraca (arquivo: AAAA/Mes)

def _list_q(svc, q):
    out=[]; page=None
    while True:
        resp = svc.files().list(q=q, fields="nextPageToken, files(id,name,mimeType)",
                                pageSize=200, pageToken=page).execute()
        out += resp.get("files",[])
        page=resp.get("nextPageToken")
        if not page: break
    return out

def _download(svc, fid):
    from googleapiclient.http import MediaIoBaseDownload
    fh=io.BytesIO()
    dl=MediaIoBaseDownload(fh, svc.files().get_media(fileId=fid))
    done=False
    while not done: _,done = dl.next_chunk()
    return fh.getvalue()

def _eh_arquivo_relatorio(f):
    # so Excel/PDF de verdade (nunca planilha Google, que nao baixa por get_media)
    return is_catraca_report(f["name"]) and not f.get("mimeType","").startswith("application/vnd.google-apps")

def list_entrada(svc):
    """Relatorios da ENTRADA + os ja ARQUIVADOS (Catraca/AAAA/Mes) do MESMO mes do relatorio
    mais recente. Assim nenhum dia se perde se o relatorio for arquivado antes do robo rodar
    (ex.: relatorio de sabado arquivado antes de segunda)."""
    achados = {}
    for f in _list_q(svc, "'%s' in parents and trashed=false" % ENTRADA_FOLDER_ID):
        if _eh_arquivo_relatorio(f): achados[f["id"]] = (f["name"], True)
    try:
        for f in _list_q(svc, "name contains 'catraca' and name contains 'acessos' and trashed=false"):
            if _eh_arquivo_relatorio(f) and f["id"] not in achados:
                achados[f["id"]] = (f["name"], False)
    except Exception as e:
        sys.stderr.write("aviso: busca no arquivo da catraca falhou (%r) - segue so com a ENTRADA\n" % e)
    meses = []
    for nm, _ in achados.values():
        if re.search(r'\d+\s*a\s*\d+', nm): continue          # relatorio de PERIODO
        m = re.search(r'(\d{4})-(\d{2})-(\d{2})', nm)
        if m: meses.append((int(m.group(1)), int(m.group(2))))
    alvo = max(meses) if meses else None
    out = []
    for fid, (nm, na_entrada) in achados.items():
        m = re.search(r'(\d{4})-(\d{2})-\d{2}', nm)
        ym = (int(m.group(1)), int(m.group(2))) if m else None
        if na_entrada or (alvo is not None and ym == alvo):
            try:
                out.append((nm, _download(svc, fid)))
            except Exception as e:
                sys.stderr.write("aviso: nao baixou %s (%r)\n" % (nm, e))
    print("catraca: %d relatorio(s) lidos (ENTRADA + arquivo do mes %s)" % (len(out), alvo))
    return out

# ---------- historico (catraca_hist.json) com mes de referencia ----------
def read_hist():
    """Retorna (ym, dias). Formato novo: {"ym":"AAAA-MM","dias":{...}}.
    Formato antigo (so dias) e tratado como Outubro/2026."""
    if not os.path.exists(HIST_PATH):
        return None, {}
    try:
        raw = json.load(open(HIST_PATH, encoding="utf-8"))
    except Exception:
        return None, {}
    if isinstance(raw, dict) and "dias" in raw:
        return raw.get("ym"), (raw.get("dias") or {})
    if isinstance(raw, dict):
        return "2026-10", raw   # formato antigo = outubro
    return None, {}

def read_meses():
    """Historico congelado dos meses (VIRADA AUTOMATICA, 15/11): {"AAAA-MM": {"catraca":..,"catracaMeta":..}}."""
    try:
        raw = json.load(open(HIST_PATH, encoding="utf-8"))
        m = raw.get("meses") if isinstance(raw, dict) else None
        return m if isinstance(m, dict) else {}
    except Exception:
        return {}

def _ym_anterior(ano, mes):
    return (ano - 1, 12) if mes == 1 else (ano, mes - 1)

def atrasados_mes_anterior(reports, meses):
    """Relatorio do mes ANTERIOR que chegou depois da virada (ex.: dia 30 chegando em 01/12):
    entra no mes certo do historico. So acrescenta dia que ainda nao existe."""
    global MES, ANO
    pa, pm = _ym_anterior(ANO, MES)
    pym = "%04d-%02d" % (pa, pm)
    if pym not in meses: return 0
    ent = meses[pym]; catp = ent.setdefault("catraca", {}); add = 0
    salvo = (ANO, MES); ANO, MES = pa, pm
    try:
        for name, data in reports:
            if not is_catraca_report(name): continue
            try:
                oficial, times = parse_report(name, data)
            except Exception:
                continue
            if oficial is None: continue
            dts = sorted(set(t.date() for t in times if t.year == pa))
            if len(dts) > 1: continue
            if len(dts) == 1: d = dts[0]
            else:
                day = fn_day(name)
                if day is None: continue
                d = datetime.date(pa, pm, day)
            if d.month != pm or str(d.day) in catp: continue
            catp[str(d.day)] = build_day_entry(d, oficial, times); add += 1
        if add:
            dias_ok = [int(k) for k, v in catp.items() if isinstance(v, dict) and v.get("rot") and not v.get("incompleto")]
            if dias_ok: ent.setdefault("catracaMeta", {})["atualizadoAte"] = "%02d/%02d" % (max(dias_ok), pm)
    finally:
        ANO, MES = salvo
    return add

def main():
    global MES, ANO
    if len(sys.argv)>=3 and sys.argv[1]=="--local":
        folder=sys.argv[2]
        dados_path = sys.argv[3] if len(sys.argv)>3 else None
        reports=[]
        for fn in os.listdir(folder):
            p=os.path.join(folder,fn)
            if os.path.isfile(p):
                reports.append((fn, open(p,"rb").read()))
    else:
        svc=drive_service()
        reports=list_entrada(svc)
        dados_path=DADOS_PATH

    # --- DETECTA o mes/ano alvo pelo relatorio mais recente da ENTRADA ---
    hist_ym, hist_dias = read_hist()
    ym = detect_target_ym(reports)
    if ym is not None:
        ANO, MES = ym
    elif hist_ym:
        ANO, MES = int(hist_ym[:4]), int(hist_ym[5:7])   # sem relatorio: segue o mes do historico
    else:
        ANO, MES = 2026, 10                              # ultimissimo fallback
    cur_ym = "%04d-%02d" % (ANO, MES)
    print("catraca: mes/ano alvo = %s" % cur_ym)

    # So reaproveita o historico se for do MESMO mes; mes diferente -> comeca limpo
    prev_cat = hist_dias if (hist_ym == cur_ym) else None

    prev_last_seen = None
    if os.path.exists(LAST_SEEN_PATH):
        try:
            prev_last_seen = json.load(open(LAST_SEEN_PATH, encoding="utf-8"))
        except Exception:
            prev_last_seen = None

    # carrega o dados.json (pra injetar a catraca nele preservando a avaliacao)
    dados = None
    if dados_path and os.path.exists(dados_path):
        try:
            dados = json.load(open(dados_path, encoding="utf-8"))
        except Exception:
            dados = None

    cat, meta, last_seen = build_catraca(reports, prev_last_seen, prev_cat)

    # salva o historico dos dias oficiais num arquivo PROPRIO, COM o mes de referencia
    # (sobrevive ao publish.yml e nao mistura meses)
    seed_keys = _seed_keys()
    hist_novo = {k: v for k, v in cat.items()
                 if k not in seed_keys and isinstance(v, dict) and v.get("oficial")}
    # VIRADA DE MES AUTOMATICA: guarda o estado do mes corrente; meses anteriores ficam congelados
    meses = read_meses()
    try:
        n_atr = atrasados_mes_anterior(reports, meses)
        if n_atr: print("mes anterior: +%d dia(s) atrasado(s)" % n_atr)
    except Exception as e:
        sys.stderr.write("aviso: atrasados do mes anterior falhou (%r)\n" % e)
    meses[cur_ym] = {"catraca": cat, "catracaMeta": meta}
    json.dump({"ym": cur_ym, "dias": hist_novo, "meses": meses}, open(HIST_PATH, "w", encoding="utf-8"),
              ensure_ascii=False, separators=(",",":"))
    print("catraca_hist.json (%s): %d dias oficiais" % (cur_ym, len(hist_novo)))

    # salva a memoria do ultimo dia de cada aluno (pro recalculo diario)
    if last_seen is not None:
        json.dump(last_seen, open(LAST_SEEN_PATH, "w", encoding="utf-8"),
                  ensure_ascii=False, separators=(",",":"))
        print("last_seen.json atualizado: %d alunos, sumindo=%s" %
              (len(last_seen)-1, meta["sumindo"]))

    if dados is not None:
        dados["catraca"]=cat
        dados["catracaMeta"]=meta
        dados["catracaHist"]={k: v for k, v in meses.items() if k != cur_ym}   # meses fechados (fixos)
        json.dump(dados, open(dados_path,"w",encoding="utf-8"),
                  ensure_ascii=False, separators=(",",":"))
        print("dados.json atualizado com catraca: %d dias, status=%s sumindo=%s" %
              (len(cat), meta["sumindoStatus"], meta["sumindo"]))
    else:
        # modo teste sem dados.json: so mostra o resumo
        dias=sorted(cat.keys(), key=int)
        print("catraca dias:", dias)
        for d in dias:
            print("  dia %s: uni=%s pass=%s oficial=%s" %
                  (d, cat[d]["uni"], cat[d]["pass"], cat[d].get("oficial",False)))
        print("catracaMeta:", meta)

if __name__ == "__main__":
    main()
