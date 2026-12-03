"""Estudo de ocupação do cais do Porto de Santo Antônio a partir dos boletins do grupo.

Uso: python3 estudo_cais.py <msgs.json do parse_msgs.py> <perfil_cais.json de saída>

Em cada boletim, a seção ATRACADO diz quem está no cais ao mesmo tempo. Daí saem:
- quais barcos nunca dividem o cais (ocupam o cais sozinhos);
- quais pares já dividiram o cais e quantas vezes;
- quantos barcos cabem ao mesmo tempo.

As classes ficam assim:
- exclusivo: entra e sai sozinho (barcos maiores);
- pequeno: divide o cais com qualquer barco que não seja exclusivo;
- medio: divide o cais só com um barco pequeno.
Os barcos declarados pela operação (EXCLUSIVOS_DECLARADOS, PEQUENOS_DECLARADOS) entram como estão;
os demais são classificados pelo histórico.
"""
import collections, json, os, sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
EXCLUSIVOS_DECLARADOS = ["SANTA MARIA", "APOCALIPSE H", "AMBIPAR 440", "SANTA TERESA"]  # informado pela Além Mar
PEQUENOS_DECLARADOS = ["ALRO"]  # informado pela Além Mar: entra junto com vários outros


def main(msgs_path, out_path):
    src = open(os.path.join(HERE, "build_data.py")).read()
    src = src[: src.index("# ---------- 2.")]
    sys.argv = ["build_data.py", msgs_path, os.devnull]
    g = {"__name__": "estudo"}
    exec(compile(src, "build_data.py", "exec"), g)
    reports = g["reports"]

    seen, alone = collections.Counter(), collections.Counter()
    pair = collections.Counter()
    maxn = 0
    last_seen = {}
    for r in reports:
        atr = sorted(v for v, e in r["e"].items() if e["st"] == "ATR")
        maxn = max(maxn, len(atr))
        for v in atr:
            seen[v] += 1
            last_seen[v] = r["t"]
            if len(atr) == 1:
                alone[v] += 1
        for i in range(len(atr)):
            for j in range(i + 1, len(atr)):
                pair[(atr[i], atr[j])] += 1

    excl = set(EXCLUSIVOS_DECLARADOS)
    for v, n in seen.items():
        if n >= 20 and alone[v] / n >= 0.97:
            excl.add(v)
    # Pequenos: o menor grupo de barcos que explica todos os pares observados (cobertura mínima
    # de vértices), sempre incluindo os declarados. Pares vistos uma única vez podem ser erro de
    # digitação do boletim e não entram na conta.
    edges = [(a, b) for (a, b), n in pair.items() if n >= 2 and a not in excl and b not in excl]
    nodes = sorted({x for e in edges for x in e})
    idx = {v: i for i, v in enumerate(nodes)}
    must = sum(1 << idx[v] for v in PEQUENOS_DECLARADOS if v in idx)
    deg = collections.Counter(x for e in edges for x in e)
    best = None
    for m in range(1 << len(nodes)):
        if m & must != must:
            continue
        if all((m >> idx[a]) & 1 or (m >> idx[b]) & 1 for a, b in edges):
            key = (bin(m).count("1"), -sum(deg[v] for v in nodes if (m >> idx[v]) & 1))
            if best is None or key < best[0]:
                best = (key, m)
    small = set(PEQUENOS_DECLARADOS) | {v for v in nodes if best and (best[1] >> idx[v]) & 1}
    avisos = []
    for (a, b), n in pair.items():
        if a in excl or b in excl:
            avisos.append(f"{a} e {b} aparecem juntos no cais em {n} boletim(ns), mas um deles ocupa o cais sozinho")
        elif a not in small and b not in small:
            avisos.append(f"{a} e {b} (dois barcos médios) aparecem juntos em {n} boletim(ns)")

    barcos = []
    for v in sorted(seen, key=lambda x: -seen[x]):
        cls = "exclusivo" if v in excl else ("pequeno" if v in small else "medio")
        com = sorted(((p, n) for (a, b), n in pair.items() for p in ([b] if a == v else [a] if b == v else [])), key=lambda x: -x[1])
        barcos.append({
            "embarcacao": v, "classe": cls,
            "classe_origem": "Informado pela Além Mar" if v in EXCLUSIVOS_DECLARADOS + PEQUENOS_DECLARADOS else "Histórico dos boletins",
            "boletins_atracado": seen[v], "boletins_sozinho": alone[v],
            "pct_sozinho": round(alone[v] / seen[v], 3),
            "dividiu_com": [{"embarcacao": p, "boletins": n} for p, n in com],
            "visto_atracado_ate": last_seen[v].strftime("%Y-%m-%dT%H:%M"),
        })
    out = {
        "gerado_em": datetime.now().strftime("%Y-%m-%dT%H:%M"),
        "periodo": [reports[0]["t"].strftime("%Y-%m-%dT%H:%M"), reports[-1]["t"].strftime("%Y-%m-%dT%H:%M")],
        "boletins": len(reports),
        "max_barcos_no_cais": maxn,
        "regras": {
            "capacidade": maxn,
            "exclusivo": "Ocupa o cais sozinho: só atraca com o cais vazio e ninguém atraca enquanto ele estiver lá.",
            "pequeno": "Divide o cais com qualquer barco que não seja exclusivo.",
            "medio": "Divide o cais só com um barco pequeno.",
        },
        "barcos": barcos,
        "avisos": avisos,
    }
    json.dump(out, open(out_path, "w"), ensure_ascii=False, indent=1)
    print("boletins", len(reports), "max no cais", maxn)
    for b in barcos:
        print(f"{b['embarcacao']:20s} {b['classe']:9s} atracado em {b['boletins_atracado']:4d} boletins, sozinho {b['pct_sozinho']:.0%}")
    for a in avisos:
        print("aviso:", a)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
