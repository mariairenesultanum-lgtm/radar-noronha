"""Gera os datasets do Radar Noronha (v2) a partir de data.json (viagens) e msgs.json (mensagens)."""
import json, sys, re, statistics, collections
from datetime import datetime, timedelta

d = json.load(open(sys.argv[1])); msgs = json.load(open(sys.argv[2])); outdir = sys.argv[3]
sys.path.insert(0, '.')
P = lambda s: datetime.fromisoformat(s) if s else None
F = lambda t: t.strftime("%Y-%m-%dT%H:%M") if t else None
import os
CENTRAL = json.load(open(os.environ["CENTRAL_JSON"])) if os.environ.get("CENTRAL_JSON") and os.path.exists(os.environ["CENTRAL_JSON"]) else {}
CFG = {str(v.get("embarcacao", "")).strip().upper(): v for v in ((CENTRAL.get("config") or {}).get("frota") or [])}
ALEM_MAR = {n for n, v in CFG.items() if v.get("empresa") == "Além Mar"} if CFG else {"ALRO", "PORTO VALE XXI", "AMBIPAR 440"}
focus = set(d["focus"])
lastT = P(d["lastReport"]["t"])
TIPOS = {"saida_continente": "Saída do continente", "chegada_fundeio": "Chegada ao fundeio", "atracacao": "Atracação",
         "desatracacao": "Desatracação", "prog_atracacao": "Atracação programada", "prog_desatracacao": "Desatracação programada"}
REG = sorted([r for r in (CENTRAL.get("registros") or []) if r.get("status", "ativo") == "ativo" and r.get("tipo") in TIPOS and r.get("quando") and r.get("embarcacao")],
             key=lambda r: r["quando"])
for r in REG:
    r["embarcacao"] = str(r["embarcacao"]).strip().upper()


def q(a, p):
    s = sorted(a)
    if not s: return None
    k = (len(s) - 1) * p; f = int(k); c = min(f + 1, len(s) - 1)
    return s[f] + (s[c] - s[f]) * (k - f)


# ---------------- viagens + previsão retroativa ----------------
vs = sorted([v for v in d["voyages"] if v["v"] in focus], key=lambda v: v["ref"])
hist = collections.defaultdict(list)  # travessias concluídas por barco, em ordem
rows = []
for i, v in enumerate(vs):
    prev = hist[v["v"]][-15:]
    prev_trav = statistics.median(prev) if len(prev) >= 3 else None
    erro = round(v["transit"] - prev_trav, 1) if (prev_trav is not None and v["transit"] is not None) else None
    perm = None
    arrN = P(v["arr"]) if not v["arrIsBerth"] else P(v["berth"])
    if arrN and v["out"] and v["berthTime"] is not None:
        perm = round((P(v["out"]) - arrN).total_seconds() / 3600, 1)
        if not (1 <= perm <= 360): perm = None
    rows.append({
        "id": f"{v['v'][:3]}-{(v['ref'] or '')[:10]}-{i}",
        "embarcacao": v["v"],
        "empresa": "Além Mar" if v["v"] in ALEM_MAR else "Outras operadoras",
        "origem": v["orig"] or "Não informado",
        "origem_estimada": bool(v["origGuess"]),
        "saida_continente": v["dep"],
        "chegada_fundeio": v["arr"] if not v["arrIsBerth"] else None,
        "atracou_direto": bool(v["arrIsBerth"]),
        "atracacao": v["berth"],
        "desatracacao": v["out"],
        "desatracacao_fonte": {"msg": "Confirmada em mensagem", "prog": "Horário programado (sem confirmação)", "est": "Estimada pelos boletins"}.get(v["outSrc"]),
        "atracacao_fonte": {"msg": "Confirmada em mensagem", "bol": "Boletim"}.get(v.get("berthSrc")),
        "travessia_h": v["transit"],
        "espera_fundeio_h": v["wait"],
        "tempo_atracado_h": v["berthTime"],
        "permanencia_noronha_h": perm,
        "previsao_travessia_h": round(prev_trav, 1) if prev_trav else None,
        "erro_previsao_h": erro,
        "em_andamento": v["open"],
        "data_ref": (v["ref"] or "")[:10],
    })
    if v["transit"] is not None:
        hist[v["v"]].append(v["transit"])
