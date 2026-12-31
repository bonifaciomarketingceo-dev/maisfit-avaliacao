#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Robo do site "Fechamento Financeiro" da Mais Fit (replica do Google Sites).
1) Le a planilha oficial do fluxo de caixa (Google Sheets) com a conta de servico.
2) Baixa a configuracao do site (fluxo-site-config.json) da pasta PAINEL do Drive.
3) Gera financeiro/index.html com scripts/gerador.py (confere cada mes contra o
   cabecalho da aba; se nao bater, NAO publica e o robo falha).
Independente dos outros robos: se falhar, nao afeta o painel de avaliacoes.
"""
import os, io, json, sys, datetime as dt, subprocess
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload

PLANILHA = "111IfvUKNdqDEi8PTVVaTnkKrEnYNowhrd75bPYp2g9c"
PASTA_PAINEL = "102uAcp3wDATXU01a1bvKk14ctk9uJoNM"
CONFIG = "fluxo-site-config.json"
MESES = ['JANEIRO','FEVEREIRO','MARÇO','ABRIL','MAIO','JUNHO','JULHO','AGOSTO','SETEMBRO','OUTUBRO','NOVEMBRO','DEZEMBRO']
AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)

def hoje_brasil():
    return (dt.datetime.utcnow() - dt.timedelta(hours=3)).date()

def abas_necessarias(hoje):
    # NOVEMBRO..mes seguinte ao atual (a aba do mes seguinte da o "A Receber Futuro")
    a, m = 2026, 11
    out = []
    fim = (hoje.year, hoje.month + 1) if hoje.month < 12 else (hoje.year + 1, 1)
    while (a, m) <= fim:
        out.append(MESES[m - 1])
        a, m = (a + 1, 1) if m == 12 else (a, m + 1)
    return out

def via_sheets(creds, abas):
    svc = build("sheets", "v4", credentials=creds, cache_discovery=False)
    meta = svc.spreadsheets().get(spreadsheetId=PLANILHA, fields="sheets.properties.title").execute()
    existentes = {s["properties"]["title"] for s in meta["sheets"]}
    ranges = [f"'{a}'!A1:K700" for a in abas if a in existentes] + ["DASHBOARD!A1:H8"]
    r = svc.spreadsheets().get(spreadsheetId=PLANILHA, ranges=ranges,
                               fields="sheets.properties.title,sheets.data.rowData.values.formattedValue").execute()
    return r

def via_xlsx(creds, abas):
    import openpyxl
    svc = build("drive", "v3", credentials=creds, cache_discovery=False)
    buf = io.BytesIO()
    req = svc.files().export_media(fileId=PLANILHA,
        mimeType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    dl = MediaIoBaseDownload(buf, req)
    done = False
    while not done:
        _, done = dl.next_chunk()
    wb = openpyxl.load_workbook(io.BytesIO(buf.getvalue()), data_only=True)
    def fmt(v):
        if v is None: return ''
        if isinstance(v, (dt.datetime, dt.date)): return v.strftime('%d/%m/%Y')
        if isinstance(v, float): return ('%.2f' % v)
        return str(v)
    sheets = []
    for a in [x for x in abas if x in wb.sheetnames] + ['DASHBOARD']:
        ws = wb[a]
        rows = []
        for row in ws.iter_rows(min_row=1, max_row=700 if a != 'DASHBOARD' else 8, max_col=11 if a != 'DASHBOARD' else 8, values_only=True):
            rows.append({"values": [{"formattedValue": fmt(v)} for v in row]})
        sheets.append({"properties": {"title": a}, "data": [{"rowData": rows}]})
    return {"sheets": sheets}

def baixar_config(creds):
    svc = build("drive", "v3", credentials=creds, cache_discovery=False)
    q = "'%s' in parents and name='%s' and trashed=false" % (PASTA_PAINEL, CONFIG)
    files = svc.files().list(q=q, orderBy="modifiedTime desc", pageSize=3, fields="files(id,modifiedTime)",
                             supportsAllDrives=True, includeItemsFromAllDrives=True).execute().get("files", [])
    if not files:
        print("[financeiro] config nao achada no Drive; usando a do repo.")
        return None
    buf = io.BytesIO()
    dl = MediaIoBaseDownload(buf, svc.files().get_media(fileId=files[0]["id"]))
    done = False
    while not done:
        _, done = dl.next_chunk()
    return json.loads(buf.getvalue().decode("utf-8"))

def main():
    info = json.loads(os.environ["GOOGLE_SA_KEY"])
    creds = service_account.Credentials.from_service_account_info(info, scopes=[
        "https://www.googleapis.com/auth/spreadsheets.readonly",
        "https://www.googleapis.com/auth/drive.readonly"])
    hoje = hoje_brasil()
    abas = abas_necessarias(hoje)
    try:
        dados = via_sheets(creds, abas)
        print("[financeiro] planilha lida pela API do Sheets")
    except Exception as e:
        print("[financeiro] Sheets falhou (%s); tentando exportar xlsx pelo Drive" % e)
        dados = via_xlsx(creds, abas)
    tmp = os.path.join(RAIZ, "financeiro", "_planilha.json")
    os.makedirs(os.path.dirname(tmp), exist_ok=True)
    json.dump(dados, open(tmp, "w", encoding="utf-8"), ensure_ascii=False)
    cfg_path = os.path.join(RAIZ, "financeiro", "site-config.json")
    cfg = baixar_config(creds)
    if cfg:
        json.dump(cfg, open(cfg_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    r = subprocess.run([sys.executable, os.path.join(AQUI, "gerador.py"), tmp, cfg_path,
                        os.path.join(RAIZ, "financeiro", "template.html"),
                        os.path.join(RAIZ, "financeiro", "index.novo.html"), hoje.isoformat()],
                       capture_output=True, text=True)
    print(r.stdout, r.stderr)
    os.remove(tmp)
    if r.returncode != 0:
        raise SystemExit("[financeiro] gerador encontrou diferenca: NAO publicado. " + r.stdout)
    os.replace(os.path.join(RAIZ, "financeiro", "index.novo.html"), os.path.join(RAIZ, "financeiro", "index.html"))
    print("[financeiro] index.html atualizado (%s)" % hoje)

if __name__ == "__main__":
    main()
