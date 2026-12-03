"""Previsão das janelas de atracação no Porto de Santo Antônio (Fernando de Noronha).

Uso: python3 janelas.py <pasta com viagens.json, programacao.json, situacao_atual.json, frota.json> \
                        <perfil_cais.json> <saida janelas_cais.json>

Como a previsão é feita
1. Regras do cais (perfil_cais.json, ver estudo_cais.py): cabem até 2 barcos; barcos exclusivos
   entram e saem sozinhos; barcos médios só dividem com um pequeno; pequenos dividem com qualquer
   barco que não seja exclusivo.
2. Maré (mare.py): cada barco tem a sua janela de maré, aprendida das manobras programadas pelo
   porto no histórico: quanto tempo antes/depois da preamar ele costuma manobrar e a altura mínima
   de maré com que já atracou (o que reflete o calado). Barcos que quase sempre desatracam perto da
   preamar também esperam a maré para sair.
3. Permanência no cais: valor típico (mediana) das últimas atracações de cada barco, que acerta mais que a média
   nos testes; a média aparece no painel só para leitura.
4. Simulação: a partir do último boletim, a fila (fundeio + navegando, por ordem de chegada) é
   encaixada no cais respeitando as regras e as janelas de maré. Manobras já programadas no grupo
   são mantidas no horário anunciado.

Todos os horários estão no relógio dos boletins do porto (hora de Noronha, UTC-2).
"""
import collections, importlib.util, json, math, os, statistics, sys
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("mare_radar", os.path.join(HERE, "mare.py"))
mare = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(mare)

STEP = timedelta(minutes=10)
ESPACO = timedelta(minutes=20)        # intervalo mínimo entre a saída de um barco e a entrada do próximo
PREP = timedelta(minutes=30)
LUZ = timedelta(minutes=20)           # tolerância de claridade antes do nascer e depois do pôr do sol          # do fundeio até poder atracar
HORIZONTE = timedelta(days=10)
PISO = {"exclusivo": (1.6, -2.5), "medio": (1.3, -3.0), "pequeno": (0.9, -3.0)}  # maré mínima e antecedência máxima por classe (calado)
DEF_CLS = {  # valores de reserva quando o barco tem pouco histórico
    "exclusivo": {"lo": -2.0, "hi": 1.0, "hmin": 1.75, "dur": 30.0},
    "medio": {"lo": -2.0, "hi": 1.0, "hmin": 1.65, "dur": 20.0},
    "pequeno": {"lo": -2.5, "hi": 1.5, "hmin": 1.3, "dur": 12.0},
}


def P(s):
    return datetime.fromisoformat(s) if s else None


def F(t):
    return t.strftime("%Y-%m-%dT%H:%M") if t else None


def q(a, p):
    a = sorted(a)
    if not a:
        return None
    k = (len(a) - 1) * p
    i = int(math.floor(k)); j = min(i + 1, len(a) - 1)
    return a[i] + (a[j] - a[i]) * (k - i)