# Valores impossíveis ou muito fora do padrão do próprio barco (provável erro de leitura ou digitação) ficam fora das médias.
# Travessia: mais rápida que 65% ou mais lenta que 180% da mediana do barco. Tempo atracado e espera: muito acima do padrão.
_NOMES = {"travessia_h": "travessia", "espera_fundeio_h": "espera no fundeio", "tempo_atracado_h": "tempo atracado", "permanencia_noronha_h": "permanência"}
for r in rows:
    r["excluido_da_media"] = []; r["motivo_exclusao"] = []
_by = collections.defaultdict(list)
for r in rows:
    _by[r["embarcacao"]].append(r)
_by_o = collections.defaultdict(list)
for r in rows:
    _by_o[(r["embarcacao"], r["origem"])].append(r)
def _grupos(v, k):
    if k == "travessia_h":
        return [g for (bv, o), g in _by_o.items() if bv == v]
    return [_by[v]]


for _v in list(_by):
    for _k in _NOMES:
        for _rs in _grupos(_v, _k):
            _xs = [r[_k] for r in _rs if r[_k] is not None]
            if len(_xs) < 8:
                continue
            _md = statistics.median(_xs); _q1, _q3 = q(_xs, .25), q(_xs, .75); _iqr = _q3 - _q1
            if _k == "travessia_h":
                _lo, _hi = 0.65 * _md, 1.8 * _md
            elif _k == "tempo_atracado_h":
                _lo, _hi = 0, _md + max(3 * _iqr, 30)
            else:
                _lo, _hi = 0, _md + max(3 * _iqr, 120)
            for r in _rs:
                x = r[_k]
                if x is not None and not (_lo <= x <= _hi):
                    r["excluido_da_media"].append(_k)
                    r["motivo_exclusao"].append(f"{_NOMES[_k]} de {x:.0f} h, {'rápida' if x < _lo and _k == 'travessia_h' else 'baixa' if x < _lo else 'alta'} demais para o padrão do barco (normalmente {_q1:.0f}–{_q3:.0f} h)")
# atracação vinda só do boletim, com saída confirmada muito depois: o boletim pode ter repetido outro horário
for r in rows:
    if r.get("atracacao_fonte") == "Boletim" and r["desatracacao_fonte"] == "Confirmada em mensagem" and (r["tempo_atracado_h"] or 0) > 48 and "tempo_atracado_h" not in r["excluido_da_media"]:
        r["excluido_da_media"].append("tempo_atracado_h"); r["motivo_exclusao"].append("atracação só no boletim, sem mensagem do porto, e permanência acima de 48 h")
print("valores fora do padrão excluídos das médias:", sum(len(r["excluido_da_media"]) for r in rows))
json.dump(rows, open(f"{outdir}/viagens.json", "w"), ensure_ascii=False)

fila = [{"dia": x["d"], "navegando": x["NAV"], "fundeio": x["FUN"], "atracado": x["ATR"]} for x in d["daily"]]
json.dump(fila, open(f"{outdir}/fila_diaria.json", "w"), ensure_ascii=False)

