"""Add UNIQ Stats (player leaderboards, player pages, team leaders) and poll ranks to a UNIQ page template."""
import sys

JS = r"""
const PSTORE = {};
async function usePlayers(y){
  if (!PSTORE[y]) { const r = await fetch('players/' + y + '.json'); PSTORE[y] = await r.json(); }
  return PSTORE[y];
}
const G = k => (s, a, b) => (s[a] || {})[b];
const pct3 = v => v == null ? '–' : (v * 100).toFixed(1) + '%';
const f1 = v => v == null ? '–' : (+v).toFixed(1);
const f2 = v => v == null ? '–' : (+v).toFixed(2);
const f3 = v => v == null ? '–' : (+v).toFixed(3);
const i0 = v => v == null ? '–' : String(Math.round(v));
const sg1 = v => v == null ? '–' : sgn(+v);
const val = (p, a, b) => ((p.s || {})[a] || {})[b];
const GROUPS = {
  QB: {name: 'quarterbacks', q: ['pass', 'ATT', 120], sort: 'epaT', cols: [
    ['epaT', 'EPA added', p => val(p, 'epa', 'allT'), sg1, 1], ['epa', 'EPA/play', p => val(p, 'epa', 'all'), f3, 1], ['yds', 'Pass yds', p => val(p, 'pass', 'YDS'), i0, 1],
    ['td', 'TD', p => val(p, 'pass', 'TD'), i0, 1], ['int', 'INT', p => val(p, 'pass', 'INT'), i0, 0], ['pct', 'Comp %', p => val(p, 'pass', 'PCT'), pct3, 1],
    ['ypa', 'Yds/att', p => val(p, 'pass', 'YPA'), f1, 1], ['ryds', 'Rush yds', p => val(p, 'rush', 'YDS'), i0, 1]]},
  RB: {name: 'running backs', q: ['rush', 'CAR', 70], sort: 'epaT', cols: [
    ['epaT', 'EPA added', p => val(p, 'epa', 'allT'), sg1, 1], ['repa', 'EPA/rush', p => val(p, 'epa', 'rush'), f3, 1], ['yds', 'Rush yds', p => val(p, 'rush', 'YDS'), i0, 1],
    ['ypc', 'Yds/carry', p => val(p, 'rush', 'YPC'), f1, 1], ['td', 'Rush TD', p => val(p, 'rush', 'TD'), i0, 1], ['car', 'Carries', p => val(p, 'rush', 'CAR'), i0, 1],
    ['rec', 'Rec yds', p => val(p, 'rec', 'YDS'), i0, 1], ['use', 'Usage', p => val(p, 'use', 'overall'), pct3, 1]]},
  WR: {name: 'wide receivers', q: ['rec', 'REC', 20], sort: 'epaT', cols: [
    ['epaT', 'EPA added', p => val(p, 'epa', 'allT'), sg1, 1], ['epa', 'EPA/play', p => val(p, 'epa', 'all'), f3, 1], ['yds', 'Rec yds', p => val(p, 'rec', 'YDS'), i0, 1],
    ['rec', 'Catches', p => val(p, 'rec', 'REC'), i0, 1], ['ypr', 'Yds/catch', p => val(p, 'rec', 'YPR'), f1, 1], ['td', 'Rec TD', p => val(p, 'rec', 'TD'), i0, 1],
    ['use', 'Usage', p => val(p, 'use', 'pass'), pct3, 1]]},
  TE: {name: 'tight ends', q: ['rec', 'REC', 15], sort: 'epaT', cols: null},
  DL: {name: 'defensive linemen', q: ['def', 'TOT', 15], sort: 'tfl', cols: [
    ['tfl', 'TFL', p => val(p, 'def', 'TFL'), f1, 1], ['sacks', 'Sacks', p => val(p, 'def', 'SACKS'), f1, 1], ['hur', 'QB hurries', p => val(p, 'def', 'QB HUR'), i0, 1],
    ['tot', 'Tackles', p => val(p, 'def', 'TOT'), i0, 1], ['pd', 'Pass def.', p => val(p, 'def', 'PD'), i0, 1]]},
  LB: {name: 'linebackers', q: ['def', 'TOT', 30], sort: 'tot', cols: [
    ['tot', 'Tackles', p => val(p, 'def', 'TOT'), i0, 1], ['solo', 'Solo', p => val(p, 'def', 'SOLO'), i0, 1], ['tfl', 'TFL', p => val(p, 'def', 'TFL'), f1, 1],
    ['sacks', 'Sacks', p => val(p, 'def', 'SACKS'), f1, 1], ['pd', 'Pass def.', p => val(p, 'def', 'PD'), i0, 1], ['int', 'INT', p => val(p, 'int', 'INT'), i0, 1]]},
  DB: {name: 'defensive backs', q: ['def', 'TOT', 25], sort: 'pd', cols: [
    ['pd', 'Pass def.', p => val(p, 'def', 'PD'), i0, 1], ['int', 'INT', p => val(p, 'int', 'INT'), i0, 1], ['tot', 'Tackles', p => val(p, 'def', 'TOT'), i0, 1],
    ['tfl', 'TFL', p => val(p, 'def', 'TFL'), f1, 1], ['iyds', 'INT yds', p => val(p, 'int', 'YDS'), i0, 1]]},
  K: {name: 'kickers', q: ['kick', 'FGA', 8], sort: 'fgm', cols: [
    ['fgm', 'FG made', p => val(p, 'kick', 'FGM'), i0, 1], ['fga', 'FG att', p => val(p, 'kick', 'FGA'), i0, 1], ['fgp', 'FG %', p => { const m = val(p, 'kick', 'FGM'), a = val(p, 'kick', 'FGA'); return a ? m / a : null; }, pct3, 1],
    ['long', 'Long', p => val(p, 'kick', 'LONG'), i0, 1], ['pts', 'Points', p => val(p, 'kick', 'PTS'), i0, 1]]}
};
GROUPS.TE.cols = GROUPS.WR.cols;
const qualifies = (p, y) => { const g = GROUPS[p.g]; const q = g.q; return (val(p, q[0], q[1]) || 0) >= q[2] * (y === 2020 ? 0.6 : 1); };
let pState = {g: 'QB', sort: null, q: '', n: 50};
function ranked(ps, g, colKey){
  const col = GROUPS[g].cols.find(c => c[0] === colKey);
  const pool = ps.filter(p => p.g === g && qualifies(p, SEASON) && col[2](p) != null);
  pool.sort((a, b) => col[4] ? col[2](b) - col[2](a) : col[2](a) - col[2](b));
  return pool;
}
async function players(){
  $('#main').innerHTML = '<p class="dim">Loading players…</p>';
  let ps; try { ps = await usePlayers(SEASON); } catch(e) { $('#main').innerHTML = '<p>Player data could not load. Refresh to try again.</p>'; return; }
  const g = GROUPS[pState.g]; const sortKey = pState.sort && g.cols.some(c => c[0] === pState.sort) ? pState.sort : g.sort;
  const col = g.cols.find(c => c[0] === sortKey);
  let list = ranked(ps, pState.g, sortKey);
  const lead = list[0];
  hero(`<div class="hero"><div><h1>${lead ? esc(lead.name) + ' leads FBS ' + g.name + ' in ' + col[1].toLowerCase() : 'No qualified ' + g.name}</h1><p>${SEASON} season${SEASON === CUR ? ' through Week ' + M.throughWeek : ''}. Qualified: at least ${Math.round(g.q[2] * (SEASON === 2020 ? 0.6 : 1))} ${({ATT: 'pass attempts', CAR: 'carries', REC: 'catches', TOT: 'tackles', FGA: 'field-goal tries'})[g.q[1]]}. Tap a column to re-sort.</p></div>${figs([[lead ? col[3](col[2](lead)) : '–', lead ? esc(lead.team) : ''], [String(list.length), 'qualified ' + g.name], [String(SEASON), 'season']])}</div>`);
  const qq = pState.q.trim().toLowerCase();
  const rows = (qq ? list.filter(p => p.name.toLowerCase().includes(qq) || p.team.toLowerCase().includes(qq)) : list);
  const shown = rows.slice(0, pState.n);
  $('#main').innerHTML = `<div class="controls"><div class="seg" role="group" aria-label="Position">${Object.keys(GROUPS).map(k => `<button data-g="${k}" class="${k === pState.g ? 'on' : ''}">${k}</button>`).join('')}</div>
    <input id="pq" type="search" placeholder="Filter by player or team" value="${esc(pState.q)}" style="height:42px;border-radius:10px;border:1px solid var(--line);padding:0 12px;font-size:16px;background:var(--bg);color:var(--ink);flex:1 1 200px;max-width:320px"></div>
  <div class="scroll"><table class="ptab"><thead><tr><th>#</th><th>Player</th>${g.cols.map(c => `<th><button class="sortb ${c[0] === sortKey ? 'on' : ''}" data-s="${c[0]}">${c[1]}</button></th>`).join('')}</tr></thead><tbody>
  ${shown.map(p => `<tr><td>${list.indexOf(p) + 1}</td><td><a href="#${H('p-' + p.id)}"><b>${esc(p.name)}</b></a><div class="tc">${esc(p.team)}</div></td>${g.cols.map(c => `<td class="${c[0] === sortKey ? 'pv' : ''}">${c[3](c[2](p))}</td>`).join('')}</tr>`).join('')}
  </tbody></table></div>
  ${rows.length > pState.n ? `<button class="more" id="pmore">Show all ${rows.length}</button>` : ''}
  <p class="note">EPA added = total expected points added on the player's plays (garbage time removed); EPA/play is the per-play average. Usage = share of the team's plays (receivers: passing plays) that went to the player. Raw stats, not adjusted for opponent yet.</p>`;
  document.querySelectorAll('[data-g]').forEach(b => b.onclick = () => { pState = {g: b.dataset.g, sort: null, q: pState.q, n: 50}; players(); });
  document.querySelectorAll('.sortb').forEach(b => b.onclick = () => { pState.sort = b.dataset.s; pState.n = 50; players(); });
  const pq = $('#pq'); pq.oninput = () => { pState.q = pq.value; pState.n = 50; clearTimeout(pq._t); pq._t = setTimeout(() => { players().then(() => { const el = $('#pq'); el.focus(); el.setSelectionRange(el.value.length, el.value.length); }); }, 250); };
  const pm = $('#pmore'); if (pm) pm.onclick = () => { pState.n = 9999; players(); };
}
async function player(id){
  let ps; try { ps = await usePlayers(SEASON); } catch(e) { $('#main').innerHTML = '<p>Player data could not load.</p>'; return; }
  const p = ps.find(x => x.id === id);
  if (!p) { hero(''); $('#main').innerHTML = `<p>No ${SEASON} stats for this player. Try another season.</p>`; return; }
  const g = GROUPS[p.g], t = BY[p.team], c = okColor(t?.color), bg = lum(c) > .6 ? '#10223a' : c;
  const peers = ps.filter(x => x.g === p.g && qualifies(x, SEASON));
  const q = qualifies(p, SEASON);
  const pr = g.cols.map(col => { const v = col[2](p); if (v == null) return null;
    const pool = peers.map(col[2]).filter(x => x != null); if (!pool.length) return null;
    const better = pool.filter(x => col[4] ? x > v : x < v).length; const pct = Math.round(100 * (1 - better / pool.length));
    return {col, v, rank: better + 1, n: pool.length, pct: Math.max(0, Math.min(100, pct))}; }).filter(Boolean);
  const big = pr.slice(0, 4);
  hero(`<div class="thead" style="background:${bg};margin:0 calc(-1 * max(4vw,16px));padding-left:max(4vw,16px);padding-right:max(4vw,16px)"><div class="disp tn2">${esc(p.name)}</div><div class="sub">${esc(p.pos)} · <a href="#${H(slug(p.team))}" style="color:inherit">${esc(p.team)}</a> · ${SEASON}</div>
    <div class="big3">${big.map(b => `<div class="fig1"><div class="n">${b.col[3](b.v)}</div><div class="l">${b.col[1]}${q ? ', ' + ord(b.rank) + ' of ' + b.n : ''}</div></div>`).join('')}</div></div>`);
  $('#main').innerHTML = `<div class="grid2" style="margin-top:0"><section class="panel"><h2>Compared with FBS ${g.name}</h2>
    <p class="legend">Percentile among ${peers.length} qualified ${g.name}${q ? '' : ' (this player is below the qualifying minimum, so treat these as rough)'}. Further right is better.</p>
    ${pr.map(b => `<div class="prow"><span>${b.col[1]}</span><span class="pbar2"><i style="width:${b.pct}%"></i></span><span class="num">${b.col[3](b.v)}</span></div>`).join('')}</section>
    <section class="panel"><h2>Season line</h2><div class="scroll"><table><tbody>
    ${[['pass', 'Passing', ['COMPLETIONS', 'ATT', 'YDS', 'TD', 'INT', 'YPA']], ['rush', 'Rushing', ['CAR', 'YDS', 'YPC', 'TD', 'LONG']], ['rec', 'Receiving', ['REC', 'YDS', 'YPR', 'TD', 'LONG']], ['def', 'Defense', ['TOT', 'SOLO', 'TFL', 'SACKS', 'QB HUR', 'PD', 'TD']], ['int', 'Interceptions', ['INT', 'YDS', 'TD']], ['kick', 'Kicking', ['FGM', 'FGA', 'LONG', 'XPM', 'XPA', 'PTS']]]
      .filter(([k]) => p.s[k]).map(([k, label, keys]) => `<tr><td><b>${label}</b></td><td style="text-align:left;white-space:normal">${keys.filter(x => p.s[k][x] != null).map(x => `${esc(x)} ${esc(p.s[k][x])}`).join(' · ')}</td></tr>`).join('')}
    ${p.s.epa ? `<tr><td><b>EPA</b></td><td style="text-align:left;white-space:normal">${p.s.epa.allN || 0} plays · ${sg1(p.s.epa.allT)} total · ${f3(p.s.epa.all)} per play${p.s.epa.pass != null ? ' · pass ' + f3(p.s.epa.pass) : ''}${p.s.epa.rush != null ? ' · rush ' + f3(p.s.epa.rush) : ''}</td></tr>` : ''}
    ${p.s.use ? `<tr><td><b>Usage</b></td><td style="text-align:left;white-space:normal">${pct3(p.s.use.overall)} of team plays${p.s.use.pass != null ? ' · ' + pct3(p.s.use.pass) + ' of passes' : ''}${p.s.use.rush != null ? ' · ' + pct3(p.s.use.rush) + ' of runs' : ''}</td></tr>` : ''}
    </tbody></table></div><p class="note"><a href="#${H(slug(p.team))}">${esc(p.team)} team page</a> · <a href="#${H('players')}">All ${g.name}</a></p></section></div>`;
}
async function teamLeaders(team){
  const el = document.getElementById('leaders'); if (!el) return;
  let ps; try { ps = await usePlayers(SEASON); } catch(e) { el.textContent = 'Player data could not load.'; return; }
  const mine = ps.filter(p => p.team === team);
  const top = (f, n) => mine.filter(p => f(p) != null && f(p) > 0).sort((a, b) => f(b) - f(a)).slice(0, n);
  const blocks = [['Passing', top(p => val(p, 'pass', 'YDS'), 1), p => `${i0(val(p, 'pass', 'YDS'))} yds, ${i0(val(p, 'pass', 'TD'))} TD, ${i0(val(p, 'pass', 'INT'))} INT`],
    ['Rushing', top(p => val(p, 'rush', 'YDS'), 2), p => `${i0(val(p, 'rush', 'YDS'))} yds, ${f1(val(p, 'rush', 'YPC'))} per carry`],
    ['Receiving', top(p => val(p, 'rec', 'YDS'), 3), p => `${i0(val(p, 'rec', 'REC'))} catches, ${i0(val(p, 'rec', 'YDS'))} yds`],
    ['Tackles', top(p => val(p, 'def', 'TOT'), 3), p => `${i0(val(p, 'def', 'TOT'))} tackles, ${f1(val(p, 'def', 'TFL'))} TFL`],
    ['Sacks', top(p => val(p, 'def', 'SACKS'), 2), p => `${f1(val(p, 'def', 'SACKS'))} sacks`]];
  el.innerHTML = `<div class="stats">${blocks.filter(b => b[1].length).map(([label, list, txt]) => `<div class="st"><div class="l" style="font-weight:600;color:var(--ink)">${label}</div>${list.map(p => `<div style="margin-top:6px"><a href="#${H('p-' + p.id)}"><b>${esc(p.name)}</b></a> <span class="dim">${esc(p.pos)}</span><div class="l">${txt(p)}</div></div>`).join('')}</div>`).join('')}</div>`;
}
"""