class Tide:
    """Maré pré-calculada em passos de 10 min, com a preamar mais próxima de cada instante."""

    def __init__(self, ini, fim):
        self.M = mare.Mare(fuso=-2)
        self.ini = ini - timedelta(hours=8)
        n = int((fim - self.ini) / STEP) + 100
        self.h = [self.M.altura(self.ini + i * STEP) for i in range(n)]
        # extremos direto da série (com refino parabólico)
        self.ext = []
        for i in range(1, n - 1):
            a, b, c = self.h[i - 1], self.h[i], self.h[i + 1]
            if (b > a and b >= c) or (b < a and b <= c):
                den = a - 2 * b + c
                x = 0.5 * (a - c) / den if den else 0.0
                te = self.ini + STEP * (i + x)
                self.ext.append((te.replace(second=0, microsecond=0), round(b - 0.25 * (a - c) * x, 2), "PM" if b > a else "BM"))
        self.pms = [e for e in self.ext if e[2] == "PM"]
        # luz do dia: a Marinha não permite manobra à noite (nascer − 20 min até pôr do sol + 20 min)
        self.dia = [False] * n
        cache = {}
        for i in range(n):
            t = self.ini + i * STEP
            k = t.date()
            if k not in cache:
                a, b = mare.sol(k)
                cache[k] = (a - LUZ, b + LUZ)
            a, b = cache[k]
            self.dia[i] = a <= t <= b
        self.sol = cache
        # para cada passo: índice da preamar mais próxima
        self.near = [0] * n
        k = 0
        for i in range(n):
            t = self.ini + i * STEP
            while k + 1 < len(self.pms) and abs((self.pms[k + 1][0] - t).total_seconds()) <= abs((self.pms[k][0] - t).total_seconds()):
                k += 1
            self.near[i] = k

    def i(self, t):
        return max(0, min(len(self.h) - 1, int(round((t - self.ini) / STEP))))

    def alt(self, t):
        return self.h[self.i(t)]

    def pm(self, t):
        return self.pms[self.near[self.i(t)]]

    def rel(self, t):
        return (t - self.pm(t)[0]).total_seconds() / 3600

    def ok(self, t, lo, hi, hmin):
        if not self.dia[self.i(t)]:
            return False
        r = self.rel(t)
        return lo <= r <= hi and self.alt(t) >= hmin

    def luz(self, t):
        return self.dia[self.i(t)]

    def proxima(self, t, lo, hi, hmin, limite=None):
        limite = limite or t + HORIZONTE
        while t <= limite:
            if self.ok(t, lo, hi, hmin):
                return t
            t += STEP
        return None

    def janela(self, t, lo, hi, hmin):
        """Trecho contínuo da janela de maré que contém t."""
        a = b = t
        while self.ok(a - STEP, lo, hi, hmin):
            a -= STEP
        while self.ok(b + STEP, lo, hi, hmin):
            b += STEP
        return a, b


def tide_global(ini, fim):
    return Tide(ini, fim)


def aprender(viagens, programacao, perfil, tide_hist, ate=None):
    """Parâmetros de cada barco a partir do histórico (só eventos anteriores a `ate`, se dado)."""
    cls = {b["embarcacao"]: b["classe"] for b in perfil["barcos"]}
    rel_a, h_a, rel_d = collections.defaultdict(list), collections.defaultdict(list), collections.defaultdict(list)
    h_d = collections.defaultdict(list)
    for p in programacao:
        t = P(p.get("programado"))
        if not t or (ate and (P(p.get("anunciado_em")) or t) >= ate):
            continue
        if not (tide_hist.ini <= t <= tide_hist.ini + len(tide_hist.h) * STEP):
            continue
        r = tide_hist.rel(t)
        if p["tipo"] == "Atracação":
            rel_a[p["embarcacao"]].append(r); h_a[p["embarcacao"]].append(tide_hist.alt(t))
        elif p["tipo"] == "Desatracação":
            rel_d[p["embarcacao"]].append(r); h_d[p["embarcacao"]].append(tide_hist.alt(t))
    # permanência: atracação realizada -> desatracação realizada seguinte do mesmo barco
    ev = sorted((P(p["realizado"]), p["tipo"], p["embarcacao"]) for p in programacao if p.get("realizado"))
    aberto, dur = {}, collections.defaultdict(list)
    for t, tp, v in ev:
        if ate and t >= ate:
            break
        if tp == "Atracação":
            aberto[v] = t
        elif tp == "Desatracação" and v in aberto:
            h = (t - aberto.pop(v)).total_seconds() / 3600
            if 1 <= h <= 120:
                dur[v].append(h)
    # preferir as permanências confirmadas (mensagem do porto/comandante ou horário anunciado)
    conf, conf2 = collections.defaultdict(list), collections.defaultdict(list)
    for vg in sorted(viagens, key=lambda x: x.get("atracacao") or ""):
        h = vg.get("tempo_atracado_h")
        if "tempo_atracado_h" in (vg.get("excluido_da_media") or []):
            continue
        if not h or h > 72 or (ate and (P(vg.get("desatracacao")) or ate) >= ate):
            continue
        if vg.get("desatracacao_fonte") == "Confirmada em mensagem" and vg.get("atracacao_fonte") == "Confirmada em mensagem":
            conf[vg["embarcacao"]].append(h)
        elif vg.get("desatracacao_fonte") in ("Confirmada em mensagem", "Horário programado (sem confirmação)"):
            conf2[vg["embarcacao"]].append(h)
    for v in set(conf) | set(conf2):
        if len(conf[v]) >= 6:
            dur[v] = conf[v]
        elif len(conf[v]) + len(conf2[v]) >= 4:
            dur[v] = conf2[v] + conf[v]
    for vg in viagens:  # complemento com as viagens (tempo atracado estimado)
        if vg.get("tempo_atracado_h") and len(dur[vg["embarcacao"]]) < 5 and (not ate or (P(vg.get("desatracacao")) or ate) < ate):
            dur[vg["embarcacao"]].append(vg["tempo_atracado_h"])
    par = {}
    nomes = set(cls) | set(rel_a) | {v["embarcacao"] for v in viagens}
    for v in nomes:
        c = cls.get(v, "medio")
        d = DEF_CLS[c]
        ra, ha, rd = rel_a.get(v, []), h_a.get(v, []), rel_d.get(v, [])
        ra_ok = [x for x in ra if abs(x) <= 4]
        o = {"classe": c, "n_atr": len(ra_ok), "n_des": len(rd)}
        if len(ra_ok) >= 6:
            o["lo"] = max(-3.0, round(q(ra_ok, 0.1), 2)); o["hi"] = min(2.5, round(q(ra_ok, 0.9), 2))
            o["hmin"] = round(max(0.6, q(ha, 0.1)), 2)
        else:
            o.update(lo=d["lo"], hi=d["hi"], hmin=d["hmin"])
        o["lo"] = min(o["lo"], -1.0); o["hi"] = max(o["hi"], 0.5)  # janela mínima em torno da preamar
        o["hmin"] = max(o["hmin"], PISO[c][0]); o["lo"] = max(o["lo"], PISO[c][1])
        perto = [x for x in rd if abs(x) <= 2]
        o["sai_na_mare"] = len(rd) >= 6 and len(perto) / len(rd) >= 0.75
        if o["sai_na_mare"]:
            o["des_lo"] = max(-3.0, round(q(perto, 0.1), 2)); o["des_hi"] = min(2.5, round(q(perto, 0.9), 2))
            o["des_lo"] = min(o["des_lo"], -1.0); o["des_hi"] = max(o["des_hi"], 0.5)
            o["des_hmin"] = round(max(0.6, q(h_d[v], 0.1)), 2)
        ds = dur.get(v, [])[-20:]
        o["n_perm"] = len(ds)
        if len(ds) >= 4:
            o["dur"] = round(statistics.median(ds), 1); o["dur_media"] = round(statistics.mean(ds), 1); o["dur_q1"] = round(q(ds, 0.25), 1); o["dur_q3"] = round(q(ds, 0.75), 1)
        else:
            o["dur"] = d["dur"]; o["dur_q1"] = round(d["dur"] * 0.7, 1); o["dur_q3"] = round(d["dur"] * 1.3, 1)
        par[v] = o
    return par


