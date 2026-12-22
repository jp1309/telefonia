'use strict';
// Dashboard sin dependencias: lee output/telefonia.json y dibuja los gráficos en SVG.

const OPS = ['CONECEL', 'OTECEL', 'CNT'];
const MODS = [['PREPAGO', 'Prepago'], ['POSPAGO', 'Pospago'], ['TTUP', 'TTUP']];
const SERVS = [['TELEFONIA', 'Telefonía', '--TELEFONIA'], ['TELEFONIA E INTERNET', 'Telefonía e internet', '--TELINT'],
  ['INTERNET', 'Internet', '--INTERNET'], ['DATOS', 'Datos', '--DATOS']];
// UMTS y HSPA+ van juntas porque CONECEL dejó de separarlas en 2024
const TECS = [['CDMA y GSM', '--T2', ['CDMA', 'GSM']], ['UMTS y HSPA+', '--T3', ['UMTS', 'HSPA+']], ['LTE (4G)', '--T4', ['LTE']], ['5G', '--T5', ['5G']]];
const MES_C = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];
const MES_L = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];

const $ = id => document.getElementById(id);
const nf = d => {
  const f = new Intl.NumberFormat('es-EC', { minimumFractionDigits: d, maximumFractionDigits: d, useGrouping: 'always' });
  return v => f.format(Math.abs(v) < 0.5 / 10 ** d ? 0 : v).replace('-', '−');
};
const n0 = nf(0), n1 = nf(1);
const pct = v => n1(v) + '%';
const signo = (v, f) => (v > 0 ? '+' : '') + f(v);
const mesC = m => MES_C[+m.slice(5) - 1] + ' ' + m.slice(0, 4);
const mesL = m => MES_L[+m.slice(5) - 1] + ' de ' + m.slice(0, 4);
const mill = v => v === 0 ? '0' : n1(v / 1e6) + ' M';
const suma = (...ls) => ls[0].map((_, i) => ls.some(l => l[i] == null) ? null : ls.reduce((s, l) => s + l[i], 0));
const cociente = (a, b, k = 100) => a.map((v, i) => v == null || !b[i] ? null : v / b[i] * k);
const varAnual = s => s.map((v, i) => i < 12 || v == null || !s[i - 12] ? null : (v / s[i - 12] - 1) * 100);

// ---------- Motor de gráficos ----------

function escala(min, max, n = 7) {
  const bruto = (max - min || 1) / n, p = 10 ** Math.floor(Math.log10(bruto));
  const paso = [1, 2, 5, 10].find(k => k * p >= bruto) * p;
  const ticks = [];
  for (let k = Math.floor(min / paso + 1e-9); k <= Math.ceil(max / paso - 1e-9); k++) ticks.push(k * paso);
  return ticks;
}

function marcasX(meses, w) {
  const enero = meses.map((m, i) => [m, i]).filter(([m, i]) => i && m.slice(0, 4) !== meses[i - 1].slice(0, 4));
  if (meses.length <= 30) {
    const cada = Math.ceil(meses.length / (w / 78));
    return meses.map((m, i) => [i, mesC(m)]).filter(([i]) => (meses.length - 1 - i) % cada === 0);
  }
  const cada = Math.ceil(enero.length / (w / 48));
  return enero.filter((_, k) => k % cada === 0).map(([m, i]) => [i, m.slice(0, 4)]);
}

function tablaDatos(meses, series, fmt) {
  const d = document.createElement('details');
  d.innerHTML = '<summary>Ver datos en tabla</summary>';
  d.addEventListener('toggle', () => {
    if (!d.open || d.children[1]) return;
    const filas = meses.map((m, i) => series.every(s => s.v[i] == null) ? '' : `<tr><td>${mesC(m)}</td>${series.map(s => `<td>${s.v[i] == null ? '' : fmt(s.v[i])}</td>`).join('')}</tr>`).reverse();
    d.insertAdjacentHTML('beforeend', `<div class="tabla" tabindex="0" role="region" aria-label="Tabla de datos"><table><thead><tr><th>Mes</th>${series.map(s => `<th>${s.n}</th>`).join('')}</tr></thead><tbody>${filas.join('')}</tbody></table></div>`);
  });
  return d;
}

const leyenda = series => `<ul class="leyenda">${series.map(s => `<li style="--c:var(${s.c})">${s.n}</li>`).join('')}</ul>`;

