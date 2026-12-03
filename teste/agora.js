/* Radar Noronha · quadro "Agora no Porto de Santo Antônio" (Visão geral). */
(() => {
  const $ = (id) => document.getElementById(id);
  const D = (s) => (s ? new Date(s) : null);
  const pad = (n) => String(n).padStart(2, '0');
  const DS = ['dom', 'seg', 'ter', 'qua', 'qui', 'sex', 'sáb'];
  const dhm = (s) => { const d = D(s); return d ? DS[d.getDay()] + ' ' + pad(d.getDate()) + '/' + pad(d.getMonth() + 1) + ' ' + pad(d.getHours()) + ':' + pad(d.getMinutes()) : '—'; };
  const hm = (s) => { const d = D(s); return d ? pad(d.getHours()) + ':' + pad(d.getMinutes()) : '—'; };
  const el = (t, c, x) => { const e = document.createElement(t); if (c) e.className = c; if (x != null) e.textContent = x; return e; };
  const nm = (s) => (window.am && am.nome ? am.nome(s) : s);
  const hh = (x) => (x == null ? '' : (am.h ? am.h(x) : x + ' h'));
  const CLS = { exclusivo: 'fica sozinho no cais', medio: 'divide só com pequeno', pequeno: 'divide o cais' };

  function linha(box, k, v, tag, why) {
    box.append(el('span', 'k', k));
    const c = el('span'); c.append(el('b', '', v));
    if (tag) { c.append(document.createTextNode(' ')); c.append(el('span', 'ag-tag ' + (tag === 'Programado' ? 'prog' : tag === 'Mensagem' ? 'msg' : ''), tag)); }
    if (why) c.append(el('div', 'why', why));
    box.append(c);
  }

  window.amAgora = () => {
    if (window.amPage && window.amPage !== 'visao') return;
    const s = dash.data('situacao_atual'), j = dash.data('janelas_cais');
    if (s.status !== 'ok') return;
    const sit = s.data || [];
    const jc = j.status === 'ok' && j.data && j.data.previsoes ? j.data : null;
    const pv = new Map((jc ? jc.previsoes : []).map((p) => [p.embarcacao, p]));
    const cls = new Map((jc ? jc.perfis : []).map((p) => [p.embarcacao, p.classe]));
    const ref = sit.length ? sit[0].referencia || sit[0].boletim : null;
    $('ag-ref').textContent = ref ? 'Situação em ' + dhm(ref) + (sit.some((r) => r.fonte_situacao && r.fonte_situacao !== 'Boletim do grupo') ? ' (boletim + mensagens depois dele)' : ' (último boletim)') : '';
    const grupos = { Atracado: [], Fundeio: [], Navegando: [] };
    sit.forEach((r) => { if (grupos[r.situacao]) grupos[r.situacao].push(r); });
    // cais: vagas
    const cais = $('ag-cais'); cais.replaceChildren();
    const no = grupos.Atracado;
    const temExcl = no.some((r) => cls.get(r.embarcacao) === 'exclusivo');
    const vg = el('span', 'ag-vagas');
    for (let i = 0; i < 2; i++) { const x = el('i', 'ag-vaga' + (temExcl ? ' excl' : i < no.length ? ' on' : '')); vg.append(x); }
    let txt;
    if (!no.length) txt = 'Cais livre.';
    else if (temExcl) txt = 'Cais ocupado por ' + nm(no[0].embarcacao) + ', que fica sozinho no cais: ninguém mais atraca até ele sair.';
    else if (no.length >= 2) txt = 'Cais lotado (2 barcos).';
    else { const c = cls.get(no[0].embarcacao); txt = 'Cais com ' + nm(no[0].embarcacao) + '. ' + (c === 'medio' ? 'Cabe mais um barco pequeno (Alro, Argonauta, Farol das Rocas…).' : c === 'pequeno' ? 'Cabe mais um barco que não fique sozinho no cais.' : 'Pode caber mais um barco.'); }
    cais.append(vg, el('span', '', txt));
    const ordem = {
      Atracado: (r) => (pv.get(r.embarcacao) || {}).desatracacao_prevista || r.previsao || '9',
      Fundeio: (r) => (pv.get(r.embarcacao) || {}).atracacao_prevista || r.previsao || '9',
      Navegando: (r) => r.previsao || '9',
    };
    const cor = { Atracado: 'var(--am-green)', Fundeio: 'var(--color-warn)', Navegando: 'var(--am-nav)' };
    [['Atracado', 'ag-atr', 'ag-n-atr'], ['Fundeio', 'ag-fun', 'ag-n-fun'], ['Navegando', 'ag-nav', 'ag-n-nav']].forEach(([st, id, nid]) => {
      const box = $(id); box.replaceChildren();
      const rows = grupos[st].slice().sort((a, b) => String(ordem[st](a)).localeCompare(String(ordem[st](b))));
      $(nid).textContent = String(rows.length);
      if (!rows.length) { box.append(el('div', 'ag-empty', st === 'Atracado' ? 'Nenhum barco no cais.' : st === 'Fundeio' ? 'Ninguém esperando na boia.' : 'Nenhum barco navegando para Noronha.')); return; }
      rows.forEach((r) => {
        const p = pv.get(r.embarcacao) || {};
        const it = el('div', 'ag-item' + (r.empresa === 'Além Mar' ? ' am' : '')); it.style.setProperty('--c', cor[st]);
        const n = el('div', 'nm', nm(r.embarcacao)); if (r.empresa === 'Além Mar') n.append(el('span', 'am-badge', 'AM'));
        const c = cls.get(r.embarcacao); if (c) n.append(el('span', 'ag-tag', CLS[c]));
        it.append(n);
        const desde = st === 'Navegando' ? 'Saiu de ' + (r.origem && r.origem !== 'Não informado' ? r.origem : 'continente') + ' ' + dhm(r.desde) : (st === 'Fundeio' ? 'Na boia desde ' : 'Atracou ') + dhm(r.desde);
        it.append(el('div', 'k', desde + (r.horas_na_situacao != null ? ' · há ' + hh(r.horas_na_situacao) : '') + (r.fonte_situacao === 'Mensagem no grupo' ? ' · por mensagem' : '')));
        const pr = el('div', 'prox');
        if (st === 'Atracado') {
          const t = p.desatracacao_prevista || r.previsao;
          const prog = (p.desatracacao_fonte || r.previsao_tipo) === 'Programado';
          linha(pr, 'Sai do cais', dhm(t), prog ? 'Programado' : 'Estimativa', !prog && p.desatracacao_fonte === 'Estimativa (na maré)' ? 'permanência típica do barco + espera da maré' : (!prog ? 'permanência típica do barco' : ''));
          if (r.alerta) pr.append(el('span', 'k', ''), el('span', 'am-alert', r.alerta));
        } else if (st === 'Fundeio') {
          linha(pr, 'Atraca', p.atracacao_prevista ? dhm(p.atracacao_prevista) : (r.previsao ? dhm(r.previsao) : '—'), (p.atracacao_fonte || r.previsao_tipo) === 'Programado' ? 'Programado' : 'Estimativa', p.motivo && p.atracacao_fonte !== 'Programado' ? p.motivo : '');
          if (p.janela_ini) linha(pr, 'Janela', hm(p.janela_ini) + '–' + hm(p.janela_fim) + ' (preamar ' + hm(p.preamar) + ')');
        } else {
          const faixa = r.previsao_min && r.previsao_max ? 'entre ' + dhm(r.previsao_min) + ' e ' + hm(r.previsao_max) : '';
          linha(pr, 'Chega à boia', r.previsao ? dhm(r.previsao) : '—', r.previsao_tipo === 'Programado' ? 'Programado' : 'Estimativa', faixa);
          linha(pr, 'Atraca', p.atracacao_prevista ? dhm(p.atracacao_prevista) : '—', p.atracacao_fonte === 'Programado' ? 'Programado' : 'Estimativa', p.atracacao_fonte !== 'Programado' ? [p.espera_h != null ? 'cerca de ' + hh(p.espera_h) + ' na boia' : '', p.motivo || ''].filter(Boolean).join(' · ') : '');
        }
        it.append(pr);
        box.append(it);
      });
    });
  };
  const prev = window.amRedraw;
  window.amRedraw = () => { if (prev) prev(); window.amAgora(); };
  dash.onData(() => window.amAgora());
  document.addEventListener('click', (e) => { if (e.target && e.target.id === 'ag-link-janelas') { e.preventDefault(); if (window.amShow) window.amShow('janelas'); } });
})();