def compat(c1, c2):
    if "exclusivo" in (c1, c2):
        return False
    return "pequeno" in (c1, c2)


class Cais:
    def __init__(self, cap):
        self.cap = cap
        self.occ = []  # dicts: v, cls, ini, fim

    def cabe(self, v, c, ini, fim):
        sob = [o for o in self.occ if o["v"] != v and o["ini"] < fim + ESPACO and ini < o["fim"] + ESPACO]
        for o in sob:
            if not compat(c, o["cls"]):
                return False, o
        # no máximo cap barcos ao mesmo tempo: os que se sobrepõem não podem se sobrepor entre si
        for i in range(len(sob)):
            for j in range(i + 1, len(sob)):
                a, b = sob[i], sob[j]
                if a["ini"] < b["fim"] and b["ini"] < a["fim"] and max(a["ini"], b["ini"], ini) < min(a["fim"], b["fim"], fim):
                    return False, a
        return True, None


def saida_prevista(tide, p, inicio, cedo=None):
    fim = max(inicio + timedelta(hours=p["dur"]), cedo or inicio)
    if p.get("sai_na_mare"):
        t = tide.proxima(fim, p["des_lo"], p["des_hi"], p["des_hmin"])
        return (t or fim), True
    t = fim
    while not tide.luz(t) and t < fim + timedelta(hours=14):
        t += STEP
    return t, False


