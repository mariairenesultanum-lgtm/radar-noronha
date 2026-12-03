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
      if (r.atracacao_fonte === 'Programado' || r.atracacao_fonte === 'Cenário') { a.append(document.createTextNode(' ')); a.append(el('span', 'am-pill prog', r.atracacao_fonte)); }
      if (r.cenario) n.append(el('span', 'am-sub', 'saída do cenário'));
      if (r.espera_h != null && r.situacao !== 'Atracado') a.append(el('span', 'am-sub', 'espera de ' + hh(r.espera_h) + ' no fundeio'));
      const j = td(tr, r.janela_ini ? hm(r.janela_ini) + '–' + hm(r.janela_fim) : (r.fora_da_janela && r.atracacao_fonte === 'Programado' ? 'fora da janela típica' : '—'));
      if (r.proxima_janela) j.append(el('span', 'am-sub', 'próxima: ' + dhm(r.proxima_janela)));
      td(tr, r.preamar ? hm(r.preamar) + ' · ' + m(r.preamar_altura) : '—');
      const de = td(tr, dhm(r.desatracacao_prevista));
      if (r.desatracacao_fonte) de.append(el('span', 'am-sub', r.desatracacao_fonte === 'Programado' ? 'anunciada no grupo' : r.desatracacao_fonte === 'Cenário' ? 'definida no cenário' : r.desatracacao_fonte === 'Estimativa (na maré)' ? 'permanência típica + espera da maré' : 'permanência típica'));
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
      const pe = td(tr, hh(p.permanencia_media_h != null ? p.permanencia_media_h : p.permanencia_h), 'num'); pe.append(el('span', 'am-sub', 'normalmente ' + hh(p.permanencia_q1_h) + ' a ' + hh(p.permanencia_q3_h)));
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

  /* ---------- simulador ---------- */
  const LS = 'radar-noronha-cenarios';
  let cen = []; try { cen = JSON.parse(localStorage.getItem(LS) || '[]') || []; } catch (e) { cen = []; }
  const salvar = () => { try { localStorage.setItem(LS, JSON.stringify(cen)); } catch (e) {} };
  let motor = null, motorRef = null, ultimo = null, base = null;
  const MO = () => window.JanelasMotor;
  const getMotor = (d) => { if (!d.sim || !MO()) return null; if (motorRef !== d.sim.ref) { motor = MO()(d.sim); motorRef = d.sim.ref; } return motor; };
  const recifeStr = (mins) => MO().fm(mins - 60); // hora de Noronha -> hora de Recife
  const dhmR = (mins) => dhm(recifeStr(mins));
  const TIPO = { saida: 'sai de', desatracacao: 'desatraca', atracacao: 'atraca', retirar: 'sai da fila' };
  const cenTexto = (c) => c.tipo === 'retirar' ? nm(c.v) + ' sai da fila' : c.tipo === 'saida'
    ? nm(c.v) + ' sai de ' + c.porto + ' ' + dhmR(c.t) + ' (Recife)'
    : nm(c.v) + ' ' + TIPO[c.tipo] + ' ' + dhm(MO().fm(c.t)) + ' (Noronha)';

  function visao(d) {
    const M = getMotor(d);
    if (!M || !cen.length) return d;
    const valid = cen.filter((c) => c.tipo === 'retirar' || c.t >= M.ref - 1440);
    const r = M.rodar(valid);
    const emp = d.sim.empresa || {};
    return Object.assign({}, d, {
      previsoes: r.previsoes.map((x) => Object.assign(x, { empresa: emp[x.embarcacao] })),
      ocupacao: r.ocupacao.map((x) => Object.assign(x, { empresa: emp[x.embarcacao] })),
      _cenario: true,
    });
  }

  function formulario(d) {
    const M = getMotor(d); const card = $('jc-card-sim');
    if (!M) { card.hidden = true; $('jc-card-melhor').hidden = true; return; }
    const frota = d.sim.frota.slice().sort();
    const fill = (sel, list) => { const v = sel.value; sel.replaceChildren(...list.map((x) => { const o = el('option', '', nm(x) + ((d.sim.empresa || {})[x] === 'Além Mar' ? ' (AM)' : '')); o.value = x; return o; })); if (list.includes(v)) sel.value = v; };
    fill($('jc-f-barco'), frota);
    const am_ = frota.filter((x) => (d.sim.empresa || {})[x] === 'Além Mar');
    fill($('jc-m-barco'), am_.length ? am_ : frota);
    const refR = recifeStr(M.ref);
    const inicioHora = refR.slice(0, 13) + ':00';
    if (!$('jc-m-de').value) $('jc-m-de').value = inicioHora;
    if (!$('jc-f-quando').value) $('jc-f-quando').value = inicioHora;
    const tipo = $('jc-f-tipo').value;
    $('jc-f-porto-l').hidden = tipo !== 'saida';
    $('jc-f-quando-l').hidden = tipo === 'retirar';
    $('jc-f-quando-lab').textContent = tipo === 'saida' ? 'Quando (hora de Recife)' : 'Quando (hora de Noronha)';
    const v = $('jc-f-barco').value;
    const tr = v ? M.travessia(v, $('jc-f-porto').value) : null;
    $('jc-f-dica').textContent = tipo === 'saida' && tr ? 'Travessia típica do ' + nm(v) + ' saindo de ' + $('jc-f-porto').value + ': ' + hh(tr.med) + (tr.media ? ' (média ' + hh(tr.media) + ')' : '') + ', normalmente entre ' + hh(tr.q1) + ' e ' + hh(tr.q3) + (tr.n ? '' : '; sem histórico próprio, usei barcos parecidos') + '. Se o barco já estiver na rota, a nova saída substitui a atual.'
      : tipo === 'desatracacao' ? 'Use para "o barco X vai sair do cais tal hora". Quem está atrás dele na fila é recalculado.'
      : tipo === 'atracacao' ? 'Use quando souber que o porto vai atracar um barco num horário. Ele entra na frente da fila nesse horário.'
      : 'Tira o barco da fila (por exemplo, se ele desistiu ou mudou de rota).';
    const ul = $('jc-cen'); ul.replaceChildren();
    cen.forEach((c, i) => { const li = el('li', '', cenTexto(c)); const b = el('button', '', '×'); b.title = 'Remover'; b.setAttribute('aria-label', 'Remover ' + cenTexto(c)); b.onclick = () => { cen.splice(i, 1); salvar(); window.amJanelas(); }; li.append(b); ul.append(li); });
    $('jc-cen-limpar').hidden = !cen.length;
    $('jc-sim-ativo').hidden = !cen.length;
  }

  function ligar() {
    if (ligar.ok) return; ligar.ok = true;
    ['jc-f-tipo', 'jc-f-barco', 'jc-f-porto'].forEach((id) => $(id).addEventListener('change', () => base && formulario(base)));
    $('jc-f-add').addEventListener('click', () => {
      if (!base) return; const M = getMotor(base); if (!M) return;
      const tipo = $('jc-f-tipo').value, v = $('jc-f-barco').value;
      const c = { tipo, v };
      if (tipo !== 'retirar') {
        const q = $('jc-f-quando').value; if (!q) { $('jc-f-dica').textContent = 'Informe data e hora.'; return; }
        c.t = MO().pm(q) + (tipo === 'saida' ? 60 : 0);
      }
      if (tipo === 'saida') c.porto = $('jc-f-porto').value;
      cen = cen.filter((x) => !(x.v === v && (x.tipo === tipo || tipo === 'saida' || tipo === 'retirar')));
      cen.push(c); salvar(); window.amJanelas();
    });
    $('jc-cen-limpar').addEventListener('click', () => { cen = []; salvar(); window.amJanelas(); });
    $('jc-m-ir').addEventListener('click', () => { melhor.on = true; melhor(base); });
  }

  function melhor(d) {
    const M = getMotor(d); if (!M) return;
    const v = $('jc-m-barco').value, porto = $('jc-m-porto').value, dias = Number($('jc-m-dias').value);
    const ini = Math.max(MO().pm($('jc-m-de').value) + 60, M.ref - 1440);
    const r = M.melhorSaida(cen, v, porto, ini, ini + dias * 1440);
    const ops = r.opcoes;
    const box = $('jc-m-chart'), tbx = $('jc-m-box');
    const naRota = d.sim.estado.find((e) => e.v === v);
    $('jc-m-nota').textContent = 'Travessia típica do ' + nm(v) + ' saindo de ' + porto + ': ' + hh(r.travessia.med) + (r.travessia.media ? ' (média ' + hh(r.travessia.media) + ')' : '') + ', normalmente entre ' + hh(r.travessia.q1) + ' e ' + hh(r.travessia.q3) + '. A simulação usa o valor típico, que acertou mais que a média nos testes.'
      + (naRota ? ' Atenção: o ' + nm(v) + ' já aparece na rota no último boletim (' + naRota.st.toLowerCase() + '); a simulação troca essa viagem pela nova saída.' : '')
      + (cen.length ? ' Inclui o seu cenário (' + cen.length + ' mudança' + (cen.length > 1 ? 's' : '') + ').' : '');
    if (!ops.length) { box.hidden = true; tbx.hidden = true; return; }
    box.hidden = false; tbx.hidden = false;
    // agrupa saídas consecutivas que caem na mesma atracação
    const grupos = [];
    ops.forEach((o) => { const g = grupos[grupos.length - 1]; if (g && g.preamar === o.preamar) { g.ate = o.saida; g.itens.push(o); } else grupos.push({ de: o.saida, ate: o.saida, atracacao: o.atracacao, preamar: o.preamar, itens: [o] }); });
    grupos.forEach((g) => { const ult = g.itens[g.itens.length - 1]; g.espera_min = ult.espera_h; g.espera_max = g.itens[0].espera_h; g.robusta = g.itens.some((x) => x.robusta); g.cheg_de = g.itens[0].chegada; g.cheg_ate = ult.chegada; g.des = ult.desatracacao; g.motivo = ult.motivo; g.melhor = g.itens.filter((x) => x.robusta).slice(-1)[0] || ult; });
    // uma linha por atracação possível, em ordem de data; saída recomendada = a mais tarde do grupo (menos boia, mesma atracação)
    grupos.forEach((g) => { const rob = g.itens.filter((x) => x.robusta); const pool = rob.length ? rob : g.itens; const mn = d3.min(pool, (x) => x.espera_h); g.rec = pool.filter((x) => x.espera_h <= mn + 0.05)[0]; });
    const top = grupos.slice(0, 8);
    const minEsp = d3.min(top, (g) => g.rec.espera_h);
    const melhorG = top.find((g) => g.rec.espera_h === minEsp && g.rec.robusta) || top.find((g) => g.rec.espera_h === minEsp);
    // gráfico: tempo na boia por horário de saída
    box.replaceChildren();
    const W = Math.max(320, box.clientWidth), H = 200, ML = 44, MR = 10, MB = 26;
    const x = d3.scaleLinear().domain([ops[0].saida - 30, ops[ops.length - 1].saida + 30]).range([ML, W - MR]);
    const y = d3.scaleLinear().domain([0, Math.max(6, d3.max(ops, (o) => o.espera_h))]).nice().range([H - MB, 8]);
    const svg = d3.select(box).append('svg').attr('width', W).attr('height', H).attr('role', 'img').attr('aria-label', 'Tempo na boia por horário de saída');
    y.ticks(4).forEach((t) => { svg.append('line').attr('x1', ML).attr('x2', W - MR).attr('y1', y(t)).attr('y2', y(t)).attr('stroke', 'var(--color-border-line)'); svg.append('text').attr('x', ML - 6).attr('y', y(t) + 4).attr('text-anchor', 'end').attr('font-size', 11).attr('fill', 'var(--color-fg-muted)').text(t + ' h'); });
    const bw = Math.max(1, (x(ops[0].saida + 60) - x(ops[0].saida)) - 1);
    const tip = am.tip(box);
    svg.append('g').selectAll('rect').data(ops).join('rect').attr('x', (o) => x(o.saida) - bw / 2).attr('width', bw).attr('y', (o) => y(o.espera_h)).attr('height', (o) => Math.max(1, y(0) - y(o.espera_h)))
      .attr('fill', (o) => (o.robusta ? 'var(--am-green)' : 'var(--am-nav)')).attr('opacity', (o) => (o.robusta ? 0.95 : 0.6))
      .on('mousemove', (ev, o) => { const [mx, my] = d3.pointer(ev, box); am.showTip(box, tip, [['Saída ' + dhmR(o.saida) + ' (Recife)'], ['Chega ao fundeio', dhm(MO().fm(o.chegada))], ['Atraca', dhm(MO().fm(o.atracacao))], ['Na boia', hh(Math.round(o.espera_h * 10) / 10)], ['Folga na travessia', o.robusta ? 'sim' : 'não']], mx, my); })
      .on('mouseleave', () => { tip.hidden = true; });
    const dias0 = []; for (let t = Math.ceil((ops[0].saida - 60) / 1440) * 1440 + 60; t <= ops[ops.length - 1].saida; t += 1440) dias0.push(t);
    svg.append('g').selectAll('text').data(dias0).join('text').attr('x', (t) => x(t) + 3).attr('y', H - 8).attr('font-size', 11).attr('fill', 'var(--color-fg-muted)').text((t) => dhmR(t).slice(0, 9));
    svg.append('g').selectAll('line').data(dias0).join('line').attr('x1', (t) => x(t)).attr('x2', (t) => x(t)).attr('y1', 8).attr('y2', H - MB).attr('stroke', 'var(--color-border-line)');
    // tabela das melhores janelas
    const tb = $('jc-m-tab').querySelector('tbody'); tb.replaceChildren();
    top.forEach((g, i) => {
      const o = g.rec;
      const tr = el('tr'); if (g === melhorG) tr.classList.add('jc-best');
      const c0 = td(tr, dhmR(o.saida));
      c0.append(el('span', 'am-sub', g.de === g.ate ? 'só esse horário cai nessa maré' : 'saídas de ' + dhmR(g.de) + ' a ' + dhmR(g.ate) + ' caem na mesma maré (sair antes = mais tempo na boia)'));
      if (i === 0) c0.append(el('span', 'am-sub', '★ atraca mais cedo'));
      if (g === melhorG) c0.append(el('span', 'am-sub', '★ menor tempo na boia'));
      td(tr, dhm(MO().fm(o.chegada)));
      const a = td(tr, dhm(MO().fm(o.atracacao))); a.append(el('span', 'am-sub', o.motivo || ''));
      td(tr, hh(Math.round(o.espera_h * 10) / 10), 'num');
      td(tr, o.robusta ? 'Sim' : 'Não: se atrasar, perde a janela');
      td(tr, dhm(MO().fm(o.desatracacao)));
      const bt = el('button', 'jc-btn mini ghost', 'Usar no cenário'); bt.onclick = () => { cen = cen.filter((x) => x.v !== v); cen.push({ tipo: 'saida', v, porto, t: o.saida }); salvar(); window.amJanelas(); try { $('jc-card-sim').scrollIntoView({ behavior: 'smooth', block: 'start' }); } catch (e) {} };
      td(tr, '').append(bt);
      tb.append(tr);
    });
  }

  window.amJanelas = () => {
    if (window.amPage !== 'janelas') return;
    const r = dash.data('janelas_cais');
    if (r.status !== 'ok' || !r.data || !r.data.previsoes) {
      if (r.status !== 'loading') $('jc-ref').textContent = 'Previsão das janelas ainda não disponível.';
      return;
    }
    const d = r.data; base = d;
    try { ligar(); formulario(d); } catch (e) { console.error(e); }
    let v = d; try { v = visao(d); } catch (e) { console.error(e); }
    $('jc-ref').textContent = (v._cenario ? 'CENÁRIO SIMULADO a partir do boletim de ' : 'Previsão feita a partir do boletim de ') + dhm(d.referencia) + '. A linha laranja marca esse boletim; à direita dela tudo é previsão. Passe o mouse nas barras para ver os horários.';
    try { tiles(v); } catch (e) { console.error(e); }
    try { chart(v); } catch (e) { console.error(e); }
    try { tabela(v); } catch (e) { console.error(e); }
    try { tabua(d); } catch (e) { console.error(e); }
    try { regras(d); } catch (e) { console.error(e); }
    try { acuracia(d); } catch (e) { console.error(e); }
    if (melhor.on) try { melhor(d); } catch (e) { console.error(e); }
  };
  const prev = window.amRedraw;
  window.amRedraw = () => { if (prev) prev(); window.amJanelas(); };
  dash.onData(() => window.amJanelas());
  if (location.hash.slice(1) === 'janelas' && window.amShow) window.amShow('janelas');
})();