/* cfg: { meses, series:[{n, c, v}], tipo:'linea'|'area'|'barras', fmt, fmtEje, ref:{v,n}, dominio:[a,b],
          etiquetas: nombre al final de cada línea, leyenda, tabla, alto, titulo } */
function grafico(caja, cfg) {
  caja._ro?.disconnect();
  caja.innerHTML = (cfg.leyenda ? leyenda(cfg.series) : '') + '<div class="lienzo"></div>';
  const lienzo = caja.querySelector('.lienzo');
  if (cfg.tabla !== false) caja.append(tablaDatos(cfg.meses, cfg.series, cfg.fmt));
  const pinta = () => dibuja(lienzo, cfg);
  let ancho = 0;
  caja._ro = new ResizeObserver(() => {
    if (lienzo.clientWidth !== ancho) { ancho = lienzo.clientWidth; pinta(); }
  });
  caja._ro.observe(lienzo);
}

function dibuja(lienzo, cfg) {
  const { meses, series, tipo = 'linea', fmt, fmtEje = fmt, ref, alto = 300 } = cfg;
  const W = lienzo.clientWidth, n = meses.length;
  if (!W) return;
  const apila = tipo !== 'linea';

  // Límites de cada valor: apilados (positivos y negativos por separado) o directos
  const sup = Array(n).fill(0), inf = Array(n).fill(0);
  const pares = series.map(s => s.v.map((v, i) => {
    if (v == null) return null;
    if (!apila) return [0, v];
    const a = v >= 0 ? sup : inf, ini = a[i];
    return [ini, a[i] += v];
  }));
  const todos = pares.flat().filter(Boolean).flat().concat(ref ? [ref.v] : []);
  const ticks = cfg.dominio ? escala(...cfg.dominio) : escala(Math.min(0, ...todos), Math.max(0, ...todos), alto < 260 ? 5 : 7);
  const y0 = ticks[0], y1 = cfg.dominio ? cfg.dominio[1] : ticks.at(-1);

  const margenDer = cfg.etiquetas ? Math.max(...series.map(s => cfg.etiquetas(s).length)) * 7.2 + 14 : 10;
  const M = { t: 12, r: margenDer, b: 26, l: Math.max(...ticks.map(t => fmtEje(t).length)) * 7.4 + 10 };
  const iw = W - M.l - M.r, ih = alto - M.t - M.b;
  const banda = iw / n;
  const X = i => tipo === 'barras' ? M.l + banda * (i + .5) : M.l + (n > 1 ? i / (n - 1) : 0) * iw;
  const Y = v => M.t + (y1 - v) / (y1 - y0) * ih;
  let g = '';

  for (const t of ticks) {
    g += `<line x1="${M.l}" x2="${W - M.r}" y1="${Y(t)}" y2="${Y(t)}" stroke="var(--grid)"/>`
      + `<text x="${M.l - 8}" y="${Y(t) + 4}" text-anchor="end">${fmtEje(t)}</text>`;
  }
  for (const [i, t] of marcasX(meses, iw)) {
    const x = Math.min(X(i), W - t.length * 3.6);
    g += `<text x="${x}" y="${alto - 6}" text-anchor="middle">${t}</text>`;
  }

  const camino = pts => pts.map((p, i) => (i ? 'L' : 'M') + p[0].toFixed(1) + ' ' + p[1].toFixed(1)).join('');
  series.forEach((s, k) => {
    const idx = pares[k].map((p, i) => p && i).filter(i => i !== null);
    if (!idx.length) return;
    if (tipo === 'barras') {
      const w = Math.min(24, banda * .7);
      for (const i of idx) {
        const [a, b] = pares[k][i].map(Y), h = Math.abs(a - b) - 1.5;
        if (h > 0) g += `<rect x="${X(i) - w / 2}" y="${Math.min(a, b) + .75}" width="${w}" height="${h}" fill="var(${s.c})"/>`;
      }
    } else if (tipo === 'area') {
      g += `<path d="${camino(idx.map(i => [X(i), Y(pares[k][i][1])]).concat(idx.slice().reverse().map(i => [X(i), Y(pares[k][i][0])])))}Z" fill="var(${s.c})" stroke="var(--bg)" stroke-width="1.5"/>`;
    } else {
      g += `<path d="${camino(idx.map(i => [X(i), Y(pares[k][i][1])]))}" fill="none" stroke="var(${s.c})" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round"/>`;
      const u = idx.at(-1);
      g += `<circle cx="${X(u)}" cy="${Y(pares[k][u][1])}" r="4.5" fill="var(${s.c})" stroke="var(--bg)" stroke-width="2"/>`;
    }
  });
  if (y0 <= 0) g += `<line x1="${M.l}" x2="${W - M.r}" y1="${Y(0)}" y2="${Y(0)}" stroke="var(--ink)" stroke-width="1.2"/>`;
  if (ref) g += `<line x1="${M.l}" x2="${W - M.r}" y1="${Y(ref.v)}" y2="${Y(ref.v)}" stroke="var(--ink2)" stroke-width="1.5" stroke-dasharray="6 4"/>`;

  if (cfg.etiquetas) {
    // Etiquetas al final de la línea, separadas al menos 16 px si convergen
    const e = series.map((s, k) => {
      const p = pares[k].at(-1);
      return p && { t: cfg.etiquetas(s), y: Y(apila ? (p[0] + p[1]) / 2 : p[1]) };
    }).filter(Boolean).sort((a, b) => a.y - b.y);
    e.forEach((a, i) => { if (i) a.y = Math.max(a.y, e[i - 1].y + 16); });
    const sobra = (e.at(-1)?.y ?? 0) - (alto - M.b);
    if (sobra > 0) { e.at(-1).y -= sobra; for (let i = e.length - 2; i >= 0; i--) e[i].y = Math.min(e[i].y, e[i + 1].y - 16); }
    for (const a of e) g += `<text class="fin" x="${W - M.r + 10}" y="${a.y + 4}">${a.t}</text>`;
  }

  lienzo.innerHTML = `<svg viewBox="0 0 ${W} ${alto}" height="${alto}" tabindex="0" role="img" aria-label="${cfg.titulo}. Use las flechas para recorrer los meses.">${g}<g class="cursor"></g></svg><div class="tip" hidden></div>`;

  // Cursor y tooltip, con ratón, dedo o teclado
  const svg = lienzo.querySelector('svg'), cur = lienzo.querySelector('.cursor'), tip = lienzo.querySelector('.tip');
  let act = n - 1;
  const oculta = () => { tip.hidden = true; cur.innerHTML = ''; };
  const hay = i => series.some(s => s.v[i] != null);
  const muestra = i => {
    const paso = i < act ? -1 : 1;
    i = Math.max(0, Math.min(n - 1, i));
    while (!hay(i) && i + paso >= 0 && i + paso < n) i += paso;  // salta periodos sin dato
    act = i;
    const x = X(act);
    cur.innerHTML = `<line x1="${x}" x2="${x}" y1="${M.t}" y2="${alto - M.b}" stroke="var(--ink2)"/>` + (tipo === 'linea'
      ? series.map((s, k) => pares[k][act] ? `<circle cx="${x}" cy="${Y(pares[k][act][1])}" r="4.5" fill="var(${s.c})" stroke="var(--bg)" stroke-width="2"/>` : '').join('') : '');
    tip.innerHTML = `<b>${mesC(meses[act])}</b>` + series.map(s =>
      `<span><span><i style="background:var(${s.c});align-self:center"></i>${s.n}</span><em>${s.v[act] == null ? 's/d' : fmt(s.v[act])}</em></span>`).join('')
      + (ref ? `<span>${ref.n}</span>` : '');
    tip.hidden = false;
    const tw = tip.offsetWidth;
    tip.style.left = Math.max(0, Math.min(W - tw, x + 14 + tw > W ? x - tw - 14 : x + 14)) + 'px';
  };
  const desde = ev => {
    const x = ev.clientX - svg.getBoundingClientRect().left;
    muestra(tipo === 'barras' ? Math.floor((x - M.l) / banda) : Math.round((x - M.l) / iw * (n - 1)));
  };
  svg.addEventListener('pointermove', desde);
  svg.addEventListener('pointerdown', desde);
  svg.addEventListener('pointerleave', oculta);
  svg.addEventListener('focus', () => svg.matches(':focus-visible') && muestra(act));
  svg.addEventListener('blur', oculta);
  svg.addEventListener('keydown', ev => {
    const d = { ArrowLeft: -1, ArrowRight: 1, PageUp: -12, PageDown: 12, Home: -n, End: n }[ev.key];
    if (d) { ev.preventDefault(); muestra(act + d); }
  });
}