def simular(estado, ref, par, perfil, tide, programados=None):
    """estado: [{v, empresa, st: 'Atracado'|'Fundeio'|'Navegando', desde, chegada}]"""
    cap = perfil.get("regras", {}).get("capacidade", 2) or 2
    cais = Cais(cap)
    programados = programados or {}
    out = []
    padrao = lambda v: par.get(v) or dict(DEF_CLS["medio"], classe="medio", sai_na_mare=False, dur_q1=14, dur_q3=26, n_atr=0, n_des=0, n_perm=0)
    # 1. barcos já atracados
    for e in [x for x in estado if x["st"] == "Atracado"]:
        p = padrao(e["v"])
        prog = programados.get((e["v"], "Desatracação"))
        if prog and prog >= ref - timedelta(hours=6):
            fim, fonte = max(prog, ref), "Programado"
        else:
            fim, _ = saida_prevista(tide, p, e["desde"], cedo=ref)
            fonte = "Estimativa"
        cais.occ.append({"v": e["v"], "cls": p["classe"], "ini": e["desde"], "fim": fim})
        out.append({"embarcacao": e["v"], "empresa": e.get("empresa"), "classe": p["classe"], "situacao": "Atracado",
                    "chegada": None, "atracacao_prevista": F(e["desde"]), "atracacao_fonte": "Realizada",
                    "desatracacao_prevista": F(fim), "desatracacao_fonte": fonte, "_fim": fim})
    # 2. fila: programados no horário anunciado; demais por ordem de chegada
    fila = [x for x in estado if x["st"] in ("Fundeio", "Navegando")]
    fila.sort(key=lambda x: (0 if (x["v"], "Atracação") in programados else 1, x["chegada"] or ref))
    for e in fila:
        p = padrao(e["v"])
        cheg = e["chegada"] or ref
        base = max(ref, cheg + (PREP if e["st"] == "Navegando" else timedelta(0)))
        prog = programados.get((e["v"], "Atracação"))
        rec = {"embarcacao": e["v"], "empresa": e.get("empresa"), "classe": p["classe"], "situacao": e["st"], "chegada": F(cheg)}
        t_mare = tide.proxima(base, p["lo"], p["hi"], p["hmin"])
        t = None; fonte = "Estimativa"; bloq = None
        if prog and prog >= ref - timedelta(hours=3):
            t = max(prog, ref); fonte = "Programado"
        else:
            cand = t_mare
            primeiro_bloq = None
            while cand and cand <= ref + HORIZONTE:
                fim, _ = saida_prevista(tide, p, cand)
                okc, b = cais.cabe(e["v"], p["classe"], cand, fim)
                if okc:
                    t = cand; break
                primeiro_bloq = b
                cand = tide.proxima(cand + STEP, p["lo"], p["hi"], p["hmin"])
            bloq = primeiro_bloq
        if not t:
            rec.update(atracacao_prevista=None, motivo="Sem janela nos próximos 10 dias com as regras atuais", confianca="Baixa")
            out.append(rec); continue
        fim, saimare = saida_prevista(tide, p, t)
        progd = programados.get((e["v"], "Desatracação"))
        if progd and progd > t:
            fim = progd
        cais.occ.append({"v": e["v"], "cls": p["classe"], "ini": t, "fim": fim})
        pm_t, pm_h, _ = tide.pm(t)
        ja, jb = tide.janela(t, p["lo"], p["hi"], p["hmin"]) if tide.ok(t, p["lo"], p["hi"], p["hmin"]) else (None, None)
        # motivo
        if fonte == "Programado":
            motivo = "Atracação anunciada no grupo"
        elif bloq is not None and t_mare and t > t_mare + timedelta(hours=1):
            nb = bloq["v"]
            if bloq["cls"] == "exclusivo":
                motivo = f"Aguarda a saída do {nb}, que ocupa o cais sozinho"
            elif p["classe"] == "exclusivo":
                motivo = f"Aguarda o cais esvaziar (saída do {nb}): este barco atraca sozinho"
            elif p["classe"] == "medio" and bloq["cls"] == "medio":
                motivo = f"Aguarda a saída do {nb}: dois barcos médios não dividem o cais"
            else:
                motivo = f"Aguarda vaga no cais (saída do {nb})"
            rec["aguarda"] = nb
        elif t_mare and base < t_mare - timedelta(hours=1) and not tide.luz(base):
            motivo = "Aguarda o dia clarear: a Marinha não permite manobra à noite"
        elif t_mare and base < t_mare - timedelta(hours=1):
            motivo = f"Aguarda maré: precisa de pelo menos {str(p['hmin']).replace('.', ',')} m, perto da preamar"
        else:
            motivo = "Cais livre na primeira maré após a chegada"
        # confiança
        horiz = (t - ref).total_seconds() / 3600
        if fonte == "Programado":
            conf = "Alta"
        elif horiz <= 36 and e["st"] == "Fundeio" and not rec.get("aguarda"):
            conf = "Média"
        elif horiz <= 48:
            conf = "Média" if e["st"] == "Fundeio" else "Baixa"
        else:
            conf = "Baixa"
        prox = tide.proxima((jb or t) + timedelta(hours=3), p["lo"], p["hi"], p["hmin"])
        rec.update(atracacao_prevista=F(t), atracacao_fonte=fonte, janela_ini=F(ja), janela_fim=F(jb), fora_da_janela=ja is None,
                   preamar=F(pm_t), preamar_altura=pm_h, mare_no_horario=round(tide.alt(t), 2),
                   proxima_janela=F(prox), desatracacao_prevista=F(fim),
                   desatracacao_fonte="Programado" if progd and progd > t else ("Estimativa (na maré)" if saimare else "Estimativa"),
                   espera_h=round((t - cheg).total_seconds() / 3600, 1) if cheg else None,
                   motivo=motivo, confianca=conf, _fim=fim)
        out.append(rec)
    for r in out:
        r.pop("_fim", None)
    return out, cais.occ


