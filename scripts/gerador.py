#!/usr/bin/env python3
"""Gerador do site "Fechamento financeiro" da Mais Fit (réplica do Google Sites).
Uso: python3 gerador.py planilha.json site-config.json template.html saida/index.html [AAAA-MM-DD]
- planilha.json: resultado do get_spreadsheet (fields sheets.properties.title +
  sheets.data.rowData.values.formattedValue) das abas de mês + DASHBOARD.
- Outubro e Novembro ficam congelados no template (decisão do Guilherme 30/12).
- Dezembro em diante é calculado da planilha (mesma lógica do cabeçalho de cada aba).
Não põe nome de aluno em lugar nenhum (só fornecedor/categoria; receitas = "ALUNOS").
"""
import json, sys, re, datetime as dt
from collections import defaultdict, OrderedDict
sys.path.insert(0, __file__.rsplit('/', 1)[0] if '/' in __file__ else '.')
from lerplanilha import carregar, linhas, num

MESES = ['JANEIRO','FEVEREIRO','MARÇO','ABRIL','MAIO','JUNHO','JULHO','AGOSTO','SETEMBRO','OUTUBRO','NOVEMBRO','DEZEMBRO']
NOME = {m: m.capitalize() for m in MESES}; NOME['MARÇO'] = 'Março'

def brl(v):
    s = f'{abs(v):,.2f}'.replace(',', 'X').replace('.', ',').replace('X', '.')
    return ('-R$ ' if v < -0.004 else 'R$ ') + s
def pct(v, t):
    return (f'{(v / t * 100):.2f}'.replace('.', ',') + '%') if t else '0,00%'
def d2s(d): return d.strftime('%d/%m/%Y') if d else ''

def chave(ano, mes): return f'{ano:04d}-{mes:02d}'

def aba_de(ano, mes): return MESES[mes - 1]

