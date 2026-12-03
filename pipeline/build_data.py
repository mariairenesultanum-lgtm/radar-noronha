"""Reconstroi viagens Recife/Natal -> Noronha a partir dos boletins do grupo Navios Noronha."""
import json, re, sys, statistics, collections
from datetime import datetime, timedelta

msgs = json.load(open(sys.argv[1]))
OUT = sys.argv[2]

VESSELS = [
    ("ALRO", r"\b(ALRO|AURO|ALTRO)\b"),
    ("SANTA MARIA", r"\bS[AS]?N[AT]{1,2}A?\s*[MN]ARIA\b"),
    ("SANTA TERESA", r"\bSAN?A?TA\s*T[WE]{1,2}[RE]{0,2}[EZS]{1,2}A\b|\bSANTA\s*TERESA\b"),
    ("NOÉ", r"\bN[OÓ][EÉ]\b"),
    ("APOCALIPSE H", r"\bAP[OÓ]?CALIPSE\b"),
    ("ARGONAUTA", r"\bARGON[I]?AUTA\b"),
    ("ROCKY I", r"\bROCK[Y]?\s*[IL1]?\b"),
    ("PORTO VALE XXI", r"\bP[OR]{1,2}[TO]{1,2}\s*(DO\s*|O\s*|D\s*)?VALL?E\b|\bPORTOVALE\b"),
    ("AMBIPAR 440", r"\bAMBIPAR\b"),
    ("NORONHA LOG", r"\bNORONHA\s*-?\s*LOG\b"),
    ("TOPA TUDO", r"\bTOPA\s*TUDO\b"),
    ("FAROL DAS ROCAS", r"\bFAROL\s*DAS\s*[RT][OI][CÇ]AS\b"),
    ("GIOVANNA I", r"\bG[IE]{1,2}OVANN?A\b"),
    ("LH LÁBARO", r"\bL[ÁA]BARO\b"),
    ("ILHA F. DE NORONHA", r"\b[I]?LHA\b"),
    ("SLB HARMONIA", r"\bHARM[OÔ]NIA"),
    ("BURRA LEITEIRA", r"\bBURRA\s*LEITEIRA\b"),
    ("CONCÓRDIA", r"\bCON[CV][OÓI]R?DIA\b|\bCONC[OÓ]RDIA\b"),
    ("SEAWOLF I", r"\bSE[A]?\s*WOLF\b"),
    ("DOM ISAAC XII", r"\bDO\.?\s*M+\s*IS+A+C\b"),
    ("THOR NORONHA", r"\bTHOR\b"),
    ("MISTER NR", r"\b(MISTER|MR)\.?\s*NR\b"),
]
VRX = [(n, re.compile(p, re.I)) for n, p in VESSELS]
FOCUS = ["NORONHA LOG", "ROCKY I", "LH LÁBARO", "AMBIPAR 440", "ARGONAUTA", "SANTA MARIA",
         "ILHA F. DE NORONHA", "PORTO VALE XXI", "ALRO", "SANTA TERESA", "FAROL DAS ROCAS",
         "APOCALIPSE H", "SEAWOLF I", "BURRA LEITEIRA", "GIOVANNA I"]

# Configuração vinda da Central de Operações (cadastro, apelidos, barcos ativos)
import os as _os
CENTRAL = json.load(open(_os.environ["CENTRAL_JSON"])) if _os.environ.get("CENTRAL_JSON") and _os.path.exists(_os.environ["CENTRAL_JSON"]) else {}
_cfg = (CENTRAL.get("config") or {}).get("frota") or []
if _cfg:
    _known = {n for n, _ in VESSELS}
    for _v in _cfg:
        _name = str(_v.get("embarcacao", "")).strip().upper()
        if not _name:
            continue
        _alts = [a.strip() for a in ([_v.get("embarcacao", "")] + list(_v.get("aliases_confirmados") or [])) if a and len(a.strip()) >= 3]
        _pat = "|".join(r"\b" + re.escape(a).replace(r"\ ", r"\s*") + r"\b" for a in _alts)
        if _name in _known:
            VRX = [(n, re.compile(rx.pattern + "|" + _pat, re.I)) if n == _name and _pat else (n, rx) for n, rx in VRX]
        elif _pat:
            VRX.append((_name, re.compile(_pat, re.I)))
    FOCUS = [str(v["embarcacao"]).strip().upper() for v in _cfg if v.get("ativo", True)]