function paneles(caja, meses, porOp, comun) {
  caja.innerHTML = leyenda(porOp[0].series) + porOp.map(p => `<div><h3>${p.op}</h3><div></div></div>`).join('');
  caja.querySelectorAll(':scope > div > div').forEach((el, i) =>
    grafico(el, { meses, series: porOp[i].series, tabla: false, titulo: porOp[i].op, ...comun }));
  caja.append(tablaDatos(meses, porOp.flatMap(p => p.series.map(s => ({ n: `${p.op} ${s.n.toLowerCase()}`, v: s.v }))), comun.fmt));
}

// ---------- Contenido ----------

function cabecera(D, dens, ihh) {
  const n = D.meses.length - 1, T = D.total, ult = D.meses[n];
  const desde = s => (s[n] / s[n - 12] - 1) * 100;
  const pre = suma(...OPS.map(o => D.operadores[o].modalidad.PREPAGO));
  const modT = suma(...OPS.flatMap(o => MODS.map(([m]) => D.operadores[o].modalidad[m])));
  const ppre = cociente(pre, modT);
  const lte = cociente(suma(...OPS.map(o => D.operadores[o].tecnologia.LTE)), T);
  const g5 = suma(...OPS.map(o => D.operadores[o].tecnologia['5G'])), ini5 = g5.findIndex(v => v > 0);

  // El texto se redacta a partir de los datos: sigue siendo correcto tras cada actualización
  const aporte = OPS.map(o => [o, D.operadores[o].total[n] - D.operadores[o].total[n - 12]]);
  const dT = T[n] - T[n - 12];
  const mayor = aporte.sort((a, b) => dT < 0 ? a[1] - b[1] : b[1] - a[1])[0];
  const cant = v => Math.abs(v) >= 1e6 ? n1(Math.abs(v) / 1e6) + ' millones' : n0(Math.abs(v) / 1e3) + ' mil';
  $('lead').textContent = `En ${mesL(ult)} había ${n1(T[n] / 1e6)} millones de líneas activas, ${cant(dT)} ${dT < 0 ? 'menos' : 'más'} que un año antes. `
    + `${dT < 0 ? 'La mayor reducción' : 'El mayor aumento'} fue ${dT < 0 ? 'la' : 'el'} de ${mayor[0]}: ${cant(mayor[1])}.`;

  const chispa = s => {
    const v = s.slice(-61), a = Math.min(...v), b = Math.max(...v), y = x => 31 - (x - a) / (b - a || 1) * 28;
    return `<svg viewBox="0 0 200 34" preserveAspectRatio="none" aria-hidden="true"><path d="${v.map((x, i) => (i ? 'L' : 'M') + (i / 60 * 200).toFixed(1) + ' ' + y(x).toFixed(1)).join('')}" fill="none" stroke="#7fd0e8" stroke-width="2" vector-effect="non-scaling-stroke"/></svg>`;
  };
  const kpis = [
    ['Líneas activas', n1(T[n] / 1e6) + ' M', signo(desde(T), pct) + ' en un año', T],
    ['Líneas por 100 hab.', n1(dens[n]), signo(dens[n] - dens[n - 12], n1) + ' en un año', dens],
    ['Líneas prepago', pct(ppre[n]), signo(ppre[n] - ppre[n - 12], n1) + ' puntos en un año', ppre],
    ['Líneas 4G (LTE)', pct(lte[n]), signo(lte[n] - lte[n - 12], n1) + ' puntos en un año', lte],
    ['Líneas 5G', n1(g5[n] / 1e6) + ' M', g5[n - 12] ? signo(desde(g5), pct) + ' en un año' : 'desde ' + mesC(D.meses[ini5]), g5],
    ['Concentración (IHH)', n0(ihh[n]), signo(ihh[n] - ihh[n - 12], n0) + ' en un año', ihh],
  ];
  $('kpis').innerHTML = kpis.map(([t, v, c, s]) => `<div><dt>${t}</dt><dd class="v">${v}</dd><dd class="c">${c}</dd>${chispa(s)}</div>`).join('');
  $('kpis').insertAdjacentHTML('afterend', '<p class="aclara">Las líneas pequeñas muestran los últimos cinco años.</p>');
  $('corte').textContent = `Corte: ${mesL(ult)}.`;
}