def gerar_mes(T, todas, ano, mes, hoje, cfg):
    k = chave(ano, mes); aba = aba_de(ano, mes)
    ini = dt.date(ano, mes, 1); fim = dt.date(ano + (mes == 12), mes % 12 + 1, 1)
    prox = aba_de(fim.year, fim.month)
    cab = (T[aba][3] + [''] * 11)[:11]
    REC, AR, ARA, PAG, AP, APA = (num(cab[i]) for i in (0, 2, 4, 6, 8, 10))
    SALDO = num((T[aba][5] + [''] * 4)[3])
    FUT = num((T[prox][3] + [''] * 3)[2]) if prox in T else 0.0
    rec = [l for l in todas if l['status'] == 'RECEBIDO' and l['pag'] and ini <= l['pag'] < fim]
    pag = [l for l in todas if l['status'] == 'PAGO' and l['pag'] and ini <= l['pag'] < fim]
    soma_rec = round(sum(l['valor'] for l in rec), 2); soma_pag = round(sum(l['valor'] for l in pag), 2)
    avisos = []
    if abs(soma_rec - REC) > 0.01: avisos.append(f'{aba}: RECEBIDO linhas {soma_rec} x cabeçalho {REC}')
    if abs(soma_pag - PAG) > 0.01: avisos.append(f'{aba}: PAGO linhas {soma_pag} x cabeçalho {PAG}')
    mlin = linhas(T[aba])
    ate = cfg.get('lancadoAte', {}).get(k) or d2s(hoje - dt.timedelta(days=1))
    fechado = hoje >= fim
    rotulo = f"{NOME[aba]} {ano} (" + ('Fechado' if fechado else f'Parcial até {ate[:5]}') + ')'
    # canais por forma (o que entrou no caixa no mês)
    f = defaultdict(float)
    for l in rec: f[l['forma'] or 'OUTROS'] += l['valor']
    cores = {'CRÉDITO': '#10b981', 'PIX': '#3b82f6', 'DÉBITO': '#f59e0b', 'DINHEIRO': '#ec4899', 'GETNET': '#8b5cf6'}
    nomes = {'CRÉDITO': ('Crédito & Recorrências Stone (D+30 / D+1)', 'Parcelas de crédito e recorrências liquidadas no mês (líquido de taxa)', 'Crédito & Recorrências'),
             'PIX': ('Pix Direto (Alunos & Conciliações)', 'Recebimentos via Pix no mês (inclui ajustes do extrato)', 'Pix Direto'),
             'DÉBITO': ('Cartão de Débito', 'Vendas em débito liquidadas no mês (líquido de taxa)', 'Débito'),
             'DINHEIRO': ('Dinheiro em Espécie', 'Entradas em espécie anotadas nas folhas do mês', 'Dinheiro Espécie'),
             'GETNET': ('Recorrências Getnet (repasses)', 'Recorrências Getnet identificadas no extrato (Sicoob/Santander)', 'Getnet')}
    ordem = sorted(f.items(), key=lambda x: -x[1])
    canais = []
    for forma, v in ordem:
        n = nomes.get(forma, (forma.title(), 'Outras entradas', forma.title()))
        canais.append(dict(nome=n[0], desc=n[1], valor=round(v, 2), pct=pct(v, soma_rec), cor=cores.get(forma, '#64748b'), legenda=n[2]))
    contas = []
    cr = f.get('CRÉDITO', 0) + f.get('GETNET', 0)
    badge = 'FECHADO' if fechado else f'ATÉ {ate[:5]}'
    for banco, desc, v, b in [('Crédito, Recorrências & Getnet', 'Liquidações de crédito e repasses Getnet do mês', cr, badge),
                              ('Pix Direto', 'Recebimentos via Pix confirmados no mês', f.get('PIX', 0), badge),
                              ('Cartão de Débito', 'Recebimentos em débito no mês', f.get('DÉBITO', 0), badge),
                              ('Dinheiro em Espécie (Folhas / Sicoob)', 'Entradas em espécie do mês (ver Custódia)', f.get('DINHEIRO', 0), 'CONFERIR')]:
        if v: contas.append(dict(banco=banco, desc=desc, valor=round(v, 2), pct=pct(v, soma_rec), badge=b))
    # despesas por grupo (o que saiu do caixa no mês)
    grupos = OrderedDict([
        ('Folha de Pagamento, 13º, Comissões & Encargos', ('CUSTO FIXO', '#3b82f6', 'Salários, vale, 13º, comissões de professores', {'Folha de Pagamento', '13º Salário', 'Férias', 'Rescisão', 'Comissões'})),
        ('Impostos (Simples DAS, FGTS & INSS)', ('CUSTO FIXO', '#ef4444', 'DAS Simples Nacional, FGTS, INSS e guias', {'Impostos'})),
        ('Serviços, Marketing, Contabilidade & Contas da Casa', ('CUSTO FIXO', '#f97316', 'Bonifácio 360, redes sociais, contabilidades, sistema, internet, energia, água, dedetização', {'Serviços', 'Energia', 'Água e Esgoto', 'Tarifas Bancárias', 'Tarifas de Boleto', 'Taxas e tarifas de cartão'})),
        ('Equipamentos, Cristal, Lojinha & Outros', ('GASTO VARIÁVEL', '#ec4899', 'Parcelas de equipamento (Disk Fit, KW), notinhas Cristal, lojinha, consumo e outros', None)),
    ])
    tipocor = {'CUSTO FIXO': 'bg-blue-500/15 text-blue-300 border-blue-500/30', 'GASTO VARIÁVEL': 'bg-amber-500/15 text-amber-300 border-amber-500/30'}
    acum = OrderedDict((g, []) for g in grupos)
    for l in pag:
        cat = l['cat'].replace(' (provisória)', '')
        alvo = list(grupos)[-1]
        for g, (_, _, _, cats) in grupos.items():
            if cats and cat in cats: alvo = g; break
        acum[alvo].append(l)
    categorias = []
    for g, ls in acum.items():
        if not ls: continue
        tipo, cor, resumo, _ = grupos[g]
        v = sum(l['valor'] for l in ls)
        it = defaultdict(lambda: [0.0, set()])
        for l in ls:
            forn = l['forn'].strip()
            if forn.lower() in ('colaboradores',): forn = 'Colaboradores'
            desc = re.sub(r'\s+', ' ', l['desc']).strip()
            desc = re.sub(r'⚠️.*', '', desc).strip(' —-')
            chavei = (forn + ' — ' + desc)[:140]
            it[chavei][0] += l['valor']; it[chavei][1].add(l['pag'])
        itens = []
        for nome_i, (vv, datas) in sorted(it.items(), key=lambda x: min(x[1][1])):
            ds = sorted(datas)
            itens.append(dict(data=d2s(ds[0]) + (f' a {d2s(ds[-1])}' if len(ds) > 1 else ''), desc=nome_i, valor=round(vv, 2), status='PAGO'))
        categorias.append(dict(nome=g, tipo=tipo, tipoCor=tipocor[tipo], resumo=resumo, valor=round(v, 2), pct=pct(v, soma_pag), cor=cor, legenda=g.split(',')[0], itens=itens))
    fixo = sum(l['valor'] for l in pag if l['tipo'] == 'CUSTO FIXO')
    var = soma_pag - fixo
    # A pagar em aberto do mês (aba do mês)
    ap_l = [l for l in mlin if l['status'] in ('A PAGAR', 'PENDENTE') and l['valor']]
    if ap_l:
        it = [dict(data=d2s(l['venc']), desc=(l['forn'] + ' — ' + l['desc'])[:140], valor=round(l['valor'], 2), status=l['status']) for l in sorted(ap_l, key=lambda x: x['venc'] or ini)]
        categorias.append(dict(nome='A Pagar em Aberto (aba do mês)', tipo='GASTO VARIÁVEL', tipoCor=tipocor['GASTO VARIÁVEL'], resumo='Contas do mês ainda sem comprovante de pagamento', valor=round(AP, 2), pct=pct(AP, soma_pag + AP), cor='#f59e0b', legenda='A Pagar', itens=it))
    # custódia
    cc = cfg.get('custodia', {}).get(k, {})
    anot = round(f.get('DINHEIRO', 0), 2); dep = float(cc.get('depositado', 0)); lotes = int(cc.get('lotes', 0))
    custodia = dict(anotadoFolhas=anot, depositadoSicoob=dep, lotesDeposito=lotes, saldoEspecie=round(anot - dep, 2),
                    obs=cc.get('obs', f'Dinheiro anotado nas folhas do mês menos depósitos em espécie no extrato Sicoob. Saldo em Espécie a conciliar com o Xeu.'))
    # considerações
    cons = [dict(titulo=f'1. Posição de {NOME[aba]} ' + ('(Fechado)' if fechado else f'(lançamentos até {ate})'), corTitulo='text-amber-400',
                 texto=f'Recebido <strong>{brl(REC)}</strong> · A Receber no mês <strong>{brl(AR)}</strong> · Pago <strong>{brl(PAG)}</strong> · A Pagar <strong>{brl(AP)}</strong> · Saldo do mês <strong>{brl(SALDO)}</strong> · A Receber Futuro ({NOME.get(prox, prox)}) <strong>{brl(FUT)}</strong>. Números lidos direto do cabeçalho da aba {aba} da planilha oficial.')]
    for i, c in enumerate(cfg.get('consideracoes', {}).get(k, []), start=2):
        cons.append(dict(titulo=f"{i}. {c['titulo']}", corTitulo=c.get('cor', 'text-sky-400'), texto=c['texto']))
    # diária: todas as linhas da aba do mês (sem nome de aluno)
    lanc = []
    for l in sorted(mlin, key=lambda x: (x['pag'] or x['venc'] or ini)):
        if not l['valor'] and l['status'] != 'PENDENTE': continue
        fav = 'ALUNOS' if l['tipo'] == 'RECEITA' else l['forn'].upper()[:60]
        desc = re.sub(r'⚠️.*', '', re.sub(r'\s+', ' ', l['desc'])).strip(' —-')[:120]
        lanc.append(dict(data=d2s(l['pag'] or l['venc']), tipo='RECEITA' if l['tipo'] == 'RECEITA' else 'DESPESA', cat=l['cat'].replace(' (provisória)', ''), fav=fav, desc=desc, pgto=l['forma'] or '—', status=l['status'], valor=round(l['valor'], 2)))
    kp = [
        dict(title='RECEBIDO NO MÊS', value=brl(REC), sub=('Entradas recebidas no mês' if fechado else f'Entradas recebidas até {ate}'), color='text-emerald-400', subColor='text-gray-400', highlight=False),
        dict(title=f'A RECEBER ({aba[:3]})', value=brl(AR), sub='Recebíveis com data prevista ainda neste mês', color='text-sky-400', subColor='text-gray-400', highlight=False),
        dict(title='PAGO NO MÊS', value=brl(PAG), sub='Desembolsos efetivos com comprovante (regime de caixa)', color='text-rose-400', subColor='text-gray-400', highlight=False),
        dict(title='A PAGAR', value=brl(AP), sub=('Em atraso: ' + brl(APA)) if APA else 'Nenhuma conta vencida em aberto', color='text-amber-400' if AP else 'text-emerald-400', subColor='text-amber-300' if AP else 'text-emerald-400', highlight='amber' if AP else 'emerald'),
        dict(title='SALDO DO MÊS', value=brl(SALDO), sub=f'Recebido ({brl(REC)}) − Pago ({brl(PAG)})', color='text-emerald-400' if SALDO >= 0 else 'text-rose-400', subColor='text-gray-400', highlight='emerald'),
        dict(title='A RECEBER FUTURO', value=brl(FUT), sub=f'Carteira a receber a partir de {NOME.get(prox, prox)} (crédito D+30 e parcelas)', color='text-sky-400', subColor='text-gray-400', highlight=False),
    ]
    obj = dict(label=rotulo, shortMonth=aba, kpis=kp,
               faturamento=dict(subtitle=f'{rotulo}: Recebido {brl(REC)} | Pago {brl(PAG)} | A Pagar {brl(AP)} | Saldo {brl(SALDO)}',
                                totalTitle=f'Total Recebido — {NOME[aba]} {ano}', totalSub='Pix, Dinheiro, Débito, Crédito e Recorrências que entraram no caixa no mês',
                                totalVal=soma_rec, canais=canais, nota=cfg.get('notaFaturamento', {}).get(k, f'Valores líquidos de taxa de cartão, pela data em que o dinheiro entrou. Quando o extrato bancário chega, o valor do extrato prevalece (ajustes de conciliação aparecem na forma de pagamento correspondente).')),
               entradas=dict(totalRecebido=soma_rec, contas=contas),
               despesas=dict(subtitle=f'Total Pago em {NOME[aba]}: {brl(PAG)} | A Pagar: {brl(AP)} | Em Atraso: {brl(APA)}', total=round(soma_pag + AP, 2), pagasNoMes=soma_pag, aPagarNov=round(AP, 2),
                             categorias=categorias, fixosVsVariaveis=[dict(label='Custos Fixos & Folha', valor=round(fixo, 2), cor='#3b82f6'), dict(label='Despesas Variáveis & Compras', valor=round(var, 2), cor='#f59e0b')]),
               custodia=custodia, consideracoes=cons,
               diaria=dict(recebido=REC, aReceber=AR, pago=PAG, aPagar=AP, emAtraso=APA, saldoRealizado=SALDO, qtdLancamentos=len(lanc), lancamentos=lanc))
    return k, obj, avisos, (REC, PAG, SALDO, rotulo, AR, AP)