def find_vessels(line):
    found = []
    for n, rx in VRX:
        m = rx.search(line)
        if m:
            found.append((m.start(), n))
    # "ILHA" só conta se não for parte de outra coisa
    found.sort()
    return [n for _, n in found]


def mdt(s):
    return datetime.fromisoformat(s)


def parse_stamp(line, msg_t):
    """Extrai data/hora declarada na linha."""
    l = line.upper()
    dm = re.search(r"(\d{1,2})\s*/\s*(\d{1,2})(?:\s*/\s*\d{2,4})?", l)
    rest = l[dm.end():] if dm else l
    tm = re.search(r"(\d{1,2})\s*(?::|H)\s*:?\s*(\d{2})?|(?:ÀS|AS|ÁS|-)\s*(\d{1,2})\s*(?:H|HRS|$)", rest)
    hh = mm = None
    if tm:
        if tm.group(1) is not None:
            hh = int(tm.group(1)); mm = int(tm.group(2) or 0)
        else:
            hh = int(tm.group(3)); mm = 0
        if hh > 23 or mm > 59:
            hh = mm = None
    if dm:
        d, mo = int(dm.group(1)), int(dm.group(2))
        if not (1 <= d <= 31 and 1 <= mo <= 12):
            return None
        y = msg_t.year
        if mo > msg_t.month + 1:
            y -= 1
        if mo == 1 and msg_t.month == 12:
            y += 1
        try:
            dt = datetime(y, mo, d, hh or 0, mm or 0)
        except ValueError:
            return None
        if dt > msg_t + timedelta(days=2) or dt < msg_t - timedelta(days=25):
            return None
        return dt
    if hh is not None:
        dt = msg_t.replace(hour=hh, minute=mm, second=0)
        if dt > msg_t + timedelta(minutes=30):
            dt -= timedelta(days=1)
        return dt
    return None


# ---------- 1. Boletins ----------
SEC = {"NAV": re.compile(r"NAVEGANDO", re.I), "FUN": re.compile(r"FUNDEAD|FUNDEIO", re.I),
       "ATR": re.compile(r"^\W*ATRACAD", re.I)}
reports = []
for m in msgs:
    head = m["text"][:60]
    if not re.search(r"\*\s*ROTA", head):
        continue
    t = mdt(m["t"])
    sec = None
    entries = {}
    for raw in m["text"].split("\n")[1:]:
        line = re.sub(r"[\*_‎]", " ", raw).replace("<Mensagem editada>", "").strip()
        if not line:
            continue
        hit = None
        for k, rx in SEC.items():
            if rx.search(line) and len(line) < 30:
                hit = k
        if hit:
            sec = hit
            continue
        if sec is None or re.search(r"CLAREOU|LIVRE|AGUARDANDO|VOLTOU|^AP[OÓ]S", line, re.I):
            continue
        vs = find_vessels(line)
        if not vs:
            continue
        retorno = bool(re.search(r"RETORNO", line, re.I))
        stamp = parse_stamp(line, t) if len(vs) == 1 else None
        for v in vs:
            # o mesmo barco listado em duas seções (esqueceram de tirar de "navegando"): vale a mais avançada
            if v not in entries or {"NAV": 0, "FUN": 1, "ATR": 2}[sec] > {"NAV": 0, "FUN": 1, "ATR": 2}[entries[v]["st"]]:
                entries[v] = {"st": sec, "dt": stamp, "ret": retorno}
    if entries:
        reports.append({"t": t, "e": entries, "sender": m["sender"]})
reports.sort(key=lambda r: r["t"])
print("boletins:", len(reports))

# ---------- 2. Eventos avulsos (mensagens de comandantes, agências e do porto) ----------
import importlib.util as _ilu
_sp = _ilu.spec_from_file_location("eventos_radar", _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "eventos.py"))
_ev = _ilu.module_from_spec(_sp); _sp.loader.exec_module(_ev)
EVT = _ev.extrair(msgs, find_vessels)
SCHED = _ev.alertas(msgs, find_vessels)
ev_by = collections.defaultdict(list)
for e in EVT:
    ev_by[(e["v"], e["tipo"])].append(e)