# ---------------- programação portuária (anunciada no grupo) ----------------
_src = open('build_data.py', encoding='utf-8').read().split('# ---------- 1. Boletins')[0].split('msgs = json.load')[0] + open('build_data.py', encoding='utf-8').read().split('# ---------- 1. Boletins')[0].split('OUT = sys.argv[2]')[1]
_ns = {}
exec(_src, _ns)
find_vessels = _ns['find_vessels']
TIME = re.compile(r"(\d{1,2})\s*(?:[:hH]\s*:?\s*(\d{2})?)")
sched = {}
for m in msgs:
    t = m["text"]
    if not (re.search(r"ATEN", t[:40]) and re.search(r"ATRACA", t, re.I)):
        continue
    mt = P(m["t"])
    dm = re.search(r"(\d{1,2})/(\d{1,2})/(\d{2,4})", t)
    if dm:
        y = int(dm.group(3)); y = y + 2000 if y < 100 else y
        try: day = datetime(y, int(dm.group(2)), int(dm.group(1)))
        except ValueError: continue
    else:
        day = mt.replace(hour=0, minute=0, second=0)
    if abs((day - mt).days) > 3:
        continue
    text = re.sub(r" {5,}", "\n", t.replace("‎", ""))
    sec = None; pend = None
    for raw in text.split("\n"):
        line = raw.replace("*", " ").strip()
        if not line: continue
        if re.search(r"DESATRACA", line, re.I) and len(line) < 25: sec = "Desatracação"; pend = None; continue
        if re.search(r"ATRACA", line, re.I) and len(line) < 25: sec = "Atracação"; pend = None; continue
        if not sec or re.search(r"ATEN|MANOBRA", line, re.I): continue
        vsn = find_vessels(line)
        line_noname = re.sub(r"\d{1,2}/\d{1,2}(/\d{2,4})?", "", line)
        tm = TIME.search(line_noname)
        if vsn:
            if tm and int(tm.group(1)) < 24:
                hh, mm = int(tm.group(1)), int(tm.group(2) or 0)
            elif pend: hh, mm = pend
            else: continue
            pend = None
            if mm > 59: continue
            when = day.replace(hour=hh, minute=mm)
            key = (day.date().isoformat(), sec, vsn[0])
            e = sched.setdefault(key, {"versoes": []})
            if not e["versoes"] or e["versoes"][-1] != when:
                e["versoes"].append(when)
            e["anunciado_em"] = mt
        elif tm and int(tm.group(1)) < 24:
            pend = (int(tm.group(1)), int(tm.group(2) or 0))

voy_by = collections.defaultdict(list)
for v in d["voyages"]:
    voy_by[v["v"]].append(v)
CONF = [r for r in REG if r["tipo"] in ("atracacao", "desatracacao")]


def match_real(vname, tipo, plan):
    for r in CONF:
        if r["embarcacao"] == vname and TIPOS[r["tipo"]] == tipo and abs((P(r["quando"]) - plan).total_seconds()) <= 12 * 3600:
            return P(r["quando"]), "Registro da equipe"
    for v in voy_by[vname]:
        if tipo == "Desatracação" and v["outSrc"] == "prog":
            continue
        cand = P(v["berth"]) if tipo == "Atracação" else P(v["out"])
        if cand and abs((cand - plan).total_seconds()) <= 12 * 3600:
            return cand, ("Boletim/mensagem" if (tipo == "Atracação" or v["outSrc"] == "msg") else "Estimada pelos boletins")
    return None, None


for r in REG:
    if r["tipo"] in ("prog_atracacao", "prog_desatracacao"):
        when = P(r["quando"]); tipo = "Atracação" if r["tipo"] == "prog_atracacao" else "Desatracação"
        key = (when.date().isoformat(), tipo, r["embarcacao"])
        e = sched.setdefault(key, {"versoes": []})
        if not e["versoes"] or e["versoes"][-1] != when:
            e["versoes"].append(when)
        e["anunciado_em"] = P(r.get("criado_em", r["quando"])[:16]) if r.get("criado_em") else when
        e["fonte"] = "Registro da equipe"

prog = []
for (dia, tipo, vname), e in sched.items():
    plan = e["versoes"][-1]
    real, fonte = match_real(vname, tipo, plan)
    desvio = round((real - plan).total_seconds() / 3600, 1) if real else None
    prog.append({
        "id": f"{dia}-{tipo[:3]}-{vname}",
        "dia": dia, "tipo": tipo, "embarcacao": vname,
        "empresa": "Além Mar" if vname in ALEM_MAR else "Outras operadoras",
        "programado": F(plan), "realizado": F(real), "realizado_fonte": fonte,
        "desvio_h": desvio,
        "alteracoes": len(e["versoes"]) - 1,
        "anunciado_em": F(e["anunciado_em"]),
        "programado_por": e.get("fonte", "Grupo WhatsApp"),
        "situacao": "Realizado" if real else ("Previsto" if plan >= lastT - timedelta(hours=2) else "Sem confirmação"),
    })
