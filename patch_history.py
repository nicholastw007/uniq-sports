"""Add UNIQ History (season picker) and a Conferences view to a UNIQ page template."""
import re, sys

def patch(path):
    s = open(path).read()
    R = []
    # header: conferences nav link + season picker
    R.append(('<a href="#method" data-v="method">Method</a>', '<a href="#conferences" data-v="conferences">Conferences</a><a href="#method" data-v="method">Method</a>'))
    R.append(('<div class="search">', '<select id="season" aria-label="Season" class="seasonsel"></select><div class="search">'))
    R.append(('@media(max-width:860px)', '''.seasonsel{height:42px;border-radius:999px;border:1px solid color-mix(in srgb,var(--skyink) 30%,transparent);background:color-mix(in srgb,var(--bg) 85%,transparent);color:var(--ink);padding:0 12px;font-weight:600;font-size:15px}
.cbar{display:grid;grid-template-columns:minmax(0,10em) minmax(0,1fr) 3.4em;gap:10px;align-items:center;padding:7px 4px;border-bottom:1px solid var(--line);cursor:pointer;background:none;border-left:0;border-right:0;border-top:0;width:100%;text-align:left;font:inherit;color:inherit}
.cbar.on{background:var(--soft)}
.cbar .track{position:relative;height:14px}
.cbar .track .z{position:absolute;top:-4px;bottom:-4px;border-left:1px solid var(--line)}
.cbar .track i{position:absolute;top:1px;height:12px;border-radius:3px}
.crown{display:inline-block;font-size:11px;font-weight:700;background:var(--or);color:#10223a;border-radius:5px;padding:1px 6px;margin-left:6px;vertical-align:2px}
@media(max-width:860px)'''))
    # season state + hash helpers, placed after BY declaration
    R.append(("let T = [], BY = {}, state = {sort:'power', adj:true, conf:'All', n:25};",
              """let T = [], BY = {}, state = {sort:'power', adj:true, conf:'All', n:25};
const SEASONS = Object.keys(M.seasons || {[M.season]: {}}).map(Number).sort((a, b) => b - a);
const CUR = M.season; let SEASON = CUR; const STORE = {};
const SM = () => (M.seasons || {})[SEASON] || {};
const H = x => SEASON === CUR ? x : (x === 'rankings' ? 'y' + SEASON : 'y' + SEASON + '-' + x);
async function useSeason(y){
  if (!STORE[y]) {
    const r = await fetch(y === CUR ? 'teams.json' : 'seasons/' + y + '.json');
    STORE[y] = await r.json();
  }
  SEASON = y; T = STORE[y]; BY = {}; T.forEach(t => BY[t.team] = t);
  const sel = document.getElementById('season'); if (sel) sel.value = String(y);
}"""))
    # links: route through H()
    s = re.sub(r'href="#\$\{slug\(([^)]*)\)\}"', r'href="#${H(slug(\1))}"', s)
    # rankings hero for past seasons
    R.append(("  const top = T.find(t => t.powerRk === 1), res1 = T.find(t => t.resumeRk === 1);\n  hero(`",
              """  const top = T.find(t => t.powerRk === 1), res1 = T.find(t => t.resumeRk === 1);
  if (SEASON !== CUR) { const nch = Object.keys(SM().champs || {}).length; hero(`<div class="hero"><div><h1>${esc(top.team)} finished No. 1 in the ${SEASON} UNIQ Power Rating</h1><p>Final ratings after Week ${SM().throughWeek || ''}, rebuilt with today's model. ${esc(res1.team)} (${res1.w}-${res1.l}) had the best résumé.</p></div>${figs([[sgn(top.power), esc(top.team) + ', No. 1 power'], [`${res1.w}-${res1.l}`, esc(res1.team) + ', best résumé'], [String(nch), 'conference champions']])}</div>`); } else
  hero(`"""))
    R.append(("""<span class="num hm" title="10th–90th percentile ${t.proj.lo}–${t.proj.hi}">${t.proj.med}</span></a>`;""",
              """<span class="num hm" ${t.proj ? `title="10th–90th percentile ${t.proj.lo}–${t.proj.hi}"` : ''}>${t.proj ? t.proj.med : (t.champ ? '★' : '–')}</span></a>`;"""))
    R.append(("""<span class="num hm">Rés.</span><span class="num hm">Proj.</span></div>""",
              """<span class="num hm">Rés.</span><span class="num hm">${SEASON === CUR ? 'Proj.' : 'Champ'}</span></div>"""))
    # team page: past-season figures, champion badge, sections that only exist for the current season
    R.append(("""<div class="sub">${esc(t.mascot || '')} · ${esc(t.conf)} · ${t.w}-${t.l}</div>""",
              """<div class="sub">${esc(t.mascot || '')} · ${esc(t.conf)} · ${t.w}-${t.l}${SEASON !== CUR ? ' · ' + SEASON : ''}${t.champ ? '<span class="crown">' + esc(t.conf) + ' champion</span>' : ''}</div>"""))
    R.append(("""[ord(t.proj.med), `Projected (${t.proj.lo}–${t.proj.hi})`]""",
              """(t.proj ? [ord(t.proj.med), `Projected (${t.proj.lo}–${t.proj.hi})`] : [`${t.confW ?? 0}-${t.confL ?? 0}`, 'Conference record'])"""))
    R.append(("const s = t.season, pre = (M.prior2026 || {})[t.team] ?? t.prior2025, delta = t.power - pre;",
              "const s = t.season, pre = (SEASON === CUR ? (M.prior2026 || {})[t.team] : null) ?? t.prior2025, delta = t.power - pre;"))
    R.append(("Started 2026 from a preseason rating of", "Started ${SEASON} from a preseason rating of"))
    R.append(("  const next = UP.filter(g => g.home === t.team || g.away === t.team);",
              "  const next = SEASON === CUR ? UP.filter(g => g.home === t.team || g.away === t.team) : [];"))
    R.append(("""  <section class="panel" style="margin-top:26px"><h2>Season stats</h2>""",
              """  ${s ? `<section class="panel" style="margin-top:26px"><h2>Season stats</h2>"""))
    i = s.index('<section class="panel" style="margin-top:26px"><h2>Season stats</h2>')
    j = s.index('</section>', i) + len('</section>')
    seg = s[i:j]
    s = s[:i] + seg + "` : ''}" + s[j:]
    # conferences view
    R.append(("async function route(){", r"""let confSel = null;
function conferences(){
  const groups = {};
  T.forEach(t => { if (t.conf && t.conf !== 'FBS Independents') (groups[t.conf] = groups[t.conf] || []).push(t); });
  const confs = Object.entries(groups).map(([c, ts]) => ({c, ts, avg: ts.reduce((a, t) => a + t.power, 0) / ts.length, best: [...ts].sort((a, b) => b.power - a.power)[0]})).sort((a, b) => b.avg - a.avg);
  if (!confSel || !groups[confSel]) confSel = confs[0].c;
  const champs = SM().champs || {};
  const top = confs[0];
  hero(`<div class="hero"><div><h1>The ${esc(top.c)} is the strongest conference${SEASON !== CUR ? ' of ' + SEASON : ''}</h1><p>Average UNIQ Power ${sgn(top.avg)} across ${top.ts.length} teams. Tap a conference to see its standings.</p></div>${figs([[String(confs.length), 'FBS conferences'], [sgn(top.avg), esc(top.c) + ' average'], [sgn(confs[confs.length - 1].avg), esc(confs[confs.length - 1].c)]])}</div>`);
  const mx = Math.max(...confs.map(x => Math.abs(x.avg)), 10);
  const sel = groups[confSel].slice().sort((a, b) => ((b.confW - b.confL) - (a.confW - a.confL)) || (b.power - a.power));
  const tg = SEASON === CUR ? UP.filter(g => /Championship/.test(g.notes || '') && (BY[g.home]?.conf === confSel || BY[g.away]?.conf === confSel)) : [];
  $('#main').innerHTML = `<div class="grid2" style="margin-top:0"><section class="panel"><h2>Conference strength</h2><p class="legend">Average UNIQ Power of each conference's teams. 0 = average FBS team.</p>
    ${confs.map(x => { const w = Math.abs(x.avg) / mx * 50, l = x.avg >= 0 ? 50 : 50 - w; return `<button class="cbar ${x.c === confSel ? 'on' : ''}" data-c="${esc(x.c)}"><span class="tn">${esc(x.c)}</span><span class="track"><i class="z" style="left:50%"></i><i style="left:${l}%;width:${w}%;background:${x.c === confSel ? 'var(--or)' : 'var(--off)'}"></i></span><span class="num pv">${sgn(x.avg)}</span></button>`; }).join('')}</section>
  <section class="panel"><h2>${esc(confSel)} standings</h2>
    ${champs[confSel] ? `<p>Champion: <a href="#${H(slug(champs[confSel]))}"><b>${esc(champs[confSel])}</b></a></p>` : ''}
    ${tg.map(g => `<p>Title game: <b>${esc(g.away)}</b> vs <b>${esc(g.home)}</b>. UNIQ: ${esc(g.spread >= 0 ? g.home : g.away)} ${Math.round(Math.max(g.homeWin, 1 - g.homeWin) * 100)}% to win.</p>`).join('')}
    <div class="scroll"><table><thead><tr><th>Team</th><th>Conf</th><th>Overall</th><th>UNIQ</th><th>Rank</th><th>Résumé</th></tr></thead><tbody>
    ${sel.map(t => `<tr><td><a href="#${H(slug(t.team))}">${esc(t.team)}</a>${champs[confSel] === t.team ? ' <span class="crown">champ</span>' : ''}</td><td>${t.confW ?? 0}-${t.confL ?? 0}</td><td>${t.w}-${t.l}</td><td>${sgn(t.power)}</td><td>${t.powerRk}</td><td>${t.resumeRk}</td></tr>`).join('')}
    </tbody></table></div><p class="note">Conference record excludes the title game. Ties are broken here by UNIQ Power, not by official tiebreakers.</p></section></div>`;
  document.querySelectorAll('.cbar').forEach(b => b.onclick = () => { confSel = b.dataset.c; conferences(); });
}

async function route(){"""))
    # routing with seasons
    old = s[s.index('function route(){'):s.index('const q = $(\'#q\')')]
    new = """async function route(){
  let h = location.hash.slice(1) || 'rankings', y = CUR;
  const m = h.match(/^y(20\\d\\d)(?:-(.*))?$/);
  if (m && SEASONS.includes(+m[1])) { y = +m[1]; h = m[2] || 'rankings'; }
  if (['matchups'].includes(h)) y = CUR;
  if (y !== SEASON || !T.length) { try { await useSeason(y); } catch(e) { $('#main').innerHTML = '<p>That season could not load. Refresh to try again.</p>'; return; } }
  document.querySelectorAll('#nav a').forEach(a => { a.classList.toggle('on', a.dataset.v === h); const v = a.dataset.v; a.setAttribute('href', '#' + (['matchups', 'method', 'feedback'].includes(v) ? v : H(v))); });
  document.querySelector('.logo').setAttribute('href', '#' + H('rankings'));
  if (h === 'matchups') matchups(); else if (h === 'method') method(); else if (h === 'feedback' && typeof feedback === 'function') feedback(); else if (h === 'conferences') conferences();
  else { const t = T.find(x => slug(x.team) === h); if (t) team(t); else rankings(); }
  window.scrollTo(0, 0);
}

"""
    s = s.replace(old, new)
    # season select + boot
    old_boot = s[s.index("fetch('teams.json')"):s.index("\n}\n</script>")]
    new_boot = """{
  const sel = document.getElementById('season');
  sel.innerHTML = SEASONS.map(y => `<option value="${y}">${y}</option>`).join('');
  sel.value = String(CUR);
  sel.onchange = () => {
    const y = +sel.value; const cur = location.hash.slice(1).replace(/^y20\\d\\d-?/, '') || 'rankings';
    const keep = ['rankings', 'conferences'].includes(cur) || /^[a-z0-9-]+$/.test(cur) ? cur : 'rankings';
    const target = ['matchups', 'method', 'feedback'].includes(keep) ? 'rankings' : keep;
    location.hash = y === CUR ? target : (target === 'rankings' ? 'y' + y : 'y' + y + '-' + target);
  };
  route().then(() => window.addEventListener('hashchange', route));
}"""
    s = s.replace(old_boot, new_boot)
    for a, b in R:
        assert a in s, (path, a[:70])
        s = s.replace(a, b, 1)
    open(path, 'w').write(s)
    print('patched', path)

for p in sys.argv[1:]:
    patch(p)