prog_des = collections.defaultdict(list)
for (dia, tipo, vname), e in SCHED.items():
    if tipo == "Desatracação":
        prog_des[vname].append(e["versoes"][-1])
events = [{"t": e["t"], "v": e["v"], "toNoronha": False} for e in EVT if e["tipo"] == "saiu_cais_noronha"]
print("eventos em mensagens:", dict(collections.Counter(e["tipo"] for e in EVT)))

# ---------- 3. Viagens ----------
ORDER = {"NAV": 0, "FUN": 1, "ATR": 2}
open_v, voyages = {}, []


def close(v, T):
    ov = open_v.pop(v)
    ov["closedAt"] = T
    voyages.append(ov)


def new_voy(v, T):
    ov = {"v": v, "stage": -1, "dep": None, "arr": None, "berth": None, "out": None,
          "first": T, "last": T, "lastAtr": None, "depVotes": collections.Counter(),
          "arrVotes": collections.Counter(), "berthVotes": collections.Counter()}
    open_v[v] = ov
    return ov


for r in reports:
    T = r["t"]
    for v, e in r["e"].items():
        st = e["st"]; dt = e["dt"]
        ov = open_v.get(v)
        if ov:
            gap = (T - ov["last"]).total_seconds() / 3600
            if st == "NAV" and ov["stage"] >= 1 and not e["ret"]:
                close(v, T); ov = None
            elif st == "NAV" and dt and ov["depVotes"]:
                d0 = ov["depVotes"].most_common(1)[0][0]
                if abs((dt - d0).total_seconds()) > 36 * 3600:
                    close(v, T); ov = None
            elif gap > 96:
                close(v, T); ov = None
        if ov is None:
            ov = new_voy(v, T)
        ov["stage"] = max(ov["stage"], ORDER[st])
        ov["last"] = T
        if st == "ATR":
            ov["lastAtr"] = T
        if dt:
            if st == "NAV":
                ov["depVotes"][dt] += 1
            elif st == "FUN" and not e["ret"] and ov["stage"] <= 1:
                ov["arrVotes"][dt] += 1
            elif st == "ATR":
                ov["berthVotes"][dt] += 1
    # ausências
    for v in list(open_v):
        if v in r["e"]:
            continue
        ov = open_v[v]
        gap = (T - ov["last"]).total_seconds() / 3600
        if ov["stage"] == 2:
            close(v, T)
        elif gap > 96:
            close(v, T)
for v in list(open_v):
    open_v[v]["open"] = True
    voyages.append(open_v.pop(v))


def pick(c):
    if not c:
        return None
    # valor mais citado; empate -> mais antigo
    best = max(c.values())
    return min(k for k, n in c.items() if n == best)


def _evs(v, tipo, lo, hi):
    xs = [e for e in ev_by[(v, tipo)] if lo <= e["t"] <= hi]
    # mensagem padrão do porto ("NAVIO X ...") primeiro
    return sorted(xs, key=lambda e: (not e["porto_msg"], e["t"]))


