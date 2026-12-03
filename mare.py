"""Previsão de maré do Porto de Santo Antônio (Fernando de Noronha) por análise harmônica.

As constantes (amplitude e fase de cada componente) ficam em mare_constantes.json, ajustadas
a partir de tábuas de preamar/baixa-mar publicadas para Fernando de Noronha. Com elas é possível
calcular a altura da maré em qualquer instante, passado ou futuro, sem acesso à internet.

Horários: Mare(fuso=-2) trabalha em hora de Noronha (UTC-2), o relógio usado nos boletins e na
programação do porto; Mare(fuso=-3) trabalha em hora de Recife.
"""
import json, math, os
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
D2R = math.pi / 180

# Doodson (tau, s, h, p, N', p1) + deslocamento de fase (graus)
CONST = {
    "M2": (2, 0, 0, 0, 0, 0, 0), "S2": (2, 2, -2, 0, 0, 0, 0), "N2": (2, -1, 0, 1, 0, 0, 0),
    "K2": (2, 2, 0, 0, 0, 0, 0), "K1": (1, 1, 0, 0, 0, 0, 90), "O1": (1, -1, 0, 0, 0, 0, -90),
    "P1": (1, 1, -2, 0, 0, 0, -90), "Q1": (1, -2, 0, 1, 0, 0, -90), "2N2": (2, -2, 0, 2, 0, 0, 0),
    "NU2": (2, -1, 2, -1, 0, 0, 0), "MU2": (2, -2, 2, 0, 0, 0, 0), "L2": (2, 1, 0, -1, 0, 0, 180),
    "T2": (2, 2, -3, 0, 0, 1, 0), "M4": (4, 0, 0, 0, 0, 0, 0), "MS4": (4, 2, -2, 0, 0, 0, 0),
    "MN4": (4, -1, 0, 1, 0, 0, 0), "M3": (3, 0, 0, 0, 0, 0, 180), "M6": (6, 0, 0, 0, 0, 0, 0),
    "2MS6": (6, 2, -2, 0, 0, 0, 0), "MF": (0, 2, 0, 0, 0, 0, 0), "MM": (0, 1, 0, -1, 0, 0, 0),
    "SSA": (0, 0, 2, 0, 0, 0, 0),
}


def _astro(t_utc):
    """Argumentos astronômicos médios (graus) para um datetime em UTC."""
    jd = (t_utc - datetime(2000, 1, 1, 12)).total_seconds() / 86400.0
    T = jd / 36525.0
    s = 218.3164477 + 481267.88123421 * T
    h = 280.46646 + 36000.76983 * T
    p = 83.3532465 + 4069.0137287 * T
    N = 125.04452 - 1934.136261 * T
    p1 = 282.94 + 1.7192 * T
    hours = t_utc.hour + t_utc.minute / 60 + t_utc.second / 3600
    tau = 15.0 * hours + h - s + 180.0
    return tau, s, h, p, N, p1


def _nodal(name, N):
    n = N * D2R
    fm2 = 1.0004 - 0.0373 * math.cos(n) + 0.0002 * math.cos(2 * n)
    um2 = -2.14 * math.sin(n)
    if name in ("M2", "N2", "2N2", "NU2", "MU2", "L2"):
        return fm2, um2
    if name == "K2":
        return (1.0241 + 0.2863 * math.cos(n) + 0.0083 * math.cos(2 * n) - 0.0015 * math.cos(3 * n),
                -17.74 * math.sin(n) + 0.68 * math.sin(2 * n) - 0.04 * math.sin(3 * n))
    if name == "K1":
        return (1.006 + 0.115 * math.cos(n) - 0.0088 * math.cos(2 * n) + 0.0006 * math.cos(3 * n),
                -8.86 * math.sin(n) + 0.68 * math.sin(2 * n) - 0.07 * math.sin(3 * n))
    if name in ("O1", "Q1"):
        return (1.0089 + 0.1871 * math.cos(n) - 0.0147 * math.cos(2 * n) + 0.0014 * math.cos(3 * n),
                10.8 * math.sin(n) - 1.34 * math.sin(2 * n) + 0.19 * math.sin(3 * n))
    if name in ("M4", "MN4"):
        return fm2 ** 2, 2 * um2
    if name in ("MS4",):
        return fm2, um2
    if name == "M3":
        return fm2 ** 1.5, 1.5 * um2
    if name == "M6":
        return fm2 ** 3, 3 * um2
    if name == "2MS6":
        return fm2 ** 2, 2 * um2
    if name == "MF":
        return 1.043 + 0.414 * math.cos(n), -23.7 * math.sin(n) + 2.7 * math.sin(2 * n)
    if name == "MM":
        return 1.0 - 0.130 * math.cos(n), 0.0
    return 1.0, 0.0