prog.sort(key=lambda r: r["programado"])
json.dump(prog, open(f"{outdir}/programacao.json", "w"), ensure_ascii=False)

# ---------------- situação atual + previsões por média histórica ----------------
done = [r for r in rows if r["travessia_h"] is not None]
d60 = (lastT - timedelta(days=60)).date().isoformat()
espera60 = [r["espera_fundeio_h"] for r in rows if r["data_ref"] >= d60 and r["espera_fundeio_h"] is not None and r["espera_fundeio_h"] > 0]
today_prog = {(r["tipo"], r["embarcacao"]): r for r in prog if r["programado"] and P(r["programado"]) >= lastT - timedelta(hours=6) and not r["realizado"]}


def transit_model(v, orig):
    own = [r["travessia_h"] for r in done if r["embarcacao"] == v and r["origem"] == orig][-15:]
    if len(own) >= 5: return own, f"últimas {len(own)} travessias do barco saindo de {orig}"
    own = [r["travessia_h"] for r in done if r["embarcacao"] == v][-15:]
    if len(own) >= 3: return own, f"últimas {len(own)} travessias do barco"
    rt = [r["travessia_h"] for r in done if r["origem"] == orig][-40:]
    return rt, f"últimas {len(rt)} travessias da rota saindo de {orig}"


def forecast(since, elapsed, sample, base_txt):
    """Previsão condicionada: considera só os casos históricos que já duraram pelo menos o tempo decorrido."""
    out = {"previsao": None, "previsao_min": None, "previsao_max": None, "metodo": None, "base_n": None,
           "previsao_tipica": None, "status_previsao": None}
    if len(sample) < 3 or not since:
        out["status_previsao"] = "Dados insuficientes"; return out
    med = statistics.median(sample)
    out["previsao_tipica"] = F(since + timedelta(hours=med))
    if elapsed <= q(sample, .25):
        use = sample; how = f"Valor típico (mediana) das {base_txt}"
        out["status_previsao"] = "Dentro do típico"
    else:
        use = [x for x in sample if x >= elapsed]
        how = f"Valor típico (mediana) dos casos que duraram mais de {round(elapsed)} h, entre as {base_txt}"
        if elapsed > med:
            out["status_previsao"] = "Acima do típico"
        else:
            out["status_previsao"] = "Dentro do típico"
    if len(use) < 2:
        out.update(metodo=f"Já passou de quase todas as {base_txt}; sem base para estimar", base_n=len(sample),
                   status_previsao="Acima de todos os registros")
        return out
    out.update(previsao=F(since + timedelta(hours=statistics.median(use))),
               previsao_min=F(since + timedelta(hours=max(elapsed, q(use, .25)))), previsao_max=F(since + timedelta(hours=q(use, .75))),
               metodo=how, base_n=len(use))
    return out


# Registros da equipe posteriores ao último boletim atualizam a situação
current = {c["v"]: dict(c, fonte="Boletim do grupo") for c in d["current"]}
refT = lastT
for r in REG:
    t = P(r["quando"])
    if t <= lastT or r["tipo"].startswith("prog_"):
        continue
    v = r["embarcacao"]; refT = max(refT, t); ts = F(t)
    if r["tipo"] == "saida_continente":
        current[v] = {"v": v, "st": "NAV", "dt": ts, "dep": ts, "arr": None, "berth": None, "ret": False, "fonte": "Registro da equipe", "orig": r.get("origem")}
    elif r["tipo"] == "chegada_fundeio":
        current[v] = dict(current.get(v, {"v": v, "dep": None, "berth": None, "ret": False}), st="FUN", dt=ts, arr=ts, fonte="Registro da equipe")
    elif r["tipo"] == "atracacao":
        current[v] = dict(current.get(v, {"v": v, "dep": None, "arr": None, "ret": False}), st="ATR", dt=ts, berth=ts, fonte="Registro da equipe")
    elif r["tipo"] == "desatracacao":
        current.pop(v, None)