out = []
fix = collections.Counter()
for ov in voyages:
    dep, arr, berth = pick(ov["depVotes"]), pick(ov["arrVotes"]), pick(ov["berthVotes"])
    if arr and dep and arr < dep: arr = None
    if berth and arr and berth < arr: berth = None
    if berth and dep and berth < dep: berth = None
    fim = (ov.get("closedAt") or ov["last"]) + timedelta(hours=12)
    berthSrc = "bol" if berth else None
    # atracação confirmada em mensagem (o boletim às vezes repete o horário de outro barco)
    if ov["stage"] == 2:
        lo = max(dep + timedelta(hours=10) if dep else ov["first"] - timedelta(hours=60), (arr - timedelta(hours=2)) if arr else datetime.min)
        hi = (ov["lastAtr"] or ov["last"]) + timedelta(hours=2)
        cs = _evs(ov["v"], "atracou_noronha", lo, hi)
        if berth:
            cs = [e for e in cs if abs((e["t"] - berth).total_seconds()) <= 30 * 3600]
            cs.sort(key=lambda e: (not e["porto_msg"], abs((e["t"] - berth).total_seconds())))
        if cs:
            if not berth or abs((cs[0]["t"] - berth).total_seconds()) > 1800:
                fix["atracacao_corrigida"] += 1
            berth = cs[0]["t"]; berthSrc = "msg"
    # chegada ao fundeio: mensagem do comandante/agência vale mais que o boletim
    lo = dep + timedelta(hours=10) if dep else ov["first"] - timedelta(hours=48)
    cs = _evs(ov["v"], "fundeou_noronha", lo, (berth or fim))
    if arr:
        cs = [e for e in cs if abs((e["t"] - arr).total_seconds()) <= 18 * 3600]
    if cs:
        t_msg = min(e["t"] for e in cs)
        if not arr:
            fix["chegada_de_mensagem"] += 1
        elif abs((t_msg - arr).total_seconds()) > 3600:
            fix["chegada_corrigida"] += 1
        arr = t_msg
    # saída do continente: idem
    cs = _evs(ov["v"], "saiu_continente", (dep - timedelta(hours=18)) if dep else ov["first"] - timedelta(hours=72), (arr or berth or ov["first"]))
    if dep:
        cs = [e for e in cs if abs((e["t"] - dep).total_seconds()) <= 18 * 3600]
    if cs:
        t_msg = max(e["t"] for e in cs)
        if not dep:
            fix["saida_de_mensagem"] += 1
        elif abs((t_msg - dep).total_seconds()) > 3600:
            fix["saida_corrigida"] += 1
        dep = t_msg
    if arr and berth and arr > berth:
        arr = None
    outT = None; outSrc = None
    if ov["stage"] == 2 and not ov.get("open"):
        lo = (berth or ov["lastAtr"]) + timedelta(minutes=5 if berthSrc == "msg" else 30)
        hi = min(ov["closedAt"] + timedelta(hours=12), lo + timedelta(hours=120))
        cs = _evs(ov["v"], "saiu_cais_noronha", lo, hi)
        if cs:
            outT = min(e["t"] for e in cs if e["porto_msg"] == cs[0]["porto_msg"]); outSrc = "msg"
            # saiu e voltou a atracar (ex.: swell): vale a última permanência contínua
            for _ in range(3):
                re_atr = [e["t"] for e in ev_by[(ov["v"], "atracou_noronha")] if outT + timedelta(minutes=5) <= e["t"] <= hi]
                if not re_atr:
                    break
                nxt = [e["t"] for e in ev_by[(ov["v"], "saiu_cais_noronha")] if re_atr[0] + timedelta(minutes=5) <= e["t"] <= hi + timedelta(hours=24)]
                if not nxt:
                    break
                berth, outT = re_atr[0], nxt[0]; berthSrc = "msg"; fix["reatracou"] += 1
        else:
            ps = [t for t in prog_des[ov["v"]] if lo + timedelta(minutes=30) <= t <= hi]
            if ps:
                outT = ps[0]; outSrc = "prog"
            else:
                outT = ov["lastAtr"] + (ov["closedAt"] - ov["lastAtr"]) / 2; outSrc = "est"
        fix["saida_" + outSrc] += 1
    rec = {"v": ov["v"], "dep": dep, "arr": arr, "berth": berth, "berthSrc": berthSrc, "out": outT, "outSrc": outSrc,
           "stage": ov["stage"], "open": bool(ov.get("open")), "first": ov["first"], "last": ov["last"]}
    out.append(rec)
print("correções por mensagens:", dict(fix))


def hrs(a, b):
    return round((b - a).total_seconds() / 3600, 1) if a and b else None


# origem (Recife/Natal) a partir de mensagens próximas da saída
orig_msgs = []
for m in msgs:
    t = m["text"]
    if len(t) < 400 and not re.search(r"\*\s*ROTA", t[:60]) and re.search(r"natal|recife", t, re.I):
        vs = find_vessels(t)
        if len(vs) == 1:
            o = "Natal" if re.search(r"natal", t, re.I) else "Recife"
            orig_msgs.append((mdt(m["t"]), vs[0], o))
vote = collections.defaultdict(collections.Counter)
for r in out:
    r["orig"] = None
    if r["dep"]:
        os_ = [o for (t, v, o) in orig_msgs if v == r["v"] and abs((t - r["dep"]).total_seconds()) < 8 * 3600]
        if os_:
            r["orig"] = collections.Counter(os_).most_common(1)[0][0]
            vote[r["v"]][r["orig"]] += 1
