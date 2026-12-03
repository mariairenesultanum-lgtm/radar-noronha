"""Eventos soltos nas conversas do grupo Navios Noronha (fora dos boletins).

Lê mensagens curtas de comandantes, agências e do porto, como:
  "NAVIO PORTO VALE ATRACADO NO PORTO DE SANTO ANTÔNIO."
  "NAVIO PORTO VALE SAINDO DO PORTO DE SANTO ANTÔNIO."
  "Rocky I informando atracando agora no porto Santo Antônio"
  "FAROL DAS ROCAS desatracando do porto Santo Antônio se deslocando para boia"
  "Ambipar 440 Fundeado em Noronha aguardando atracação"
  "Seawolf I desatracou do porto do Recife-PE, as 15:15 horas, e iniciou navegação para Fernando de Noronha"
e devolve eventos com horário no relógio dos boletins (hora de Noronha, UTC-2).

Regras de horário:
- se a mensagem traz o horário ("às 15:15"), ele vale; para Recife/Natal o horário dito é de Recife
  e ganha +1 h; para Noronha fica como está;
- sem horário na mensagem, vale a hora em que a mensagem foi enviada (hora de Recife do WhatsApp) + 1 h.
"""
import re
from datetime import datetime, timedelta

NORONHA = re.compile(r"SANTO\s*ANT[ÔO]NIO|NORONHA|FUNDEADOURO|\bBOIA\b|\bBÓIA\b|\bILHA\b|ARQUIP", re.I)
CONTINENTE = re.compile(r"RECIFE|NATAL|SUAPE|CABEDELO|ALFA\s*MARES|CAIS\s*\d", re.I)
DESTINO_NORONHA = re.compile(r"(DESTINO|RUMO|NAVEGA[ÇC][ÃA]O|NAVEGANDO|SEGUINDO|SEGUE|PARA|PRA|X)\s*(A|AO|À|PARA|PRA|COM\s+DESTINO)?\s*(A\s+|À\s+|AO\s+)?(ILHA\s+DE\s+)?(F\.?\s*|FERNANDO\s+DE\s+)?NORONHA", re.I)
DESTINO_CONT = re.compile(r"(DESTINO|RUMO|PARA|PRA|SEGUINDO|SEGUE|RETORNO|RETORNANDO)\s*(A|AO|À|PARA|PRA)?\s*(RECIFE|NATAL|SUAPE|CABEDELO)", re.I)

ATRACOU = re.compile(r"ATRACAD[OA]\s+(NO|NO\s+CAIS|AO)\b|ATRACOU|ATRACANDO\s+AGORA|ATRACANDO\s+(NO|AO)\s+(PORTO|CAIS)|ACABOU\s+DE\s+ATRACAR|ATRACAMOS|ATRACADOS", re.I)
SAIU_CAIS = re.compile(r"SAINDO\s+(D[OA]|NO|DO\s+CAIS)\s|SAIU\s+D[OA]\s+(PORTO|CAIS)|DESATRAC(OU|ANDO|AMOS|ADO\s+AGORA)|ZARPOU|ZARPAMOS|SUSPENDEU|SUSPENDENDO|LARGOU", re.I)
FUNDEOU = re.compile(r"FUNDEAD[OA]|FUNDEOU|FUNDEAMOS|CHEGOU\s+AO\s+FUNDEIO|CHEGAMOS|\bNA\s+B[OÓ]IA\b|NO\s+FUNDEADOURO|AMARRAD[OA]\s+NA\s+B[OÓ]IA|CHEGOU\s+EM\s+(FERNANDO\s+DE\s+)?NORONHA|CHEGANDO\s+AGORA|CHEGADA\b.{0,60}(FUNDEIO|FUNDEADOURO|B[OÓ]IA)", re.I)
SAIU_CONT = re.compile(r"SAIU\s+DE\s+(RECIFE|NATAL|SUAPE)|SAINDO\s+DE\s+(RECIFE|NATAL|SUAPE)|SA[IÍ]MOS\s+DE\s+(RECIFE|NATAL)", re.I)
NEGA = re.compile(r"\?|AINDA\s+N[ÃA]O|N[ÃA]O\s+(SAIU|ATRACOU|CHEGOU|VAI)|PREVIS[ÃA]O|PROGRAMA|AGUARDANDO\s+(A\s+)?(SA[IÍ]DA|ATRACA)|VAI\s+(SAIR|ATRACAR)|IR[ÁA]\s+(SAIR|ATRACAR)|AMANH[ÃA]|SOLICIT|PEDE|PEDIMOS|PODE|PODEMOS|POSSO|QUANDO|SE\s+", re.I)
HORA = re.compile(r"(?:[ÀA]S|AS|ÁS|HORA|HR|HRS|H)?\s*(\d{1,2})\s*(?::|H|HS|HRS)\s*(\d{2})?", re.I)


def _hora_explicita(txt):
    u = re.sub(r"\d{1,2}/\d{1,2}(/\d{2,4})?", " ", txt)
    u = re.sub(r"\d+\s*(T|TON|M|MTS|METROS|%|KM|NÓS|NOS)\b", " ", u, flags=re.I)
    for m in re.finditer(r"(?:[ÀA]S|AS|ÁS)\s*(\d{1,2})\s*(?:[:;hH]\s*(\d{2})?)", u):
        h, mi = int(m.group(1)), int(m.group(2) or 0)
        if h < 24 and mi < 60:
            return h, mi
    m = re.search(r"\b(\d{1,2}):(\d{2})\b", u)
    if m and int(m.group(1)) < 24 and int(m.group(2)) < 60:
        return int(m.group(1)), int(m.group(2))
    return None