CSS = """.ptab th{padding:0 2px}
.sortb{border:0;background:none;font:inherit;font-size:12px;color:var(--mut);font-weight:600;cursor:pointer;padding:8px 4px;min-height:36px;white-space:nowrap}
.sortb.on{color:var(--ink);text-decoration:underline;text-underline-offset:3px}
.ptab td.pv{font-family:Outfit,sans-serif;font-weight:600}
.prow{display:grid;grid-template-columns:minmax(0,8em) minmax(0,1fr) 4.5em;gap:10px;align-items:center;padding:7px 0;border-bottom:1px solid var(--line);font-size:14px}
.pbar2{height:10px;border-radius:5px;background:var(--line);overflow:hidden}
.pbar2 i{display:block;height:100%;background:var(--or)}
.rk{white-space:nowrap}
@media(max-width:860px)"""

def patch(path):
    s = open(path).read()
    R = []
    R.append(('<a href="#rankings" data-v="rankings">Rankings</a>', '<a href="#rankings" data-v="rankings">Rankings</a><a href="#players" data-v="players">Players</a>'))
    R.append(('@media(max-width:860px)', CSS))
    R.append(('let confSel = null;', JS + '\nlet confSel = null;'))
    # routes
    R.append(('''else if (h === 'conferences') conferences();''', r'''else if (h === 'conferences') conferences(); else if (h === 'players') players(); else if (/^p-\d+$/.test(h)) player(h.slice(2));'''))
    # poll ranks on rankings rows and team pages
    R.append(('''<div class="tc">${esc(t.conf)}</div></span></span>''', '''<div class="tc">${esc(t.conf)}${t.apRk ? ' · AP ' + t.apRk : ''}${t.cfpRk ? ' · CFP ' + t.cfpRk : ''}</div></span></span>'''))
    R.append(("""${t.champ ? '<span class="crown">' + esc(t.conf) + ' champion</span>' : ''}</div>""",
              """${t.champ ? '<span class="crown">' + esc(t.conf) + ' champion</span>' : ''}${t.apRk || t.cfpRk ? '<div class="rk" style="margin-top:4px;opacity:.95">' + [t.cfpRk ? 'CFP No. ' + t.cfpRk : '', t.apRk ? 'AP No. ' + t.apRk : '', t.coachesRk ? 'Coaches No. ' + t.coachesRk : ''].filter(Boolean).join(' · ') + ' · UNIQ No. ' + t.powerRk + '</div>' : ''}</div>"""))
    # team leaders section after the offense/defense grid
    R.append(("""  ${s ? `<section class="panel" style="margin-top:26px"><h2>Season stats</h2>""",
              """  <section class="panel" style="margin-top:26px"><h2>Team leaders</h2><div id="leaders" class="dim">Loading players…</div></section>
  ${s ? `<section class="panel" style="margin-top:26px"><h2>Season stats</h2>"""))
    R.append(("  histChart($('#hc'), t);", "  histChart($('#hc'), t);\n  teamLeaders(t.team);"))
    # search includes players of the season
    R.append(("""  const hits = T.filter(t => t.team.toLowerCase().includes(v) || (t.mascot || '').toLowerCase().includes(v) || String(t.abbr).toLowerCase() === v).slice(0, 6);
  sg.innerHTML = hits.length ? hits.map(t => `<a href="#${H(slug(t.team))}">${esc(t.team)} <span class="dim">· ${ord(t.powerRk)}</span></a>`).join('') : '<a>No team found</a>'; sg.hidden = false; };""",
              """  const hits = T.filter(t => t.team.toLowerCase().includes(v) || (t.mascot || '').toLowerCase().includes(v) || String(t.abbr).toLowerCase() === v).slice(0, 5);
  const pl = v.length >= 3 && PSTORE[SEASON] ? PSTORE[SEASON].filter(p => p.name.toLowerCase().includes(v)).slice(0, 5) : [];
  if (v.length >= 3 && !PSTORE[SEASON]) usePlayers(SEASON).then(() => q.oninput()).catch(() => {});
  sg.innerHTML = (hits.length || pl.length) ? hits.map(t => `<a href="#${H(slug(t.team))}">${esc(t.team)} <span class="dim">· ${ord(t.powerRk)}</span></a>`).join('') + pl.map(p => `<a href="#${H('p-' + p.id)}">${esc(p.name)} <span class="dim">· ${esc(p.pos)}, ${esc(p.team)}</span></a>`).join('') : '<a>No team or player found</a>'; sg.hidden = false; };"""))
    R.append(('placeholder="Find a team"', 'placeholder="Find a team or player"'))
    R.append(('aria-label="Find a team"', 'aria-label="Find a team or player"'))
    for a, b in R:
        assert a in s, (path, a[:80])
        s = s.replace(a, b, 1)
    # nav href handling: players is season-scoped (uses H) - already handled by generic H(v)
    open(path, 'w').write(s)
    print('patched', path)

for p in sys.argv[1:]:
    patch(p)