function resumen(D) {
  const n = D.meses.length - 1, T = D.total;
  const una = (o, m, k) => D.operadores[o][m][k][n];
  const filas = OPS.map(o => [o, [o]]).concat([['Total', OPS]]).map(([nom, ops]) => {
    const t = i => ops.reduce((s, o) => s + D.operadores[o].total[i], 0);
    const p = (m, ks) => pct(ops.reduce((s, o) => s + ks.reduce((a, k) => a + una(o, m, k), 0), 0) / t(n) * 100);
    return `<tr><th scope="row">${ops.length === 1 ? `<i style="background:var(--${nom})"></i>` : ''}${nom}</th>` + [n0(t(n)), pct(t(n) / T[n] * 100),
      signo((t(n) / t(n - 1) - 1) * 100, pct), signo((t(n) / t(n - 12) - 1) * 100, pct), p('modalidad', ['PREPAGO']), p('modalidad', ['POSPAGO']),
      p('tecnologia', ['LTE']), p('tecnologia', ['5G'])].map(v => `<td>${v}</td>`).join('') + '</tr>';
  });
  $('res-titulo').textContent = `Resumen por operador, ${mesL(D.meses[n])}`;
  $('resumen').innerHTML = `<table><thead><tr>${['Operador', 'Líneas', 'Participación', 'Variación mensual', 'Variación anual', 'Prepago', 'Pospago', '4G (LTE)', '5G']
    .map(h => `<th scope="col">${h}</th>`).join('')}</tr></thead><tbody>${filas.join('')}</tbody></table>`;
}