def extrair(msgs, find_vessels, limite=320):
    out = []
    for m in msgs:
        txt = m["text"].replace("‎", " ").replace("<Mensagem editada>", " ")
        if len(txt) > limite or re.search(r"\*\s*ROTA|ROTA\s+DE\s+DESTINO|ATEN[ÇC][ÃA]O", txt[:60], re.I):
            continue
        u = re.sub(r"\s+", " ", txt.upper())
        vs = find_vessels(u)
        if len(set(vs)) != 1:
            continue
        v = vs[0]
        if NEGA.search(u) and not re.search(r"AGORA|INFORMANDO|INFORMO", u):
            continue
        tmsg = datetime.fromisoformat(m["t"])
        tipo = None
        if SAIU_CONT.search(u) or (SAIU_CAIS.search(u) and CONTINENTE.search(u) and (DESTINO_NORONHA.search(u) or not NORONHA.search(u.split("DESTINO")[0]))):
            tipo = "saiu_continente"
        elif SAIU_CAIS.search(u):
            if CONTINENTE.search(u) and not re.search(r"SANTO\s*ANT", u):
                continue
            tipo = "saiu_cais_noronha"
        elif ATRACOU.search(u):
            if CONTINENTE.search(u) and not re.search(r"SANTO\s*ANT", u):
                continue  # atracou em Recife/Natal: não interessa
            tipo = "atracou_noronha"
        elif FUNDEOU.search(u):
            if CONTINENTE.search(u) and not NORONHA.search(u):
                continue
            tipo = "fundeou_noronha"
        if not tipo:
            continue
        he = _hora_explicita(u)
        if he:
            base = tmsg.replace(hour=he[0], minute=he[1], second=0)
            if tipo == "saiu_continente":
                base += timedelta(hours=1)
            else:
                # o horário dito em Noronha já está no relógio de Noronha; a mensagem está em hora de Recife
                pass
            ref = tmsg + timedelta(hours=1)
            if base > ref + timedelta(minutes=30):
                base -= timedelta(days=1)
            if ref - base > timedelta(hours=20):
                base = ref
            t = base
            fonte_h = "horário na mensagem"
        else:
            t = tmsg + timedelta(hours=1)
            fonte_h = "hora da mensagem"
        if tipo == "saiu_continente":
            origem = "Natal" if re.search(r"NATAL|ALFA\s*MARES", u) else ("Recife" if re.search(r"RECIFE|SUAPE", u) else None)
        else:
            origem = None
        out.append({"t": t.replace(second=0, microsecond=0), "v": v, "tipo": tipo, "origem": origem, "fonte_h": fonte_h,
                    "porto_msg": bool(re.match(r"^\s*NAVIO\s", u))})
    out.sort(key=lambda e: e["t"])
    return out


TIME = re.compile(r"(\d{1,2})\s*(?:[:hH]\s*:?\s*(\d{2})?)")


def alertas(msgs, find_vessels):
    """Manobras anunciadas nos alertas do grupo: {(dia, tipo, barco): {'versoes': [...], 'anunciado_em': t}}"""
    sched = {}
    for m in msgs:
        t = m["text"]
        if not (re.search(r"ATEN", t[:40]) and re.search(r"ATRACA", t, re.I)):
            continue
        mt = datetime.fromisoformat(m["t"])
        dm = re.search(r"(\d{1,2})/(\d{1,2})/(\d{2,4})", t)
        if dm:
            y = int(dm.group(3)); y = y + 2000 if y < 100 else y
            try:
                day = datetime(y, int(dm.group(2)), int(dm.group(1)))
            except ValueError:
                continue
        else:
            day = mt.replace(hour=0, minute=0, second=0)
        if abs((day - mt).days) > 3:
            continue
        text = re.sub(r" {5,}", "\n", t.replace("‎", ""))
        sec = None; pend = None
        for raw in text.split("\n"):
            line = raw.replace("*", " ").strip()
            if not line:
                continue
            if re.search(r"DESATRACA", line, re.I) and len(line) < 25:
                sec = "Desatracação"; pend = None; continue
            if re.search(r"ATRACA", line, re.I) and len(line) < 25:
                sec = "Atracação"; pend = None; continue
            if not sec or re.search(r"ATEN|MANOBRA", line, re.I):
                continue
            vsn = find_vessels(line)
            line_noname = re.sub(r"\d{1,2}/\d{1,2}(/\d{2,4})?", "", line)
            tm = TIME.search(line_noname)
            if vsn:
                if tm and int(tm.group(1)) < 24:
                    hh, mm = int(tm.group(1)), int(tm.group(2) or 0)
                elif pend:
                    hh, mm = pend
                else:
                    continue
                pend = None
                if mm > 59:
                    continue
                when = day.replace(hour=hh, minute=mm)
                key = (day.date().isoformat(), sec, vsn[0])
                e = sched.setdefault(key, {"versoes": []})
                if not e["versoes"] or e["versoes"][-1] != when:
                    e["versoes"].append(when)
                e["anunciado_em"] = mt
            elif tm and int(tm.group(1)) < 24:
                pend = (int(tm.group(1)), int(tm.group(2) or 0))
    return sched