def estado_atual(situacao):
    est = []
    for r in situacao:
        st = r["situacao"]
        if st not in ("Atracado", "Fundeio", "Navegando"):
            continue
        cheg = P(r["desde"]) if st == "Fundeio" else (P(r["previsao"]) if st == "Navegando" else None)
        est.append({"v": r["embarcacao"], "empresa": r.get("empresa"), "st": st, "desde": P(r["desde"]), "chegada": cheg})
    return est


def programados_de(programacao, ref):
    out = {}
    for p in programacao:
        if p.get("situacao") == "Previsto" and p.get("programado"):
            t = P(p["programado"])
            if t >= ref - timedelta(hours=6):
                k = (p["embarcacao"], p["tipo"])
                out[k] = min(out.get(k, t), t)
    return out


def main(pasta, perfil_path, out_path):
    L = lambda n: json.load(open(os.path.join(pasta, n + ".json")))
    viagens, programacao, situacao = L("viagens"), L("programacao"), L("situacao_atual")
    try:
        frota = L("frota")
    except Exception:
        frota = []
    perfil = json.load(open(perfil_path))
    empresa = {f["embarcacao"]: f.get("empresa") for f in frota}
    ref = max(P(r["boletim"]) for r in situacao) if situacao else datetime.now()
    hist_ini = min((P(p["programado"]) for p in programacao if p.get("programado")), default=ref - timedelta(days=400))
    tide_hist = Tide(hist_ini, ref + timedelta(days=20))
    par = aprender(viagens, programacao, perfil, tide_hist)
    progs = programados_de(programacao, ref)
    est = estado_atual(situacao)
    prev, occ = simular(est, ref, par, perfil, tide_hist, progs)
    # curva de maré e preamares
    curva = []
    t = ref - timedelta(hours=12)
    while t <= ref + timedelta(days=7):
        curva.append({"t": F(t), "h": round(tide_hist.alt(t), 2)}); t += timedelta(minutes=20)
    sois = [{"dia": k.isoformat(), "nascer": F(a + LUZ), "por": F(b - LUZ)} for k, (a, b) in sorted(tide_hist.sol.items())
            if ref - timedelta(days=1) <= datetime(k.year, k.month, k.day) <= ref + timedelta(days=8)]
    mares = [{"t": F(a), "h": h, "tipo": "Preamar" if k == "PM" else "Baixa-mar", "de_dia": tide_hist.luz(a)} for a, h, k in tide_hist.ext
             if ref - timedelta(hours=12) <= a <= ref + timedelta(days=7)]
    perfis = []
    pc = {b["embarcacao"]: b for b in perfil["barcos"]}
    ativos = {f["embarcacao"] for f in frota} or set(pc)
    for v in sorted(ativos, key=lambda x: (["exclusivo", "medio", "pequeno"].index(par.get(x, {}).get("classe", "medio")), x)):
        p = par.get(v); b = pc.get(v, {})
        if not p:
            continue
        perfis.append({
            "embarcacao": v, "empresa": empresa.get(v), "classe": p["classe"],
            "classe_origem": b.get("classe_origem", "Sem histórico de cais"),
            "pct_sozinho": b.get("pct_sozinho"), "boletins_atracado": b.get("boletins_atracado"),
            "dividiu_com": ", ".join(f"{d['embarcacao']} ({d['boletins']})" for d in b.get("dividiu_com", [])[:5]) or "—",
            "mare_min_m": p["hmin"], "janela_antes_h": round(-p["lo"], 1), "janela_depois_h": round(p["hi"], 1),
            "sai_na_mare": p["sai_na_mare"], "permanencia_h": p["dur"], "permanencia_media_h": p.get("dur_media", p["dur"]), "permanencia_q1_h": p["dur_q1"], "permanencia_q3_h": p["dur_q3"],
            "n_manobras": p["n_atr"], "n_permanencias": p["n_perm"],
        })
    ocup = [{"embarcacao": o["v"], "classe": o["cls"], "empresa": empresa.get(o["v"]), "ini": F(o["ini"]), "fim": F(o["fim"]),
             "previsto": o["ini"] > ref} for o in occ]
    # dados para o simulador no navegador (janelas.js refaz a mesma simulação com os cenários do usuário)
    t0 = ref - timedelta(days=1)
    i0 = tide_hist.i(t0)
    n = int(timedelta(days=17) / STEP)
    trav = collections.defaultdict(lambda: collections.defaultdict(list))
    for vg in sorted(viagens, key=lambda x: x.get("data_ref") or ""):
        if vg.get("travessia_h") and vg.get("origem") and "travessia_h" not in (vg.get("excluido_da_media") or []):
            trav[vg["embarcacao"]][vg["origem"]].append(vg["travessia_h"])
    travessia = {}
    for v, por in trav.items():
        travessia[v] = {}
        for o, xs in por.items():
            xs = xs[-15:]
            travessia[v][o] = {"med": round(statistics.median(xs), 1), "media": round(statistics.mean(xs), 1), "q1": round(q(xs, 0.25), 1), "q3": round(q(xs, 0.75), 1), "n": len(xs)}
    chaves = ("classe", "lo", "hi", "hmin", "sai_na_mare", "des_lo", "des_hi", "des_hmin", "dur", "dur_q1", "dur_q3")
    sim = {
        "ref": F(ref), "t0": F(tide_hist.ini + i0 * STEP), "passo_min": int(STEP.total_seconds() // 60),
        "h": [round(x, 2) for x in tide_hist.h[i0:i0 + n]],
        "dia": "".join("1" if x else "0" for x in tide_hist.dia[i0:i0 + n]),
        "pms": [F(a) for a, h, k in tide_hist.pms if t0 - timedelta(hours=12) <= a <= t0 + timedelta(days=17, hours=12)],
        "par": {v: {k: p[k] for k in chaves if k in p} for v, p in par.items()},
        "travessia": travessia,
        "estado": [{"v": e["v"], "st": e["st"], "desde": F(e["desde"]), "chegada": F(e["chegada"])} for e in est],
        "programados": [[v, tp, F(t)] for (v, tp), t in progs.items()],
        "capacidade": perfil.get("regras", {}).get("capacidade", 2),
        "empresa": empresa,
        "frota": sorted(ativos),
        "espaco_min": int(ESPACO.total_seconds() // 60), "prep_min": int(PREP.total_seconds() // 60),
        "horizonte_dias": HORIZONTE.days,
    }
    data = {
        "sim": sim,
        "gerado_em": datetime.now().strftime("%Y-%m-%dT%H:%M"),
        "referencia": F(ref), "fuso": "Hora de Noronha (UTC−2), o mesmo relógio dos boletins do porto",
        "previsoes": [dict(r, empresa=r.get("empresa") or empresa.get(r["embarcacao"])) for r in prev],
        "ocupacao": ocup, "mares": mares, "sol": sois, "curva": curva, "perfis": perfis,
        "regras": perfil.get("regras"), "estudo": {"boletins": perfil.get("boletins"), "periodo": perfil.get("periodo")},
        "mare_fonte": tide_hist.M.info.get("origem"), "acuracia": perfil.get("acuracia"), "avisos_cais": perfil.get("avisos", []),
    }
    json.dump(data, open(out_path, "w"), ensure_ascii=False)
    return data


if __name__ == "__main__":
    d = main(*sys.argv[1:4])
    print("referência", d["referencia"])
    for r in d["previsoes"]:
        print(f"{r['embarcacao']:16s} {r['situacao']:9s} atr {r.get('atracacao_prevista')} des {r.get('desatracacao_prevista')} · {r.get('motivo', '')} [{r.get('confianca', '')}]")