# Mensagens soltas depois do último boletim (porto, comandantes) também atualizam a situação
for e in sorted(d.get("eventos", []), key=lambda x: x["t"]):
    t = P(e["t"])
    if t <= lastT:
        continue
    v = e["v"]; ts = F(t); refT = max(refT, t)
    c0 = current.get(v)
    if e["tipo"] == "saiu_continente":
        current[v] = {"v": v, "st": "NAV", "dt": ts, "dep": ts, "arr": None, "berth": None, "ret": False, "fonte": "Mensagem no grupo", "orig": e.get("origem")}
    elif e["tipo"] == "fundeou_noronha" and (not c0 or c0["st"] == "NAV"):
        current[v] = dict(c0 or {"v": v, "dep": None, "berth": None, "ret": False}, st="FUN", dt=ts, arr=ts, fonte="Mensagem no grupo")
    elif e["tipo"] == "atracou_noronha" and (not c0 or c0["st"] in ("NAV", "FUN")):
        current[v] = dict(c0 or {"v": v, "dep": None, "arr": None, "ret": False}, st="ATR", dt=ts, berth=ts, fonte="Mensagem no grupo")
    elif e["tipo"] == "saiu_cais_noronha" and c0 and c0["st"] == "ATR":
        current.pop(v, None)
d["current"] = list(current.values())
lastT_boletim = lastT
lastT = refT

cur = []
for c in d["current"]:
    v = c["v"]; st = {"NAV": "Navegando", "FUN": "Fundeio", "ATR": "Atracado"}[c["st"]]
    since = P(c["dt"]) or P(c["dep"] if c["st"] == "NAV" else c["arr"] if c["st"] == "FUN" else c["berth"])
    el = (lastT - since).total_seconds() / 3600 if since else 0
    orig = c.get("orig") or next((r["origem"] for r in reversed(rows) if r["embarcacao"] == v and r["origem"] != "Não informado"), "Não informado")
    rec = {"embarcacao": v, "empresa": "Além Mar" if v in ALEM_MAR else "Outras operadoras", "situacao": st,
           "desde": F(since), "horas_na_situacao": round(el, 1) if since else None,
           "origem": orig, "proximo_evento": None, "previsao_tipo": None, "alerta": ""}
    if st == "Navegando":
        sample, txt = transit_model(v, orig)
        rec.update(proximo_evento="Chegada ao fundeio", previsao_tipo="Estimativa", **forecast(since, el, sample, txt))
    elif st == "Fundeio":
        pr = today_prog.get(("Atracação", v))
        f = forecast(since, el, espera60, f"esperas no fundeio de todos os barcos nos últimos 60 dias")
        rec.update(proximo_evento="Atracação", previsao_tipo="Estimativa", **f)
        if pr:
            rec.update(previsao=pr["programado"], previsao_min=None, previsao_max=None, previsao_tipo="Programado",
                       metodo=f"Programação {'registrada pela equipe' if pr.get('programado_por') == 'Registro da equipe' else 'anunciada no grupo'} em {datetime.fromisoformat(pr['anunciado_em']):%d/%m às %H:%M}")
    else:
        pr = today_prog.get(("Desatracação", v))
        bt = [r["tempo_atracado_h"] for r in rows if r["embarcacao"] == v and r["tempo_atracado_h"] is not None][-20:]
        f = forecast(since, el, bt, f"últimas {len(bt)} operações do barco no cais")
        rec.update(proximo_evento="Desatracação", previsao_tipo="Estimativa", **f)
        if pr:
            rec.update(previsao=pr["programado"], previsao_min=None, previsao_max=None, previsao_tipo="Programado",
                       metodo=f"Programação {'registrada pela equipe' if pr.get('programado_por') == 'Registro da equipe' else 'anunciada no grupo'} em {datetime.fromisoformat(pr['anunciado_em']):%d/%m às %H:%M}")
    if rec.get("status_previsao") in ("Acima do típico", "Acima de todos os registros"):
        rec["alerta"] = {"Navegando": "Travessia mais longa que o típico", "Fundeio": "Espera no fundeio acima do típico", "Atracado": "Operação no cais mais longa que o típico"}[st]
    rec["boletim"] = d["lastReport"]["t"]; rec["boletim_por"] = d["lastReport"]["by"]
    rec["referencia"] = F(lastT); rec["fonte_situacao"] = c.get("fonte", "Boletim do grupo")
    cur.append(rec)