function notas(D) {
  for (const [k, t] of [['servicio', 'Archivo 1.1.1, servicio y densidad'], ['modalidad', 'Archivo 1.1.2, modalidad'], ['tecnologia', 'Archivo 1.1.3, tecnología']]) {
    const h = document.createElement('h3'), ol = document.createElement('ol');
    h.textContent = t;
    ol.append(...D.notas[k].map(x => Object.assign(document.createElement('li'), { textContent: x })));
    $('notas').append(h, ol);
  }
}

function explorador(D) {
  const dim = $('f-dim'), op = $('f-op'), med = $('f-med'), per = $('f-per');
  op.innerHTML = '<option value="">Todos</option>' + OPS.map(o => `<option>${o}</option>`).join('');

  const actualiza = () => {
    const d = dim.value, ops = op.value && d !== 'operador' ? [op.value] : OPS;
    op.disabled = d === 'operador';
    const partOpt = med.querySelector('[value=part]');
    partOpt.disabled = d === 'total';
    if (d === 'total' && med.value === 'part') med.value = 'nivel';

    const agrega = f => suma(...ops.map(o => f(D.operadores[o])));
    let series = {
      operador: () => OPS.map(o => ({ n: o, c: '--' + o, v: D.operadores[o].total })),
      modalidad: () => MODS.map(([k, n]) => ({ n, c: '--' + k, v: agrega(o => o.modalidad[k]) })),
      servicio: () => SERVS.map(([k, n, c]) => ({ n, c, v: agrega(o => o.servicio[k]) })),
      tecnologia: () => TECS.map(([n, c, ks]) => ({ n, c, v: agrega(o => suma(...ks.map(k => o.tecnologia[k]))) })),
      total: () => [{ n: op.value || 'Total', c: op.value ? '--' + op.value : '--OTECEL', v: agrega(o => o.total) }],
    }[d]();

    const m = med.value;
    // Con TTUP cercano a cero, su variación anual no es informativa
    if (m === 'anual') series = series.filter(s => s.n !== 'TTUP').map(s => ({ ...s, v: varAnual(s.v) }));
    if (m === 'part') { const t = suma(...series.map(s => s.v)); series = series.map(s => ({ ...s, v: cociente(s.v, t) })); }

    let ini = +per.value ? D.meses.length - per.value : 0;
    ini = Math.max(ini, Math.min(...series.map(s => s.v.findIndex(v => v != null))));
    const meses = D.meses.slice(ini);
    series = series.map(s => ({ ...s, v: s.v.slice(ini) }));

    const que = { nivel: 'Líneas activas', part: 'Participación en las líneas activas', anual: 'Variación anual de las líneas activas' }[m];
    const por = { operador: ' por operador', modalidad: ' por modalidad', servicio: ' por tipo de servicio', tecnologia: ' por tecnología', total: '' }[d];
    const quien = d !== 'operador' && op.value ? `, ${op.value}` : '';
    const titulo = `${que}${por}${quien}, ${meses[0].slice(0, 4)}-${meses.at(-1).slice(0, 4)}`;
    $('exp-titulo').textContent = titulo;
    $('exp-sub').textContent = { nivel: 'Millones de líneas (M)', part: 'Porcentaje del total', anual: 'Cambio porcentual frente al mismo mes del año anterior' }[m]
      + `, de ${mesL(meses[0])} a ${mesL(meses.at(-1))}`;
    const angosto = innerWidth < 600;
    grafico($('g-exp'), {
      meses, series, titulo, alto: angosto ? 340 : 420,
      tipo: m === 'part' ? 'area' : 'linea',
      dominio: m === 'part' ? [0, 100] : null,
      fmt: m === 'nivel' ? n0 : pct,
      fmtEje: m === 'nivel' ? v => n0(v / 1e6) + (v ? ' M' : '') : v => n0(v) + '%',
      leyenda: series.length > 3 || (angosto && series.length > 1),
      etiquetas: s => (series.length > 3 || angosto || series.length === 1 ? '' : s.n + ' ') + (m === 'nivel' ? mill(s.v.at(-1)) : pct(s.v.at(-1))),
    });
  };
  [dim, op, med, per].forEach(s => s.addEventListener('change', actualiza));
  actualiza();
}

