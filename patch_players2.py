"""UNIQ Stats v2: player compare (same position), schedule-adjusted EPA columns, career table."""
import sys

JS = r"""
let CAREERS = null;
async function useCareers(){ if (!CAREERS) { const r = await fetch('players/careers.json'); CAREERS = await r.json(); } return CAREERS; }
const KPI_LABELS = {QB: ['Att', 'Pass yds', 'TD', 'INT', 'EPA/play', 'Adj. EPA/play'], RB: ['Carries', 'Rush yds', 'Rush TD', 'Rec yds', 'EPA/rush', 'Adj. EPA/play'],
  WR: ['Catches', 'Rec yds', 'Rec TD', 'Yds/catch', 'EPA/play', 'Adj. EPA/play'], DL: ['Tackles', 'TFL', 'Sacks', 'QB hurries', 'Pass def.', 'INT'], K: ['FG made', 'FG att', 'Long', 'XP made', 'Points', 'XP att']};
KPI_LABELS.TE = KPI_LABELS.WR; KPI_LABELS.LB = KPI_LABELS.DL; KPI_LABELS.DB = KPI_LABELS.DL;
const kfmt = (lbl, v) => v == null ? '–' : (/EPA/.test(lbl) ? f3(v) : (/Yds\/catch|TFL|Sacks/.test(lbl) ? f1(v) : i0(v)));
async function careerTable(p){
  const el = document.getElementById('career'); if (!el) return;
  let c; try { c = await useCareers(); } catch(e) { el.textContent = ''; return; }
  const rows = c[p.id]; if (!rows) { el.innerHTML = '<p class="dim">Only one season of FBS data so far (2020–2026).</p>'; return; }
  const lab = KPI_LABELS[p.g];
  el.innerHTML = `<div class="scroll"><table><thead><tr><th>Season</th><th>Team</th>${lab.map(l => `<th>${l}</th>`).join('')}</tr></thead><tbody>
    ${rows.map(r => { const y = r[0]; const href = '#' + (y === CUR ? 'p-' + p.id : 'y' + y + '-p-' + p.id); const kl = KPI_LABELS[r[3]] || lab;
      return `<tr${y === SEASON ? ' style="font-weight:700"' : ''}><td><a href="${href}">${y}</a></td><td style="text-align:left">${esc(r[1])}</td>${r.slice(4).map((v, i) => `<td>${kfmt(kl[i], v)}</td>`).join('')}</tr>`; }).join('')}
  </tbody></table></div>`;
}
async function comparePlayers(a, b){
  let ps; try { ps = await usePlayers(SEASON); } catch(e) { $('#main').innerHTML = '<p>Player data could not load.</p>'; return; }
  const A = ps.find(x => x.id === a), B2 = ps.find(x => x.id === b);
  const g = (A || B2 || {}).g || pState.g; const G2 = GROUPS[g];
  const pool = ps.filter(x => x.g === g);
  const sortCol = G2.cols.find(c => c[0] === G2.sort);
  const opts = pool.slice().sort((x, y) => (qualifies(y, SEASON) - qualifies(x, SEASON)) || ((sortCol[2](y) ?? -1e9) - (sortCol[2](x) ?? -1e9)));
  const label = x => `${x.name} (${x.team})`;
  const byLabel = {}; opts.forEach(x => byLabel[label(x)] = x.id);
  const peers = pool.filter(x => qualifies(x, SEASON));
  const pctOf = (col, v) => { if (v == null) return null; const vals = peers.map(col[2]).filter(x => x != null); if (!vals.length) return null; const better = vals.filter(x => col[4] ? x > v : x < v).length; return Math.round(100 * (1 - better / vals.length)); };
  const head = (P, side) => { if (!P) return `<div class="cmphead"><div class="dim">Pick a ${esc(G2.name.replace(/s$/, ''))}</div></div>`; const t = BY[P.team], c = okColor(t?.color);
    return `<div class="cmphead" style="border-top:6px solid ${c}"><a href="#${H('p-' + P.id)}"><b>${esc(P.name)}</b></a><div class="tc">${esc(P.pos)} · ${esc(P.team)}${t ? ' · UNIQ No. ' + t.powerRk : ''}</div></div>`; };
  const both = A && B2;
  const sameName = both && A.id === B2.id;
  hero(`<div class="hero"><div><h1>${both ? esc(A.name) + ' vs ' + esc(B2.name) : 'Compare ' + esc(G2.name)}</h1><p>${SEASON} season. Same-position comparison: each stat shows both players' values and where they rank among ${peers.length} qualified ${esc(G2.name)}.</p></div>${figs(both ? [[String(G2.cols.filter(c => { const va = c[2](A), vb = c[2](B2); return va != null && vb != null && (c[4] ? va > vb : va < vb); }).length), esc(A.name.split(' ').slice(-1)[0]) + ' leads'], [String(G2.cols.filter(c => { const va = c[2](A), vb = c[2](B2); return va != null && vb != null && (c[4] ? vb > va : vb < va); }).length), esc(B2.name.split(' ').slice(-1)[0]) + ' leads'], [String(G2.cols.length), 'stats compared']] : [[String(peers.length), 'qualified'], [String(SEASON), 'season'], [g, 'position']])}</div>`);
  $('#main').innerHTML = `<section class="panel"><h2>Pick two ${esc(G2.name)}</h2>
    <div class="cmp"><label>Player 1<input id="ca" list="plist" value="${A ? esc(label(A)) : ''}" placeholder="Type a name" class="pin"></label><span class="dim" style="padding-bottom:10px">vs</span><label>Player 2<input id="cb" list="plist" value="${B2 ? esc(label(B2)) : ''}" placeholder="Type a name" class="pin"></label></div>
    <datalist id="plist">${opts.map(x => `<option value="${esc(label(x))}"></option>`).join('')}</datalist>
    <div class="seg" role="group" aria-label="Position">${Object.keys(GROUPS).map(k => `<button data-cg="${k}" class="${k === g ? 'on' : ''}">${k}</button>`).join('')}</div></section>
  ${both && !sameName ? `<section class="panel" style="margin-top:22px"><div class="cmpgrid">${head(A)}<div></div>${head(B2)}</div>
    ${G2.cols.map(c => { const va = c[2](A), vb = c[2](B2); const aw = va != null && vb != null && (c[4] ? va > vb : va < vb), bw = va != null && vb != null && (c[4] ? vb > va : vb < va);
      const pa = pctOf(c, va), pb = pctOf(c, vb);
      return `<div class="cmprow"><div class="cv l ${aw ? 'win' : ''}"><span class="num">${c[3](va)}</span><span class="mb"><i style="width:${pa ?? 0}%;margin-left:auto"></i></span></div><div class="cl">${c[1]}</div><div class="cv ${bw ? 'win' : ''}"><span class="mb"><i style="width:${pb ?? 0}%"></i></span><span class="num">${c[3](vb)}</span></div></div>`; }).join('')}
    <p class="note">Bars show each player's percentile among qualified ${esc(G2.name)}; the better value is bold. Adj. EPA/play corrects for the defenses each player faced.</p></section>` : ''}`;
  const go = () => { const ia = byLabel[$('#ca').value] || (A && A.id) || '', ib = byLabel[$('#cb').value] || (B2 && B2.id) || ''; location.hash = H('pc-' + ia + '-' + ib); };
  $('#ca').onchange = go; $('#cb').onchange = go;
  document.querySelectorAll('[data-cg]').forEach(bt => bt.onclick = () => { pState.g = bt.dataset.cg; location.hash = H('pc--'); });
}
"""

