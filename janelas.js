/* Radar Noronha · aba "Janelas do cais". Lê janelas_cais.json (gerado por janelas.py). */
(() => {
  const $ = (id) => document.getElementById(id);
  const D = (s) => (s ? new Date(s) : null);
  const pad = (n) => String(n).padStart(2, '0');
  const DS = ['dom', 'seg', 'ter', 'qua', 'qui', 'sex', 'sáb'];
  const hm = (s) => { const d = D(s); return d ? pad(d.getHours()) + ':' + pad(d.getMinutes()) : '—'; };
  const dhm = (s) => { const d = D(s); return d ? DS[d.getDay()] + ' ' + pad(d.getDate()) + '/' + pad(d.getMonth() + 1) + ' ' + hm(s) : '—'; };
  const m = (x) => (x == null ? '—' : String(Number(x).toFixed(1)).replace('.', ',') + ' m');
  const hh = (x) => (x == null ? '—' : (window.am && am.h ? am.h(x) : x + ' h'));
  const CLS = { exclusivo: 'Sozinho', medio: 'Médio', pequeno: 'Pequeno' };
  const CLS_T = { exclusivo: 'Ocupa o cais sozinho', medio: 'Divide só com um barco pequeno', pequeno: 'Divide com qualquer barco que não ocupe o cais sozinho' };
  const el = (t, c, x) => { const e = document.createElement(t); if (c) e.className = c; if (x != null) e.textContent = x; return e; };
  const td = (tr, x, c) => { const e = el('td', c, x); tr.append(e); return e; };
  const nm = (s) => (window.am && am.nome ? am.nome(s) : s);
  const isAM = (r) => r.empresa === 'Além Mar';

  function tiles(d) {
    const box = $('jc-tiles'); box.replaceChildren();
    const ref = D(d.referencia);
    const prox = d.mares.find((x) => x.tipo === 'Preamar' && D(x.t) >= ref && x.de_dia !== false);
    const fila = d.previsoes.filter((r) => r.situacao !== 'Atracado');
    const prox_atr = fila.filter((r) => r.atracacao_prevista).sort((a, b) => D(a.atracacao_prevista) - D(b.atracacao_prevista))[0];
    const amf = fila.filter(isAM);
    const t = (tag, lab, val, def, hl) => { const x = el('div', 'am-tile' + (hl ? ' hl' : '')); x.append(el('span', 'am-tag now', tag), el('span', 'lab', lab), el('span', 'val', val)); if (def) x.append(el('span', 'def', def)); box.append(x); };
    t('Maré', 'Próxima preamar com luz do dia', prox ? hm(prox.t) : '—', prox ? DS[D(prox.t).getDay()] + ' ' + pad(D(prox.t).getDate()) + '/' + pad(D(prox.t).getMonth() + 1) + ' · ' + m(prox.h) : '');
    t('Agora', 'Na fila para atracar', String(fila.length), 'fundeio + navegando');
    t('Previsão', 'Próxima atracação', prox_atr ? hm(prox_atr.atracacao_prevista) : '—', prox_atr ? nm(prox_atr.embarcacao) + ' · ' + dhm(prox_atr.atracacao_prevista).slice(0, 9) : '');
    t('Previsão', 'Barcos Além Mar na fila', String(amf.length), amf.map((r) => nm(r.embarcacao) + ' ' + (r.atracacao_prevista ? dhm(r.atracacao_prevista) : '—')).join(' · ') || 'nenhum', true);
  }

  function chart(d) {
    const box = $('jc-chart');
    box.classList.remove('dash-skeleton'); box.replaceChildren();
    const W = Math.max(320, box.clientWidth), ML = 64, MR = 12;
    const ref = D(d.referencia);
    const fimOcc = d3.max(d.ocupacao, (o) => D(o.fim)) || ref;
    const x1 = new Date(Math.min(Math.max(+ref + 3 * 864e5, +fimOcc + 6 * 36e5), +ref + 6 * 864e5));
    const x0 = new Date(+ref - 12 * 36e5);
    const x = d3.scaleTime().domain([x0, x1]).range([ML, W - MR]);
    const TH = 120, LH = 34, GAP = 34, H = TH + GAP + 2 * LH + 40;
    const svg = d3.select(box).append('svg').attr('width', W).attr('height', H).attr('role', 'img').attr('aria-label', 'Maré e ocupação prevista do cais');
    // noites (sem manobra: determinação da Marinha)
    const sol = (d.sol || []).map((z) => ({ a: D(z.nascer), b: D(z.por) }));
    const noites = [];
    for (let i = 0; i + 1 < sol.length; i++) noites.push({ a: sol[i].b, b: sol[i + 1].a });
    if (sol.length) noites.unshift({ a: new Date(+sol[0].a - 12 * 36e5), b: sol[0].a });
    svg.append('g').selectAll('rect').data(noites.filter((n) => n.b > x0 && n.a < x1)).join('rect')
      .attr('x', (n) => x(Math.max(n.a, x0))).attr('width', (n) => Math.max(0, x(Math.min(n.b, x1)) - x(Math.max(n.a, x0))))
      .attr('y', 0).attr('height', H - 22).attr('fill', 'var(--color-fg)').attr('opacity', 0.06);
    // dias
    const days = d3.timeDay.range(d3.timeDay.ceil(x0), x1);
    svg.append('g').selectAll('line').data(days).join('line').attr('x1', (t) => x(t)).attr('x2', (t) => x(t)).attr('y1', 0).attr('y2', H - 22).attr('stroke', 'var(--color-border-line)');
    const every = Math.max(1, Math.ceil(56 / ((W - ML - MR) / Math.max(1, days.length))));
    svg.append('g').selectAll('text').data(days.filter((t, i) => i % every === 0)).join('text').attr('x', (t) => x(t) + 4).attr('y', H - 6).attr('font-size', 11).attr('fill', 'var(--color-fg-muted)').text((t) => DS[t.getDay()] + ' ' + pad(t.getDate()) + '/' + pad(t.getMonth() + 1));
    // maré
    const cv = d.curva.map((p) => ({ t: D(p.t), h: p.h })).filter((p) => p.t >= x0 && p.t <= x1);
    const y = d3.scaleLinear().domain([0, Math.max(2.8, d3.max(cv, (p) => p.h))]).range([TH, 8]);
    svg.append('path').datum(cv).attr('d', d3.area().x((p) => x(p.t)).y0(TH).y1((p) => y(p.h)).curve(d3.curveMonotoneX)).attr('fill', 'var(--am-nav)').attr('opacity', 0.14);
    svg.append('path').datum(cv).attr('d', d3.line().x((p) => x(p.t)).y((p) => y(p.h)).curve(d3.curveMonotoneX)).attr('fill', 'none').attr('stroke', 'var(--am-nav)').attr('stroke-width', 1.5);
    [0, 1, 2].forEach((v) => { svg.append('text').attr('x', ML - 8).attr('y', y(v) + 4).attr('text-anchor', 'end').attr('font-size', 11).attr('fill', 'var(--color-fg-muted)').text(v + ' m'); });
    svg.append('text').attr('x', 4).attr('y', 14).attr('class', 'jc-lane-lab').text('Maré');
    const pms = d.mares.filter((p) => p.tipo === 'Preamar' && D(p.t) >= x0 && D(p.t) <= x1);
    const g = svg.append('g').selectAll('g').data(pms).join('g').attr('transform', (p) => `translate(${x(D(p.t))},${y(p.h)})`);
    g.append('circle').attr('r', 2.5).attr('fill', 'var(--am-nav)');
    if ((W - ML) / Math.max(1, pms.length) > 34) g.append('text').attr('y', -6).attr('text-anchor', 'middle').attr('font-size', 10).attr('fill', 'var(--color-fg-muted)').text((p) => hm(p.t));
    // pistas do cais
    const Y0 = TH + GAP;
    svg.append('text').attr('x', 4).attr('y', Y0 - 8).attr('class', 'jc-lane-lab').text('Cais (até 2 barcos)');
    ['Vaga 1', 'Vaga 2'].forEach((l, i) => {
      svg.append('rect').attr('x', ML).attr('y', Y0 + i * LH).attr('width', W - ML - MR).attr('height', LH - 4).attr('fill', 'var(--color-border-line)').attr('opacity', 0.25).attr('rx', 3);
      svg.append('text').attr('x', ML - 8).attr('y', Y0 + i * LH + LH / 2 + 2).attr('text-anchor', 'end').attr('class', 'jc-lane-lab').text(l);
    });
    const occ = d.ocupacao.map((o) => ({ ...o, a: D(o.ini), b: D(o.fim) })).filter((o) => o.b > x0 && o.a < x1).sort((p, q) => p.a - q.a);
    const lanes = [null, null];
    occ.forEach((o) => {
      if (o.classe === 'exclusivo') { o.lane = -1; lanes[0] = lanes[1] = o.b; return; }
      o.lane = !lanes[0] || lanes[0] <= o.a ? 0 : 1; lanes[o.lane] = o.b;
    });
    const tip = am.tip(box);
    const bars = svg.append('g').selectAll('g').data(occ).join('g');
    bars.append('rect')
      .attr('x', (o) => x(Math.max(o.a, x0))).attr('width', (o) => Math.max(2, x(Math.min(o.b, x1)) - x(Math.max(o.a, x0))))
      .attr('y', (o) => Y0 + (o.lane === 1 ? LH : 0)).attr('height', (o) => (o.lane === -1 ? 2 * LH - 4 : LH - 4)).attr('rx', 3)
      .attr('fill', (o) => (o.classe === 'exclusivo' ? 'var(--am-orange)' : o.previsto ? 'var(--am-nav)' : 'var(--am-green)'))
      .attr('opacity', (o) => (o.previsto ? 0.7 : 0.95))
      .attr('stroke', (o) => (isAM(o) ? 'var(--color-fg)' : 'none')).attr('stroke-width', 1.5)
      .attr('stroke-dasharray', (o) => (o.previsto ? '4 2' : null));
    bars.append('text')
      .attr('x', (o) => x(Math.max(o.a, x0)) + 5).attr('y', (o) => Y0 + (o.lane === 1 ? LH : 0) + (o.lane === -1 ? LH + 1 : LH / 2 + 2))
      .attr('font-size', 11).attr('fill', '#fff').attr('font-weight', 600)
      .text((o) => { const w = x(Math.min(o.b, x1)) - x(Math.max(o.a, x0)) - 8; return w < 24 ? '' : am.fit(svg, nm(o.embarcacao) + (isAM(o) ? ' · AM' : ''), 11, w); });
    bars.on('mousemove', (ev, o) => {
      const [mx, my] = d3.pointer(ev, box);
      am.showTip(box, tip, [[nm(o.embarcacao) + (isAM(o) ? ' · Além Mar' : '')], ['No cais', CLS_T[o.classe]], [o.previsto ? 'Atracação prevista' : 'Atracou', dhm(o.ini)], ['Desatracação prevista', dhm(o.fim)]], mx, my);
    }).on('mouseleave', () => { tip.hidden = true; });
    // linha do boletim
    svg.append('line').attr('x1', x(ref)).attr('x2', x(ref)).attr('y1', 0).attr('y2', H - 22).attr('stroke', 'var(--am-orange)').attr('stroke-width', 1.5).attr('stroke-dasharray', '3 3');
    svg.append('text').attr('x', x(ref) + 4).attr('y', Y0 + 2 * LH + 12).attr('font-size', 10).attr('fill', 'var(--am-orange)').text('último boletim');
  }

  function tabela(d) {
    const tb = $('jc-tab-prev').querySelector('tbody'); tb.replaceChildren();
    const ord = { Atracado: 0, Fundeio: 1, Navegando: 2 };
    const rows = [...d.previsoes].sort((a, b) => (ord[a.situacao] - ord[b.situacao]) || (D(a.atracacao_prevista) - D(b.atracacao_prevista)));
    const grupo = (window.am && am.grupo) ? am.grupo() : 'todas';
    rows.filter((r) => grupo !== 'alemmar' || isAM(r)).forEach((r) => {
      const tr = el('tr');
      const n = td(tr, nm(r.embarcacao), 'name'); if (isAM(r)) { n.append(el('span', 'am-badge', 'AM')); tr.classList.add('am-row-am'); }
      n.append(el('span', 'am-sub', CLS_T[r.classe] || ''));
      const s = td(tr, ''); s.append(el('span', 'am-pill ' + ({ Atracado: 'atr', Fundeio: 'fun', Navegando: 'nav' }[r.situacao] || ''), r.situacao === 'Fundeio' ? 'Fundeio' : r.situacao));
      td(tr, r.chegada ? dhm(r.chegada) + (r.situacao === 'Navegando' ? ' (prev.)' : '') : '—');
      const a = td(tr, r.situacao === 'Atracado' ? 'atracou ' + dhm(r.atracacao_prevista) : (r.atracacao_prevista ? dhm(r.atracacao_prevista) : '—'));
      if (r.atracacao_fonte === 'Programado') { a.append(document.createTextNode(' ')); a.append(el('span', 'am-pill prog', 'Programado')); }
      if (r.espera_h != null && r.situacao !== 'Atracado') a.append(el('span', 'am-sub', 'espera de ' + hh(r.espera_h) + ' no fundeio'));
      const j = td(tr, r.janela_ini ? hm(r.janela_ini) + '–' + hm(r.janela_fim) : (r.fora_da_janela && r.atracacao_fonte === 'Programado' ? 'fora da janela típica' : '—'));
      if (r.proxima_janela) j.append(el('span', 'am-sub', 'próxima: ' + dhm(r.proxima_janela)));
      td(tr, r.preamar ? hm(r.preamar) + ' · ' + m(r.preamar_altura) : '—');
      const de = td(tr, dhm(r.desatracacao_prevista));
      if (r.desatracacao_fonte) de.append(el('span', 'am-sub', r.desatracacao_fonte === 'Programado' ? 'anunciada no grupo' : r.desatracacao_fonte === 'Estimativa (na maré)' ? 'permanência típica + espera da maré' : 'permanência típica'));
      td(tr, r.situacao === 'Atracado' ? 'Já no cais' : (r.motivo || '—'));
      const c = td(tr, ''); if (r.confianca) c.append(el('span', 'jc-conf ' + r.confianca, r.confianca));
      tb.append(tr);
    });
    if (!tb.children.length) { const tr = el('tr'); const c = td(tr, 'Nenhum barco na fila no último boletim.'); c.colSpan = 9; tb.append(tr); }
  }

  function tabua(d) {
    const box = $('jc-tabua'); box.replaceChildren();
    const ref = D(d.referencia);
    const by = new Map();
    d.mares.filter((p) => D(p.t) >= new Date(+ref - 6 * 36e5)).forEach((p) => { const k = p.t.slice(0, 10); if (!by.has(k)) by.set(k, []); by.get(k).push(p); });
    [...by.entries()].slice(0, 7).forEach(([k, ps]) => {
      const c = el('div', 'jc-dia'); const dd = D(k + 'T12:00');
      c.append(el('b', '', DS[dd.getDay()] + ' ' + k.slice(8, 10) + '/' + k.slice(5, 7)));
      ps.forEach((p) => c.append(el('span', p.tipo === 'Preamar' ? 'pm' : 'bm', (p.tipo === 'Preamar' ? 'PM ' : 'BM ') + hm(p.t) + ' · ' + m(p.h))));
      box.append(c);
    });
  }

  function regras(d) {
    const ul = $('jc-regras'); ul.replaceChildren();
    const e = d.estudo || {};
    const L = [
      `Em ${e.boletins ? e.boletins.toLocaleString('pt-BR') : '—'} boletins (${e.periodo ? dhm(e.periodo[0]).slice(4, 9) + '/' + e.periodo[0].slice(2, 4) + ' a ' + dhm(e.periodo[1]).slice(4, 9) + '/' + e.periodo[1].slice(2, 4) : ''}) nunca houve mais de ${d.regras ? d.regras.capacidade : 2} barcos no cais ao mesmo tempo.`,
      'Sozinho: ' + (d.regras ? d.regras.exclusivo : ''),
      'Médio: ' + (d.regras ? d.regras.medio : ''),
      'Pequeno: ' + (d.regras ? d.regras.pequeno : ''),
      'Luz do dia: a Marinha não permite manobra à noite. A previsão só usa horários entre o nascer e o pôr do sol, com 20 min de tolerância (no histórico, 98% das manobras programadas ficaram dentro desse horário).',
      'Maré: a janela de cada barco vem das manobras programadas pelo porto no histórico (quanto antes e depois da preamar) e a maré mínima é a mais baixa com que ele costuma atracar, o que reflete o calado.',
    ];
    L.forEach((t) => ul.append(el('li', '', t)));
    const tb = $('jc-tab-perfis').querySelector('tbody'); tb.replaceChildren();
    d.perfis.forEach((p) => {
      const tr = el('tr');
      const n = td(tr, nm(p.embarcacao), 'name'); if (isAM(p)) { n.append(el('span', 'am-badge', 'AM')); tr.classList.add('am-row-am'); }
      const c = td(tr, ''); c.append(el('span', 'jc-cls ' + p.classe, CLS[p.classe]));
      c.title = CLS_T[p.classe] + ' · ' + (p.classe_origem || '');
      if (p.pct_sozinho != null) c.append(el('span', 'am-sub', 'sozinho em ' + Math.round(p.pct_sozinho * 100) + '%' + (p.classe_origem === 'Informado pela Além Mar' ? ' · informado' : '')));
      c.style.whiteSpace = 'nowrap';
      td(tr, p.dividiu_com);
      td(tr, m(p.mare_min_m), 'num');
      td(tr, 'de ' + hh(p.janela_antes_h) + ' antes a ' + hh(p.janela_depois_h) + ' depois');
      td(tr, p.sai_na_mare ? 'Sim' : 'Não, sai quando termina');
      const pe = td(tr, hh(p.permanencia_h), 'num'); pe.append(el('span', 'am-sub', hh(p.permanencia_q1_h) + ' a ' + hh(p.permanencia_q3_h)));
      tb.append(tr);
    });
  }

  function acuracia(d) {
    const a = d.acuracia; const tb = $('jc-tab-acc').querySelector('tbody'); tb.replaceChildren();
    if (!a) { $('jc-card-acc').hidden = true; return; }
    $('jc-acc-nota').textContent = 'Teste com o histórico de ' + a.periodo + '. ' + a.metodo;
    const p = (x) => Math.round(x * 100) + '%';
    a.linhas.forEach((l) => { const tr = el('tr'); td(tr, l.grupo); td(tr, String(l.n), 'num'); td(tr, p(l.mesma_mare), 'num'); td(tr, hh(l.erro_mediano_h), 'num'); td(tr, p(l.base_mesma_mare), 'num'); td(tr, hh(l.base_erro_mediano_h), 'num'); tb.append(tr); });
  }

  window.amJanelas = () => {
    if (window.amPage !== 'janelas') return;
    const r = dash.data('janelas_cais');
    if (r.status !== 'ok' || !r.data || !r.data.previsoes) {
      if (r.status !== 'loading') $('jc-ref').textContent = 'Previsão das janelas ainda não disponível.';
      return;
    }
    const d = r.data;
    $('jc-ref').textContent = 'Previsão feita a partir do boletim de ' + dhm(d.referencia) + '. A linha laranja marca esse boletim; à direita dela tudo é previsão. Passe o mouse nas barras para ver os horários.';
    try { tiles(d); } catch (e) { console.error(e); }
    try { chart(d); } catch (e) { console.error(e); }
    try { tabela(d); } catch (e) { console.error(e); }
    try { tabua(d); } catch (e) { console.error(e); }
    try { regras(d); } catch (e) { console.error(e); }
    try { acuracia(d); } catch (e) { console.error(e); }
  };
  const prev = window.amRedraw;
  window.amRedraw = () => { if (prev) prev(); window.amJanelas(); };
  dash.onData(() => window.amJanelas());
  if (location.hash.slice(1) === 'janelas' && window.amShow) window.amShow('janelas');
})();