def main():
    pj, cj, tpl, out = sys.argv[1:5]
    hoje = dt.date.fromisoformat(sys.argv[5]) if len(sys.argv) > 5 else dt.date.today()
    T = carregar(pj); cfg = json.load(open(cj, encoding='utf-8'))
    todas = []
    for aba in T:
        if aba in MESES: todas += linhas(T[aba])
    meses = []
    a, m = 2026, 12
    while True:
        if aba_de(a, m) not in T or dt.date(a, m, 1) > hoje: break
        meses.append((a, m)); a, m = (a + 1, 1) if m == 12 else (a, m + 1)
    blocos, avisos, resumo = [], [], []
    for a, m in meses:
        k, obj, av, r = gerar_mes(T, todas, a, m, hoje, cfg)
        blocos.append(f"      '{k}': " + json.dumps(obj, ensure_ascii=False, indent=2).replace('\n', '\n      ')); avisos += av; resumo.append((k,) + r)
    s = open(tpl, encoding='utf-8').read()
    s = s.replace('/*__MESES_GERADOS__*/', ',\n\n'.join(blocos))
    padrao = resumo[-1][0]
    opts = ['<option value="2026-10">📅 Outubro 2026 (Auditado 100%)</option>', '<option value="2026-11">📅 Novembro 2026 (Fechado · 100% Quitado)</option>']
    for k, REC, PAG, SAL, rot, AR, AP in resumo:
        opts.append(f'<option value="{k}"' + (' selected' if k == padrao else '') + f'>📅 {rot}</option>')
    s = s.replace('__OPCOES_MES__', '\n                '.join(opts))
    ate = cfg.get('lancadoAte', {}).get(padrao) or d2s(hoje - dt.timedelta(days=1))
    s = s.replace('__ATE__', ate).replace('__REV__', cfg.get('rev', 'REV04')).replace('__HOJE__', d2s(hoje)).replace('__MES_PADRAO__', padrao)
    D = cfg['dashboard'] if 'dashboard' in cfg else None
    db = T.get('DASHBOARD')
    if db:
        r = (db[6] + [''] * 7)[:7]
        CREC, CPAG, CSAL, CAR, CAP = num(r[1]), num(r[2]), num(r[3]), num(r[5]), num(r[6])
        per = 'jun–dez/2026'
    s = s.replace('__PER__', per).replace('__C_REC__', brl(CREC)).replace('__C_AR__', brl(CAR)).replace('__C_PAG__', brl(CPAG)).replace('__C_AP__', brl(CAP)).replace('__C_SALDO__', brl(CSAL))
    cols = [('Outubro/2026 (Auditado)', 49874.54, 33223.46, 16651.08), ('Novembro/2026 (Fechado)', 62193.89, 37769.91, 24423.98)]
    for k, REC, PAG, SAL, rot, AR, AP in resumo: cols.append((rot.replace(' 20', '/20', 1), REC, PAG, SAL))
    th = ''.join(f'<th class="py-3 px-3 text-right">{c[0]}</th>' for c in cols)
    def tds(i, cls, neg=False):
        return ''.join(f'<td class="py-3 px-3 text-right font-tabular {cls}">{("-" if neg else "") + brl(c[i])}</td>' for c in cols)
    tabela = (f'<thead><tr class="border-b border-[#1f2937] text-gray-400 uppercase text-[11px]"><th class="py-3 px-3">Indicador / Linha DRE</th>{th}<th class="py-3 px-3 text-right">Dashboard ({per})</th></tr></thead>'
              f'<tbody class="divide-y divide-[#1f2937]">'
              f'<tr><td class="py-3 px-3 font-extrabold text-white">(+) Recebido / Caixa Entrado</td>{tds(1, "text-emerald-400 font-bold")}<td class="py-3 px-3 text-right font-tabular text-white font-extrabold">{brl(CREC)}</td></tr>'
              f'<tr><td class="py-3 px-3 text-gray-300">(-) Pago / Desembolsos</td>{tds(2, "text-rose-400", True)}<td class="py-3 px-3 text-right font-tabular text-rose-400">-{brl(CPAG)}</td></tr>'
              f'<tr class="bg-amber-500/[0.06]"><td class="py-3.5 px-3 title-extrabold text-amber-400">(=) SALDO (RECEBIDO − PAGO)</td>{tds(3, "font-extrabold text-emerald-400")}<td class="py-3.5 px-3 text-right font-tabular font-extrabold text-amber-400">{brl(CSAL)}</td></tr></tbody>')
    s = s.replace('__DRE_TABELA__', tabela)
    s = s.replace('__CH_LAB__', json.dumps([c[0] for c in cols], ensure_ascii=False)).replace('__CH_REC__', json.dumps([c[1] for c in cols])).replace('__CH_PAG__', json.dumps([c[2] for c in cols])).replace('__CH_SAL__', json.dumps([c[3] for c in cols]))
    falta = re.findall(r'__[A-Z_]+__', s)
    if falta: avisos.append('placeholders sobrando: ' + ','.join(set(falta)))
    import os; os.makedirs(os.path.dirname(out) or '.', exist_ok=True)
    open(out, 'w', encoding='utf-8').write(s)
    print(json.dumps(dict(meses=[r[0] for r in resumo], avisos=avisos, resumo=[dict(mes=r[0], recebido=r[1], pago=r[2], saldo=r[3]) for r in resumo]), ensure_ascii=False))
    sys.exit(1 if avisos else 0)

if __name__ == '__main__':
    main()
