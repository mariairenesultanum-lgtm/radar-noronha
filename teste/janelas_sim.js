/* Radar Noronha · motor do simulador das janelas do cais.
   Mesma lógica de janelas.py (simular), rodando no navegador com os cenários do usuário.
   Tempos internos em minutos (relógio dos boletins, hora de Noronha), sem fuso do navegador. */
(() => {
  const pm = (s) => { if (!s) return null; const [d, h] = s.split('T'); const [y, mo, dd] = d.split('-').map(Number); const [hh, mi] = (h || '00:00').split(':').map(Number); return Date.UTC(y, mo - 1, dd, hh, mi) / 60000; };
  const fm = (m) => { if (m == null) return null; const d = new Date(m * 60000); const p = (n) => String(n).padStart(2, '0'); return d.getUTCFullYear() + '-' + p(d.getUTCMonth() + 1) + '-' + p(d.getUTCDate()) + 'T' + p(d.getUTCHours()) + ':' + p(d.getUTCMinutes()); };

  function Motor(S) {
    const STEP = S.passo_min || 10, T0 = pm(S.t0), N = S.h.length;
    const ESP = S.espaco_min || 20, PREP = S.prep_min || 30, HOR = (S.horizonte_dias || 10) * 1440;
    const PMS = S.pms.map(pm).sort((a, b) => a - b);
    const idx = (t) => Math.max(0, Math.min(N - 1, Math.round((t - T0) / STEP)));
    const alt = (t) => S.h[idx(t)];
    const luz = (t) => S.dia[idx(t)] === '1';
    const pmMaisPerto = (t) => {
      let lo = 0, hi = PMS.length - 1;
      while (hi - lo > 1) { const m = (lo + hi) >> 1; if (PMS[m] <= t) lo = m; else hi = m; }
      return Math.abs(PMS[lo] - t) <= Math.abs(PMS[hi] - t) ? PMS[lo] : PMS[hi];
    };
    const rel = (t) => (t - pmMaisPerto(t)) / 60;
    const ok = (t, lo, hi, hmin) => luz(t) && lo <= rel(t) && rel(t) <= hi && alt(t) >= hmin;
    const proxima = (t, lo, hi, hmin, lim) => { lim = lim || t + HOR; for (; t <= lim; t += STEP) if (ok(t, lo, hi, hmin)) return t; return null; };
    const janela = (t, lo, hi, hmin) => { let a = t, b = t; while (ok(a - STEP, lo, hi, hmin)) a -= STEP; while (ok(b + STEP, lo, hi, hmin)) b += STEP; return [a, b]; };
    const DEF = { classe: 'medio', lo: -2, hi: 1, hmin: 1.65, sai_na_mare: false, dur: 20, dur_q1: 14, dur_q3: 26 };
    const par = (v) => S.par[v] || DEF;
    const saida = (p, ini, cedo) => {
      const fim = Math.max(ini + p.dur * 60, cedo == null ? ini : cedo);
      if (p.sai_na_mare) { const t = proxima(fim, p.des_lo, p.des_hi, p.des_hmin); return [t == null ? fim : t, true]; }
      let t = fim; while (!luz(t) && t < fim + 14 * 60) t += STEP; return [t, false];
    };
    const compat = (a, b) => !(a === 'exclusivo' || b === 'exclusivo') && (a === 'pequeno' || b === 'pequeno');
    const cabe = (occ, v, c, ini, fim) => {
      const sob = occ.filter((o) => o.v !== v && o.ini < fim + ESP && ini < o.fim + ESP);
      for (const o of sob) if (!compat(c, o.cls)) return [false, o];
      for (let i = 0; i < sob.length; i++) for (let j = i + 1; j < sob.length; j++) {
        const a = sob[i], b = sob[j];
        if (a.ini < b.fim && b.ini < a.fim && Math.max(a.ini, b.ini, ini) < Math.min(a.fim, b.fim, fim)) return [false, a];
      }
      return [true, null];
    };
    const mm = (x) => String(x).replace('.', ',');

    /* estado: [{v, st, desde, chegada, cenario}] em minutos; progs: Map 'v|tipo' -> minutos */
    function simular(estado, ref, progs) {
      const occ = [], out = [];
      for (const e of estado.filter((x) => x.st === 'Atracado')) {
        const p = par(e.v); const pr = progs.get(e.v + '|Desatracação');
        let fim, fonte;
        if (pr != null && pr >= ref - 360) { fim = Math.max(pr, ref); fonte = e.cenarioDes ? 'Cenário' : 'Programado'; }
        else { fim = saida(p, e.desde, ref)[0]; fonte = 'Estimativa'; }
        occ.push({ v: e.v, cls: p.classe, ini: e.desde, fim });
        out.push({ embarcacao: e.v, classe: p.classe, situacao: 'Atracado', chegada: null, atracacao_prevista: fm(e.desde), atracacao_fonte: 'Realizada', desatracacao_prevista: fm(fim), desatracacao_fonte: fonte });
      }
      const fila = estado.filter((x) => x.st === 'Fundeio' || x.st === 'Navegando');
      fila.sort((a, b) => ((progs.has(a.v + '|Atracação') ? 0 : 1) - (progs.has(b.v + '|Atracação') ? 0 : 1)) || ((a.chegada == null ? ref : a.chegada) - (b.chegada == null ? ref : b.chegada)));
      for (const e of fila) {
        const p = par(e.v);
        const cheg = e.chegada == null ? ref : e.chegada;
        const base = Math.max(ref, cheg + (e.st === 'Navegando' ? PREP : 0));
        const pr = progs.get(e.v + '|Atracação');
        const rec = { embarcacao: e.v, classe: p.classe, situacao: e.st, chegada: fm(cheg), cenario: !!e.cenario };
        const tMare = proxima(base, p.lo, p.hi, p.hmin);
        let t = null, fonte = 'Estimativa', bloq = null;
        if (pr != null && pr >= ref - 180) { t = Math.max(pr, ref); fonte = e.cenarioAtr ? 'Cenário' : 'Programado'; }
        else {
          let c = tMare;
          while (c != null && c <= ref + HOR) {
            const fim = saida(p, c)[0];
            const [k, b] = cabe(occ, e.v, p.classe, c, fim);
            if (k) { t = c; break; }
            bloq = b; c = proxima(c + STEP, p.lo, p.hi, p.hmin);
          }
        }
        if (t == null) { rec.atracacao_prevista = null; rec.motivo = 'Sem janela nos próximos 10 dias com as regras atuais'; rec.confianca = 'Baixa'; out.push(rec); continue; }
        let [fim, naMare] = saida(p, t);
        const prd = progs.get(e.v + '|Desatracação');
        if (prd != null && prd > t) fim = prd;
        occ.push({ v: e.v, cls: p.classe, ini: t, fim });
        const pmT = pmMaisPerto(t);
        const dentro = ok(t, p.lo, p.hi, p.hmin);
        const [ja, jb] = dentro ? janela(t, p.lo, p.hi, p.hmin) : [null, null];
        let motivo;
        if (fonte !== 'Estimativa') motivo = fonte === 'Cenário' ? 'Horário definido no cenário' : 'Atracação anunciada no grupo';
        else if (bloq && tMare != null && t > tMare + 60) {
          const nb = bloq.v;
          if (bloq.cls === 'exclusivo') motivo = `Aguarda a saída do ${nb}, que ocupa o cais sozinho`;
          else if (p.classe === 'exclusivo') motivo = `Aguarda o cais esvaziar (saída do ${nb}): este barco atraca sozinho`;
          else if (p.classe === 'medio' && bloq.cls === 'medio') motivo = `Aguarda a saída do ${nb}: dois barcos médios não dividem o cais`;
          else motivo = `Aguarda vaga no cais (saída do ${nb})`;
          rec.aguarda = nb;
        } else if (tMare != null && base < tMare - 60 && !luz(base)) motivo = 'Aguarda o dia clarear: a Marinha não permite manobra à noite';
        else if (tMare != null && base < tMare - 60) motivo = `Aguarda maré: precisa de pelo menos ${mm(p.hmin)} m, perto da preamar`;
        else motivo = 'Cais livre na primeira maré após a chegada';
        const horiz = (t - ref) / 60;
        let conf;
        if (fonte !== 'Estimativa') conf = fonte === 'Cenário' ? 'Média' : 'Alta';
        else if (horiz <= 36 && e.st === 'Fundeio' && !rec.aguarda) conf = 'Média';
        else if (horiz <= 48) conf = e.st === 'Fundeio' ? 'Média' : 'Baixa';
        else conf = 'Baixa';
        const prox = proxima((jb == null ? t : jb) + 180, p.lo, p.hi, p.hmin);
        Object.assign(rec, {
          atracacao_prevista: fm(t), atracacao_fonte: fonte, janela_ini: fm(ja), janela_fim: fm(jb), fora_da_janela: ja == null,
          preamar: fm(pmT), preamar_altura: alt(pmT), mare_no_horario: alt(t), proxima_janela: fm(prox),
          desatracacao_prevista: fm(fim), desatracacao_fonte: prd != null && prd > t ? (e.cenarioDes ? 'Cenário' : 'Programado') : (naMare ? 'Estimativa (na maré)' : 'Estimativa'),
          espera_h: Math.round((t - cheg) / 6) / 10, motivo, confianca: conf,
        });
        out.push(rec);
      }
      const ocupacao = occ.map((o) => ({ embarcacao: o.v, classe: o.cls, ini: fm(o.ini), fim: fm(o.fim), previsto: o.ini > ref }));
      return { previsoes: out, ocupacao };
    }

    function travessia(v, porto) {
      const t = (S.travessia[v] || {})[porto];
      if (t && t.n >= 3) return t;
      // sem histórico do barco nesse porto: mediana dos barcos da mesma classe
      const xs = Object.entries(S.travessia).filter(([w]) => par(w).classe === par(v).classe).map(([, o]) => o[porto]).filter((o) => o && o.n >= 3);
      if (!xs.length) return { med: porto === 'Natal' ? 36 : 48, q1: porto === 'Natal' ? 32 : 44, q3: porto === 'Natal' ? 40 : 54, n: 0 };
      const md = (a) => { a = a.slice().sort((x, y) => x - y); return a[Math.floor(a.length / 2)]; };
      return { med: md(xs.map((o) => o.med)), q1: md(xs.map((o) => o.q1)), q3: md(xs.map((o) => o.q3)), n: 0 };
    }

    /* cenarios: [{tipo:'saida'|'desatracacao'|'atracacao'|'retirar', v, porto, t (minutos, hora de Noronha)}] */
    function montar(cen, extra) {
      const ref = pm(S.ref);
      let estado = S.estado.map((e) => ({ v: e.v, st: e.st, desde: pm(e.desde), chegada: pm(e.chegada) }));
      const progs = new Map(S.programados.map(([v, tp, t]) => [v + '|' + tp, pm(t)]));
      for (const c of cen.concat(extra || [])) {
        if (c.tipo === 'retirar') { estado = estado.filter((e) => e.v !== c.v); progs.delete(c.v + '|Atracação'); progs.delete(c.v + '|Desatracação'); }
        else if (c.tipo === 'saida') {
          const tr = travessia(c.v, c.porto);
          estado = estado.filter((e) => e.v !== c.v); progs.delete(c.v + '|Atracação'); progs.delete(c.v + '|Desatracação');
          estado.push({ v: c.v, st: 'Navegando', desde: c.t, chegada: Math.max(ref, c.t + Math.round((c.horas || tr.med) * 60)), cenario: true });
        } else if (c.tipo === 'desatracacao') { progs.set(c.v + '|Desatracação', c.t); estado.forEach((e) => { if (e.v === c.v) e.cenarioDes = true; }); }
        else if (c.tipo === 'atracacao') { progs.set(c.v + '|Atracação', c.t); estado.forEach((e) => { if (e.v === c.v) e.cenarioAtr = true; }); }
      }
      return { estado, progs, ref };
    }

    function rodar(cen, extra) { const m = montar(cen, extra); return simular(m.estado, m.ref, m.progs); }

    /* testa saídas hora a hora para um barco: devolve [{saida, chegada, atracacao, espera_h, robusta}] */
    function melhorSaida(cen, v, porto, ini, fim) {
      const tr = travessia(v, porto);
      const outros = cen.filter((c) => c.v !== v || c.tipo === 'retirar' && false);
      const res = [];
      for (let t = ini; t <= fim; t += 60) {
        const r = {};
        for (const [k, h] of [['med', tr.med], ['q1', tr.q1], ['q3', tr.q3]]) {
          const s = rodar(outros, [{ tipo: 'saida', v, porto, t, horas: h }]);
          const p = s.previsoes.find((x) => x.embarcacao === v);
          r[k] = p && p.atracacao_prevista ? { atr: pm(p.atracacao_prevista), cheg: pm(p.chegada), des: pm(p.desatracacao_prevista), motivo: p.motivo, pm: p.preamar } : null;
        }
        if (!r.med) continue;
        res.push({ saida: t, chegada: r.med.cheg, atracacao: r.med.atr, desatracacao: r.med.des, espera_h: (r.med.atr - r.med.cheg) / 60, motivo: r.med.motivo, preamar: r.med.pm,
          robusta: !!(r.q1 && r.q3 && Math.abs(r.q1.atr - r.med.atr) <= 180 && Math.abs(r.q3.atr - r.med.atr) <= 180),
          atr_cedo: r.q1 ? r.q1.atr : null, atr_tarde: r.q3 ? r.q3.atr : null });
      }
      return { travessia: tr, opcoes: res };
    }

    return { rodar, melhorSaida, travessia, pm, fm, ref: pm(S.ref), par };
  }

  window.JanelasMotor = Motor;
  window.JanelasMotor.pm = pm; window.JanelasMotor.fm = fm;
})();
