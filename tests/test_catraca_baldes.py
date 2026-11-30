# -*- coding: utf-8 -*-
"""Regra 30/11 (Guilherme): Em dia + Sumindo + Sumiram = Pessoas unicas no mes (mesma fonte)."""
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import build_catraca as bc  # noqa: E402


def memoria(itens):
    """itens: lista de (data_iso, aluno?) -> last_seen no formato do repo (chave = hash, sem nome)."""
    ls = {"h%03d" % i: {"last": d, "member": m} for i, (d, m) in enumerate(itens)}
    ls[bc.REGRA_KEY] = bc.REGRA_VAL
    return ls


def test_baldes_contam_so_quem_veio_no_mes():
    ls = memoria([
        ("2026-11-26", True),   # em dia
        ("2026-11-20", True),   # em dia (6 dias)
        ("2026-11-18", True),   # sumindo (8 dias)
        ("2026-11-02", True),   # sumiu (24 dias), mas veio no mes -> conta
        ("2026-10-28", True),   # so veio em outubro -> fora
        ("2026-11-25", False),  # funcionario -> fora
    ])
    sm, _, ref = bc.compute_sumido([], ls, (2026, 11))
    assert str(ref) == "2026-11-26"
    assert sm == [2, 1, 1]


def test_sem_mes_ref_mantem_regra_antiga():
    ls = memoria([("2026-11-26", True), ("2026-10-28", True)])
    sm, _, _ = bc.compute_sumido([], ls)
    assert sm == [1, 0, 1]


def test_numeros_reais_de_26_11():
    """last_seen.json de 26/11: antes 517/55/178 (=750); depois 517/55/79 = 651 unicos."""
    ls = json.load(open(os.path.join(ROOT, "tests", "fixtures", "last_seen_2026-11-26.json"), encoding="utf-8"))
    assert bc.compute_sumido([], ls)[0] == [517, 55, 178]
    assert bc.compute_sumido([], ls, (2026, 11))[0] == [517, 55, 79]


def test_baldes_do_repo_somam_unicos_do_mes():
    """Garantia do painel: verde + amarelo + vermelho == unicosMes, com a memoria atual do repo."""
    ls = json.load(open(os.path.join(ROOT, "last_seen.json"), encoding="utf-8"))
    d = json.load(open(os.path.join(ROOT, "dados.json"), encoding="utf-8"))
    _, _, ref = bc.compute_sumido([], ls)
    sm, _, _ = bc.compute_sumido([], ls, (ref.year, ref.month))
    assert sum(sm) == d["catracaMeta"]["unicosMes"]