function inicia(D) {
  const n = D.meses.length;
  const dens = cociente(D.total, D.poblacion);
  const ihh = D.total.map((t, i) => OPS.reduce((s, o) => s + (D.operadores[o].total[i] / t * 100) ** 2, 0));
  cabecera(D, dens, ihh);
  resumen(D);
  explorador(D);
  notas(D);

  grafico($('g-neto'), {
    meses: D.meses.slice(-24), tipo: 'barras', alto: 300, leyenda: true, titulo: 'Cambio mensual de líneas por operador',
    series: OPS.map(o => ({ n: o, c: '--' + o, v: D.operadores[o].total.map((v, i, a) => i ? (v - a[i - 1]) / 1e3 : null).slice(n - 24) })),
    fmt: v => signo(v, n1), fmtEje: n0,
  });

  const maxMod = Math.max(...OPS.flatMap(o => D.operadores[o].modalidad.PREPAGO)) / 1e6;
  paneles($('g-mod'), D.meses, OPS.map(op => ({
    op, series: MODS.slice(0, 2).map(([k, nom]) => ({ n: nom, c: '--' + k, v: D.operadores[op].modalidad[k].map(v => v / 1e6) })),
  })), { alto: 230, dominio: [0, escala(0, maxMod).at(-1)], fmt: nf(2), fmtEje: n0, etiquetas: s => n1(s.v.at(-1)) });

  const ini = D.operadores.CNT.servicio.TELEFONIA.findIndex(v => v != null);
  paneles($('g-serv'), D.meses.slice(ini), OPS.map(op => {
    const s = D.operadores[op].servicio, t = suma(...SERVS.map(([k]) => s[k]));
    return { op, series: SERVS.map(([k, nom, c]) => ({ n: nom, c, v: cociente(s[k], t).slice(ini) })) };
  }), { alto: 230, tipo: 'area', dominio: [0, 100], fmt: pct, fmtEje: v => n0(v) + '%' });

  paneles($('g-tec'), D.meses, OPS.map(op => {
    const s = D.operadores[op].tecnologia, t = suma(...Object.values(s));
    return { op, series: TECS.map(([n, c, ks]) => ({ n, c, v: cociente(suma(...ks.map(k => s[k])), t) })) };
  }), { alto: 230, tipo: 'area', dominio: [0, 100], fmt: pct, fmtEje: v => n0(v) + '%' });

  const ini5 = D.meses.findIndex((_, i) => OPS.some(o => D.operadores[o].tecnologia['5G'][i] > 0));
  grafico($('g-5g'), {
    meses: D.meses.slice(ini5), tipo: 'barras', alto: 300, leyenda: true, titulo: 'Líneas 5G por operador',
    series: OPS.map(o => ({ n: o, c: '--' + o, v: D.operadores[o].tecnologia['5G'].slice(ini5).map(v => v / 1e3) })), fmt: n1, fmtEje: n0,
  });

  grafico($('g-pob'), {
    meses: D.meses, alto: 280, titulo: 'Líneas activas y población', fmt: nf(2), fmtEje: n0, leyenda: true,
    series: [{ n: 'Líneas', c: '--OTECEL', v: D.total.map(v => v / 1e6) }, { n: 'Población', c: '--TTUP', v: D.poblacion.map(v => v / 1e6) }],
    etiquetas: s => n1(s.v.at(-1)),
  });
  grafico($('g-ttup'), {
    meses: D.meses, alto: 280, titulo: 'Terminales de uso público', fmt: n1, fmtEje: n0,
    series: [{ n: 'TTUP', c: '--OTECEL', v: suma(...OPS.map(o => D.operadores[o].modalidad.TTUP)).map(v => v / 1e3) }], etiquetas: s => n1(s.v.at(-1)),
  });
  grafico($('g-dens'), {
    meses: D.meses, alto: 280, titulo: 'Líneas activas por cada 100 habitantes', fmt: n1, fmtEje: n0,
    series: [{ n: 'Densidad', c: '--OTECEL', v: dens }], ref: { v: 100, n: 'Referencia: 100, una línea por habitante' },
    etiquetas: s => n1(s.v.at(-1)),
  });
  grafico($('g-ihh'), {
    meses: D.meses, alto: 280, titulo: 'Índice Herfindahl-Hirschman', fmt: n0,
    series: [{ n: 'IHH', c: '--OTECEL', v: ihh }], etiquetas: s => n0(s.v.at(-1)),
  });
}