# ---------------- posições AIS (coletor no GitHub), quando disponível ----------------
import math
AIS = json.load(open(os.environ["AIS_JSON"])) if os.environ.get("AIS_JSON") and os.path.exists(os.environ["AIS_JSON"]) else {}
LUGARES = [("Porto do Recife", -8.0631, -34.8711, 4), ("Porto de Natal", -5.7793, -35.2009, 4), ("Fernando de Noronha", -3.8337, -32.4044, 9)]


def km(a1, o1, a2, o2):
    t = math.pi / 180
    h = math.sin((a2 - a1) * t / 2) ** 2 + math.cos(a1 * t) * math.cos(a2 * t) * math.sin((o2 - o1) * t / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))


def utc_local(txt):
    try:
        return datetime.strptime(txt[:19], "%Y-%m-%dT%H:%M:%S") - timedelta(hours=3)
    except Exception:
        return None


mmsi_de = {v: str((CFG.get(v) or {}).get("mmsi") or "") for v in CFG}
pos_out = []
for mmsi, p in ((AIS.get("posicoes") or {}).items()):
    nome = next((v for v, m in mmsi_de.items() if m == mmsi), p.get("embarcacao"))
    t = utc_local(p.get("quando_utc", ""))
    if not t:
        continue
    lugar = next((n for n, la, lo, r in LUGARES if km(p["lat"], p["lon"], la, lo) <= r), None)
    dn = km(p["lat"], p["lon"], -3.8337, -32.4044)
    pos_out.append({"embarcacao": nome, "empresa": "Além Mar" if nome in ALEM_MAR else "Outras operadoras", "mmsi": mmsi,
                    "lat": p["lat"], "lon": p["lon"], "quando": F(t), "idade_h": round((max(lastT, t) - t).total_seconds() / 3600, 1),
                    "local": lugar or f"Em mar, a {round(dn)} km de Noronha", "velocidade_nos": p.get("velocidade_nos"),
                    "rumo": p.get("rumo"), "status_ais": p.get("status_ais") or "Não informado", "destino_ais": p.get("destino_ais") or ""})
pos_out.sort(key=lambda r: r["quando"], reverse=True)
json.dump(pos_out, open(f"{outdir}/posicoes_ais.json", "w"), ensure_ascii=False)
ais_by = {r["embarcacao"]: r for r in pos_out}
for rec in cur:
    a = ais_by.get(rec["embarcacao"])
    if not a:
        continue
    rec.update(ais_lat=a["lat"], ais_lon=a["lon"], ais_quando=a["quando"], ais_local=a["local"], ais_velocidade=a["velocidade_nos"])
    recente = a["idade_h"] <= 6
    if recente and rec["situacao"] == "Navegando" and a["local"] in ("Porto do Recife", "Porto de Natal") and (a["velocidade_nos"] or 0) < 1 and P(a["quando"]) > P(rec["desde"] or "2000-01-01T00:00") + timedelta(hours=3):
        rec["alerta"] = f"GPS mostra o barco parado no {a['local']} às {P(a['quando']):%d/%m %H:%M}; o boletim pode estar desatualizado"
    elif recente and rec["situacao"] == "Navegando" and a["local"] == "Fernando de Noronha":
        rec["alerta"] = f"GPS mostra o barco já em Noronha às {P(a['quando']):%d/%m %H:%M}; o boletim ainda não registrou a chegada"
json.dump(cur, open(f"{outdir}/situacao_atual.json", "w"), ensure_ascii=False)

# situação de cada viagem no histórico
for r in rows:
    r["situacao_viagem"] = ("Em andamento" if r["em_andamento"] else
                            "Completa" if (r["chegada_fundeio"] or r["atracacao"]) and r["saida_continente"] else
                            "Sem saída registrada" if (r["chegada_fundeio"] or r["atracacao"]) else "Sem chegada registrada")