CSS = """.cmpgrid,.cmprow{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,7.5em) minmax(0,1fr);gap:8px;align-items:center}
.cmphead{padding:10px 4px 6px}
.cmpgrid .cmphead:last-child{text-align:right}
.cmprow{padding:8px 0;border-bottom:1px solid var(--line);font-size:15px}
.cmprow .cl{text-align:center;font-size:12px;color:var(--mut);font-weight:600}
.cmprow .cv{display:flex;align-items:center;gap:8px}
.cmprow .cv.l{flex-direction:row}
.cmprow .cv.win .num{font-weight:800;font-family:Outfit,sans-serif;font-size:17px}
.cmprow .mb{flex:1;height:8px;border-radius:4px;background:var(--line);overflow:hidden;display:flex}
.cmprow .mb i{display:block;height:100%;background:var(--or)}
.cmprow .cv:not(.win) .mb i{background:color-mix(in srgb,var(--mut) 55%,transparent)}
.pin{width:100%;height:44px;border-radius:10px;border:1px solid var(--line);padding:0 10px;font-size:16px;background:var(--bg);color:var(--ink)}
@media(max-width:860px)"""

def patch(path):
    s = open(path).read()
    R = []
    R.append(('@media(max-width:860px)', CSS))
    R.append(('let confSel = null;', JS + '\nlet confSel = null;'))
    # adjusted EPA columns
    R.append(("['epa', 'EPA/play', p => val(p, 'epa', 'all'), f3, 1], ['yds', 'Pass yds'", "['epa', 'EPA/play', p => val(p, 'epa', 'all'), f3, 1], ['adj', 'Adj. EPA/play', p => val(p, 'epa', 'adj'), f3, 1], ['yds', 'Pass yds'"))
    R.append(("['repa', 'EPA/rush', p => val(p, 'epa', 'rush'), f3, 1],", "['repa', 'EPA/rush', p => val(p, 'epa', 'rush'), f3, 1], ['adj', 'Adj. EPA/play', p => val(p, 'epa', 'adj'), f3, 1],"))
    R.append(("['epa', 'EPA/play', p => val(p, 'epa', 'all'), f3, 1], ['yds', 'Rec yds'", "['epa', 'EPA/play', p => val(p, 'epa', 'all'), f3, 1], ['adj', 'Adj. EPA/play', p => val(p, 'epa', 'adj'), f3, 1], ['yds', 'Rec yds'"))
    # compare button in players controls
    R.append(('''<input id="pq" type="search" placeholder="Filter by player or team"''', '''<a class="more" style="display:inline-flex;align-items:center;text-decoration:none;margin-top:0" href="#${H('pc--')}">Compare players</a>
    <input id="pq" type="search" placeholder="Filter by player or team"'''))
    R.append(("Raw stats, not adjusted for opponent yet.</p>`;", "Adj. EPA/play subtracts the average effect of the defenses each player faced (pass defenses for passing plays, run defenses for runs). Other stats are raw.</p>`;"))
    # player page: compare link + career section
    R.append(('''<p class="note"><a href="#${H(slug(p.team))}">${esc(p.team)} team page</a> · <a href="#${H('players')}">All ${g.name}</a></p></section></div>`;''',
              '''<p class="note"><a href="#${H('pc-' + p.id + '-')}"><b>Compare with another ${esc(g.name.replace(/s$/, ''))}</b></a> · <a href="#${H(slug(p.team))}">${esc(p.team)} team page</a> · <a href="#${H('players')}">All ${g.name}</a></p></section></div>
  <section class="panel" style="margin-top:26px"><h2>Career, 2020–2026</h2><div id="career" class="dim">Loading…</div></section>`;
  careerTable(p);'''))
    # route
    R.append(("else if (/^p-\\d+$/.test(h)) player(h.slice(2));", "else if (/^p-\\d+$/.test(h)) player(h.slice(2)); else if (/^pc-\\d*-\\d*$/.test(h)) { const m2 = h.split('-'); comparePlayers(m2[1], m2[2]); }"))
    # keep player/compare views when switching seasons (ids are stable across seasons)
    for a, b in R:
        assert a in s, (path, a[:90])
        s = s.replace(a, b, 1)
    open(path, 'w').write(s)
    print('patched', path)

for p in sys.argv[1:]:
    patch(p)