def basis(t_local, names, fuso=-3):
    """Para cada componente: (f*cos(V+u), f*sin(V+u)) no instante t (hora local com o fuso dado)."""
    t = t_local - timedelta(hours=fuso)  # UTC
    tau, s, h, p, N, p1 = _astro(t)
    out = []
    for nm in names:
        a, b, c, d, e, g, off = CONST[nm]
        V = a * tau + b * s + c * h + d * p + e * N + g * p1 + off
        f, u = _nodal(nm, N)
        ang = (V + u) * D2R
        out.append((f * math.cos(ang), f * math.sin(ang)))
    return out


class Mare:
    def __init__(self, path=None, fuso=-2):
        self.fuso = fuso
        cfg = json.load(open(path or os.path.join(HERE, "mare_constantes.json")))
        self.z0 = cfg["nivel_medio"]
        self.names = [c["nome"] for c in cfg["componentes"]]
        self.amp = [c["amp"] for c in cfg["componentes"]]
        self.fase = [c["fase"] * D2R for c in cfg["componentes"]]
        self.info = cfg

    def altura(self, t):
        h = self.z0
        for (c, s), A, g in zip(basis(t, self.names, self.fuso), self.amp, self.fase):
            # A*f*cos(V+u-g) = A*(cos(V+u)cos g + sin(V+u) sin g)
            h += A * (c * math.cos(g) + s * math.sin(g))
        return h

    def extremos(self, ini, fim, passo_min=6):
        """Lista de preamares/baixa-mares entre ini e fim: [(datetime, altura, 'PM'|'BM')]."""
        out = []
        dt = timedelta(minutes=passo_min)
        t0, h0 = ini - dt, self.altura(ini - dt)
        t1, h1 = ini, self.altura(ini)
        t = ini + dt
        while t <= fim + dt:
            h2 = self.altura(t)
            if (h1 > h0 and h1 >= h2) or (h1 < h0 and h1 <= h2):
                # refino parabólico
                den = h0 - 2 * h1 + h2
                x = 0.5 * (h0 - h2) / den if den else 0.0
                te = t1 + timedelta(minutes=passo_min * x)
                if ini <= te <= fim:
                    out.append((te.replace(second=0, microsecond=0), round(self.altura(te), 2), "PM" if h1 > h0 else "BM"))
            t0, h0, t1, h1 = t1, h1, t, h2
            t += dt
        return out


def sol(dia, lat=-3.85, lon=-32.42, fuso=-2, altitude=-0.833):
    """Nascer e pôr do sol (datetime local) no dia dado. altitude=-6 dá o crepúsculo civil."""
    n = (datetime(dia.year, dia.month, dia.day) - datetime(2000, 1, 1)).days
    Jstar = n - lon / 360.0
    M = (357.5291 + 0.98560028 * Jstar) % 360
    C = 1.9148 * math.sin(M * D2R) + 0.02 * math.sin(2 * M * D2R) + 0.0003 * math.sin(3 * M * D2R)
    lam = (M + C + 180 + 102.9372) % 360
    Jt = Jstar + 0.0053 * math.sin(M * D2R) - 0.0069 * math.sin(2 * lam * D2R)
    dec = math.asin(math.sin(lam * D2R) * math.sin(23.44 * D2R))
    cosw = (math.sin(altitude * D2R) - math.sin(lat * D2R) * math.sin(dec)) / (math.cos(lat * D2R) * math.cos(dec))
    w = math.degrees(math.acos(max(-1, min(1, cosw))))
    base = datetime(2000, 1, 1, 12) + timedelta(hours=fuso)
    nasce = base + timedelta(days=Jt - w / 360)
    poe = base + timedelta(days=Jt + w / 360)
    return nasce.replace(microsecond=0), poe.replace(microsecond=0)