json.dump(rows, open(f"{outdir}/viagens.json", "w"), ensure_ascii=False)

# ---------------- registros da equipe (sem autor) ----------------
d60r = (lastT - timedelta(days=60)).strftime("%Y-%m-%dT%H:%M")
regs_out = [{"id": r.get("id") or f"{r['quando']}-{r['embarcacao']}-{r['tipo']}", "quando": r["quando"][:16], "embarcacao": r["embarcacao"],
             "empresa": "Além Mar" if r["embarcacao"] in ALEM_MAR else "Outras operadoras", "tipo": TIPOS[r["tipo"]],
             "origem": r.get("origem") or "", "observacao": (r.get("obs") or "")[:200], "registrado_em": (r.get("criado_em") or "")[:16]}
            for r in REG if r["quando"] >= d60r]
regs_out.sort(key=lambda r: r["quando"], reverse=True)
json.dump(regs_out, open(f"{outdir}/registros.json", "w"), ensure_ascii=False)

# ---------------- cadastro da frota ----------------
ALIASES = {"ALRO": "Alro", "PORTO VALE XXI": "Porto Vale XXI, Porto do Vale, Porto do Valle, Porto Vale", "AMBIPAR 440": "Ambipar 440, Ambipar",
           "NORONHA LOG": "Noronha Log, NoronhaLog, Noronha-Log", "ROCKY I": "Rocky I, Rocky, Rock I, Rocky l", "LH LÁBARO": "LH Lábaro, LH Labaro, Lábaro",
           "ARGONAUTA": "Argonauta", "SANTA MARIA": "Santa Maria", "ILHA F. DE NORONHA": "Ilha F. de Noronha, Ilha Fernando de Noronha, Ilha F Noronha, IFN",
           "SANTA TERESA": "Santa Teresa", "FAROL DAS ROCAS": "Farol das Rocas", "APOCALIPSE H": "Apocalipse H, Apocalipse",
           "SEAWOLF I": "Seawolf I, Seawolf, Sea Wolf", "BURRA LEITEIRA": "Burra Leiteira", "GIOVANNA I": "Giovanna I, Giovanna, Geovanna"}
cad = []
for v in d["focus"]:
    rs = [r for r in rows if r["embarcacao"] == v]
    oc = collections.Counter(r["origem"] for r in rs if r["origem"] != "Não informado" and not r["origem_estimada"])
    now = next((c for c in cur if c["embarcacao"] == v), None)
    cf = CFG.get(v, {})
    cad.append({"embarcacao": v, "empresa": "Além Mar" if v in ALEM_MAR else "Outras operadoras",
                "nomes_alternativos": ", ".join(cf.get("aliases_confirmados") or []) or ALIASES.get(v, ""),
                "nomes_confirmados": bool(cf.get("aliases_confirmados")),
                "imo": str(cf.get("imo") or "Não informado"), "mmsi": str(cf.get("mmsi") or "Não informado"),
                "operadora": cf.get("operadora") or "Não informado",
                "porto_habitual": oc.most_common(1)[0][0] if oc else "Não informado",
                "situacao_atual": now["situacao"] if now else "Fora do último boletim",
                "ultima_viagem": max((r["data_ref"] for r in rs), default=None),
                "viagens_registradas": len(rs)})
json.dump(cad, open(f"{outdir}/frota.json", "w"), ensure_ascii=False)

print("viagens", len(rows), "| programacao", len(prog), "| cadastro", len(cad))
bt = [r for r in rows if r["erro_previsao_h"] is not None]
print("backtest n", len(bt), "dentro ±6h:", round(sum(abs(r['erro_previsao_h']) <= 6 for r in bt) / len(bt) * 100, 1), "%")
pr = [r for r in prog if r["desvio_h"] is not None]
print("programação com realizado:", len(pr), "pontual ±1h:", round(sum(abs(r['desvio_h']) <= 1 for r in pr) / len(pr) * 100, 1), "%")
for c in cur: print(c["embarcacao"], c["situacao"], c["proximo_evento"], c["previsao"], c["previsao_tipo"], c["alerta"], "|", c["metodo"])