for r in out:
    r["origGuess"] = False
    if not r["orig"] and vote[r["v"]]:
        r["orig"] = vote[r["v"]].most_common(1)[0][0]; r["origGuess"] = True

for r in out:
    if not r["arr"] and r["berth"] and r["dep"] and (r["berth"] - r["dep"]).total_seconds() < 60 * 3600:
        r["arrIsBerth"] = True
        r["transit"] = hrs(r["dep"], r["berth"])
    else:
        r["arrIsBerth"] = False
        r["transit"] = hrs(r["dep"], r["arr"])
    r["wait"] = hrs(r["arr"], r["berth"]) if not r["arrIsBerth"] else 0.0
    r["berthTime"] = hrs(r["berth"], r["out"])
    # filtros de plausibilidade
    if r["transit"] is not None and not (12 <= r["transit"] <= 72): r["transit"] = None
    if r["wait"] is not None and not (0 <= r["wait"] <= 240): r["wait"] = None
    if r["berthTime"] is not None and not (1 <= r["berthTime"] <= 72): r["berthTime"] = None
    r["ref"] = r["arr"] or r["berth"] or r["dep"] or r["first"]

# descartar fragmentos sem nenhuma informação útil (visto 1 vez, sem horários)
out = [r for r in out if r["dep"] or r["arr"] or r["berth"] or (r["last"] - r["first"]).total_seconds() > 12 * 3600]
out.sort(key=lambda r: r["ref"])

# ---------- 4. Fila diária ----------
daily = collections.OrderedDict()
for r in reports:
    d = r["t"].date().isoformat()
    n = {"NAV": 0, "FUN": 0, "ATR": 0}
    for e in r["e"].values():
        n[e["st"]] += 1
    daily[d] = n  # último boletim do dia

# ---------- 5. Situação atual ----------
last = reports[-1]
current = []
for v, e in last["e"].items():
    ov = next((x for x in reversed(out) if x["v"] == v), None)
    current.append({"v": v, "st": e["st"], "dt": e["dt"], "ret": e["ret"],
                    "dep": ov["dep"] if ov else None, "arr": ov["arr"] if ov else None,
                    "berth": ov["berth"] if ov else None})


def ser(o):
    if isinstance(o, datetime):
        return o.strftime("%Y-%m-%dT%H:%M")
    raise TypeError


keep = ["orig", "origGuess", "arrIsBerth", "v", "dep", "arr", "berth", "berthSrc", "out", "outSrc", "transit", "wait", "berthTime", "open", "ref"]
data = {
    "generated": datetime.now().strftime("%Y-%m-%dT%H:%M"),
    "source": "Export do grupo WhatsApp 'Navios Noronha'",
    "range": [reports[0]["t"], last["t"]],
    "lastReport": {"t": last["t"], "by": last["sender"]},
    "nReports": len(reports),
    "focus": FOCUS,
    "voyages": [{k: r[k] for k in keep} for r in out],
    "daily": [{"d": d, **n} for d, n in daily.items()],
    "current": current,
    "eventos": [{"t": e["t"], "v": e["v"], "tipo": e["tipo"], "origem": e["origem"], "porto_msg": e["porto_msg"]} for e in EVT if e["t"] > last["t"] - timedelta(hours=1)],
}
json.dump(data, open(OUT, "w"), ensure_ascii=False, default=ser)

# ---------- relatório de checagem ----------
print("viagens:", len(out))
by = collections.defaultdict(list)
for r in out: by[r["v"]].append(r)
for v, rs in sorted(by.items(), key=lambda x: -len(x[1])):
    tr = [r["transit"] for r in rs if r["transit"]]
    wt = [r["wait"] for r in rs if r["wait"] is not None]
    bt = [r["berthTime"] for r in rs if r["berthTime"]]
    f = lambda a: f"{statistics.median(a):5.1f}h(n={len(a)})" if a else "   -   "
    print(f"{v:20s} viagens={len(rs):3d} trav={f(tr)} espera={f(wt)} atracado={f(bt)} ult={rs[-1]['ref']:%d/%m/%y}")
print("origem:", {v: dict(c) for v, c in vote.items()})
print("atual:", [(c['v'], c['st']) for c in current], last["t"])