// ---------- Internet ----------

const CLASES = [[0, 25e3, 'Menos de 25 mil', 18], [25e3, 75e3, '25 a 75 mil', 36], [75e3, 150e3, '75 a 150 mil', 56], [150e3, 5e5, '150 a 500 mil', 78], [5e5, Infinity, 'Más de 500 mil', 100]];
const tono = p => `color-mix(in oklab, var(--OTECEL) ${p}%, var(--bg))`;
// ARCOTEL escribe los cantones sin tildes
const ACENTOS = Object.fromEntries(('Enríquez Girón Nabón Oña Pucará Echeandía Bolívar Montúfar Tulcán Biblián Déleg Alausí Cumandá Maná Pujilí Saquisilí Marcabelí Quinindé Cristóbal '
  + 'Durán Samborondón Lucía Simón Urcuquí Espíndola Gonzanamá Macará Jaramijó Junín Paján López Limón Sucúa Mejía Sucumbíos Píllaro Cóndor Tsáchilas Ríos Manabí Galápagos')
  .split(' ').map(w => [w.normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace('Ona', 'Oña'), w]));
const titulo = s => s.toLowerCase().replace(/(^|[\s(.])(\p{L})/gu, (_, a, b) => a + b.toUpperCase()).replace(/ (De|Del|La|Las|Los|El|En|Y)(?= )/g, x => x.toLowerCase()).replace(/\p{L}+/gu, w => ACENTOS[w] || w);
const esc = s => s.replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const nomProv = p => titulo(p[1]);

const barrasH = (filas, total) => {
  const max = Math.max(...filas.map(f => f[1]));
  return filas.map(([n, v]) => `<span>${esc(n)}</span><div class="${n.startsWith('Otros') ? 'otros' : ''}"><div style="width:calc((100% - 125px) * ${v / max})"></div>${n0(v)} (${pct(v / total * 100)})</div>`).join('');
};

function internet(I, mapa) {
  const T = I.trimestres, n = T.length - 1, cuando = mesL(T[n]);
  const p100 = s => cociente(s, I.poblacion);
  const v = (I.fijo[n] / I.fijo[n - 4] - 1) * 100;
  $('int-lead').textContent = `En ${cuando} había ${n1(I.movil[n] / 1e6)} millones de cuentas de internet móvil y ${n1(I.fijo[n] / 1e6)} millones de internet fijo, `
    + `${n1(I.fijo[n] / I.poblacion[n] * 100)} cuentas fijas por cada 100 habitantes. El internet fijo ${v < 0 ? 'bajó' : 'creció'} ${pct(Math.abs(v))} en un año.`;

  const mm = s => s.map(x => x == null ? null : x / 1e6);
  grafico($('g-int'), {
    meses: T, alto: 280, titulo: 'Cuentas de internet fijo y móvil', fmt: nf(2), fmtEje: n0, leyenda: true,
    series: [{ n: 'Móvil', c: '--PREPAGO', v: mm(I.movil) }, { n: 'Fijo', c: '--OTECEL', v: mm(I.fijo) }], etiquetas: s => n1(s.v.at(-1)),
  });
  grafico($('g-fijo'), {
    meses: T, alto: 280, titulo: 'Internet fijo por cada 100 habitantes', fmt: n1, fmtEje: n0, leyenda: true,
    series: [{ n: 'Fijo', c: '--OTECEL', v: p100(I.fijo) }, { n: 'Banda ancha', c: '--CNT', v: p100(I.banda_ancha) }], etiquetas: s => n1(s.v.at(-1)),
  });

  const total = I.fijo[n], dato = Object.fromEntries(I.provincias.map(p => [p[0], p]));
  const caja = $('mapa'), sel = $('f-prov');
  $('mapa-titulo').textContent = `Cuentas de internet fijo por provincia, ${cuando}`;
  caja.innerHTML = `<svg viewBox="${mapa.viewBox}" role="img" aria-label="Mapa de cuentas de internet fijo por provincia. Los mismos datos están en la tabla.">`
    + Object.entries(mapa.provincias).map(([k, d]) => `<path d="${d}" data-k="${k}" style="fill:${tono(CLASES.find(c => dato[k][2] < c[1])[3])}"/>`).join('')
    + `</svg><ul class="leyenda">${CLASES.map(c => `<li style="--c:${tono(c[3])}">${c[2]}</li>`).join('')}</ul><div class="tip" hidden></div>`;
  const orden = I.provincias.slice().sort((a, b) => b[2] - a[2]);
  const tabla = document.createElement('details');
  tabla.innerHTML = `<summary>Ver datos en tabla</summary><div class="tabla" tabindex="0" role="region" aria-label="Tabla por provincia"><table><thead><tr><th>Provincia</th><th>Cuentas</th><th>% del país</th></tr></thead><tbody>${orden.map(p => `<tr><td>${esc(nomProv(p))}</td><td>${n0(p[2])}</td><td>${pct(p[2] / total * 100)}</td></tr>`).join('')}</tbody></table></div>`;
  caja.append(tabla);

  sel.innerHTML = '<option value="">Todo el país</option>' + I.provincias.map(p => `<option value="${esc(p[0])}">${esc(nomProv(p))}</option>`).join('');
  const elige = k => {
    sel.value = k;
    caja.querySelectorAll('path').forEach(p => { p.classList.toggle('sel', p.dataset.k === k); if (p.dataset.k === k) p.parentNode.append(p); });
    let c = I.cantones.filter(x => !k || x[0] === k || (k === 'ZONAS DE ESTUDIO' && x[0].startsWith('ZONAS'))).sort((a, b) => b[2] - a[2]);
    const t = c.reduce((s, x) => s + x[2], 0), hay = c.length;
    c = c.slice(0, 12).map(x => [titulo(x[1]), x[2]]);
    $('cant-titulo').textContent = (k ? `${nomProv(dato[k])}: ` : '') + (hay > 12 ? `12 cantones con más cuentas, de ${hay}` : 'cuentas por cantón') + (k ? ' (% de la provincia)' : ' (% del país)');
    $('g-cant').innerHTML = barrasH(c, t);
  };
  sel.addEventListener('change', () => elige(sel.value));
  const tip = caja.querySelector('.tip'), svg = caja.querySelector('svg');
  svg.addEventListener('click', e => { const k = e.target.dataset?.k; elige(k && k !== sel.value ? k : ''); });
  svg.addEventListener('pointermove', e => {
    const k = e.target.dataset?.k;
    tip.hidden = !k;
    if (!k) return;
    tip.innerHTML = `<b>${esc(nomProv(dato[k]))}</b><span>${n0(dato[k][2])} cuentas</span><span>${pct(dato[k][2] / total * 100)} del país</span>`;
    const r = caja.getBoundingClientRect(), x = e.clientX - r.left;
    tip.style.left = Math.max(0, Math.min(r.width - tip.offsetWidth, x + 14)) + 'px';
    tip.style.top = e.clientY - r.top + 16 + 'px';
  });
  svg.addEventListener('pointerleave', () => { tip.hidden = true; });
  elige('');

  $('prov-titulo').textContent = `Cuentas de internet fijo por proveedor, ${cuando}`;
  $('prov-sub').textContent = `Los 10 mayores de ${n0(I.n_proveedores)} proveedores con cuentas reportadas. Entre paréntesis, la participación`;
  $('g-prov').innerHTML = barrasH(I.proveedores, total);
}

const lee = url => fetch(url, { cache: 'no-cache' }).then(r => { if (!r.ok) throw new Error(`${url}: HTTP ${r.status}`); return r.json(); });

Promise.all([lee('output/internet.json'), lee('mapa_ecuador.json')]).then(x => internet(...x)).catch(e => {
  console.error(e);
  $('int-lead').textContent = 'No se pudieron cargar los datos de internet.';
});
lee('output/telefonia.json')
  .then(inicia)
  .catch(e => {
    console.error(e);
    $('lead').textContent = 'No se pudieron cargar los datos. Si abrió el archivo directamente, use un servidor local: python -m http.server 8080';
  });
