#!/usr/bin/env python3
"""FPL Intelligence v0.1 (Python 3.9+, sem dependências).
Uso: python fpl_intel.py  (depois abrir http://127.0.0.1:8000)"""
import json, math, os, random, sqlite3, sys, webbrowser, time, urllib.request
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

API = "https://fantasy.premierleague.com/api/"
DEMO = "--demo" in sys.argv
H = 5  # horizonte em jornadas
cache = {}

def get(path):
    if path in cache and time.time() - cache[path][0] < 600:
        return cache[path][1]
    req = urllib.request.Request(API + path, headers={"User-Agent": "Mozilla/5.0"})
    data = json.load(urllib.request.urlopen(req, timeout=30))
    cache[path] = (time.time(), data)
    return data

def num(x):
    return float(x or 0)

def model(boot, fixtures, first_gw):
    teams = {t["id"]: t for t in boot["teams"]}
    played = {t: sum(f["finished"] and t in (f["team_h"], f["team_a"]) for f in fixtures) for t in teams}
    gws = list(range(first_gw, min(first_gw + H, 39)))
    cal = {t: {g: [] for g in gws} for t in teams}
    for f in fixtures:
        if f["event"] in gws:
            cal[f["team_h"]][f["event"]].append((f["team_a"], f["team_h_difficulty"], True))
            cal[f["team_a"]][f["event"]].append((f["team_h"], f["team_a_difficulty"], False))
    xgc = {}
    for t in teams:
        gk = [p for p in boot["elements"] if p["team"] == t and p["element_type"] == 1]
        best = max(gk, key=lambda p: p["minutes"], default=None)
        n = played[t]  # encolhido para 1.35 golos com peso de 6 jogos
        xgc[t] = (num(best and best.get("expected_goals_conceded_per_90")) * n + 1.35 * 6) / (n + 6)
    players = {}
    for p in boot["elements"]:
        pos, m, n = p["element_type"], p["minutes"], max(played[p["team"]], 1)
        if pos > 4:
            continue
        ch = p.get("chance_of_playing_next_round")
        avail = ch / 100 if ch is not None else (1 if p["status"] == "a" else 0)
        share = min(m / (90 * n), 1)
        start = min(p.get("starts", 0) / n, 1)
        def rate(total, prior):  # per 90, com encolhimento (450 min)
            return (num(total) + prior * 5) / (m / 90 + 5)
        xg = rate(p.get("expected_goals"), [0, .04, .12, .35][pos - 1])
        xa = rate(p.get("expected_assists"), [0, .06, .12, .10][pos - 1])
        saves = rate(p.get("saves"), 3) if pos == 1 else 0
        bonus = rate(p.get("bonus"), .2)
        yellow = rate(p.get("yellow_cards"), .15)
        dc = num(p.get("defensive_contribution_per_90")) * min(m / 450, 1)
        thr = 10 if pos == 2 else 12
        pdc = 0 if pos == 1 else 1 - sum(math.exp(-dc) * dc**k / math.factorial(k) for k in range(thr))
        xp, var = {}, 0
        for i, g in enumerate(gws):
            # pressuposto: a disponibilidade recupera 20 p.p. por jornada (excepto saídas)
            a = avail if p["status"] == "u" else min(1, avail + .2 * i)
            p60, pany = a * min(1, .7 * start + .3 * share), a * min(1, share * 1.3)
            pany = max(p60, pany)
            total = 0
            for opp, diff, home in cal[p["team"]][g]:
                att = (1 + (3 - diff) * .15) * (1.08 if home else .93)
                lam = xgc[p["team"]] * (1 - (3 - diff) * .15) * (.9 if home else 1.1)
                cs, gp, cp = math.exp(-lam), [10, 6, 5, 4][pos - 1], [4, 4, 1, 0][pos - 1]
                mf = a * share
                total += (p60 + pany + mf * (xg * att * gp + xa * att * 3 + saves / 3 + bonus - yellow)
                          + p60 * (cs * cp + 2 * pdc - (lam / 2 if pos < 3 else 0)))
                if i == 0:
                    var += mf * (xg * att * gp * gp + xa * att * 9) + p60 * cs * (1 - cs) * cp * cp + 4 * pany * (1 - p60) + 1
            xp[g] = round(max(total, 0), 2)
        players[p["id"]] = dict(id=p["id"], name=p["web_name"], pos=pos, team=p["team"], club=teams[p["team"]]["short_name"],
            price=p["now_cost"] / 10, own=num(p["selected_by_percent"]), form=num(p["form"]), xgi=round((xg + xa), 2),
            xp=xp, next=xp[gws[0]], total=round(sum(xp.values()), 1), sd=round(math.sqrt(var), 1),
            start=round(100 * avail * start), conf="alta" if m > 900 and avail == 1 else "média" if m > 360 and avail >= .75 else "baixa",
            news=p.get("news", ""), news_at=(p.get("news_added") or "")[:16].replace("T", " "), minutes=m)
    for pos in range(1, 5):
        pool = sorted(q["total"] for q in players.values() if q["pos"] == pos)
        for q in players.values():
            if q["pos"] == pos:
                q["rating"] = round(100 * sum(v < q["total"] for v in pool) / max(len(pool) - 1, 1))
    ticker = [dict(club=teams[t]["short_name"], avg=sum(d for g in gws for _, d, _ in cal[t][g]) / max(1, sum(len(cal[t][g]) for g in gws)),
        gws=[[[teams[o]["short_name"] + (" (C)" if h else " (F)"), d] for o, d, h in cal[t][g]] for g in gws]) for t in teams]
    return players, gws, sorted(ticker, key=lambda r: r["avg"])

def lineup(squad, g):
    by = {k: sorted([p for p in squad if p["pos"] == k], key=lambda p: -p["xp"][g]) for k in range(1, 5)}
    best = None
    for d in range(3, 6):
        for m in range(2, 6):
            f = 10 - d - m
            if 1 <= f <= 3:
                xi = by[1][:1] + by[2][:d] + by[3][:m] + by[4][:f]
                s = sum(p["xp"][g] for p in xi)
                if len(xi) == 11 and (not best or s > best[0]):
                    best = (s, xi)
    xi = best[1]
    cap = sorted(xi, key=lambda p: -p["xp"][g])
    bench = sorted([p for p in squad if p not in xi], key=lambda p: (p["pos"] != 1, -p["xp"][g]))
    return best[0] + cap[0]["xp"][g], xi, bench, cap[0], cap[1]

def transfers(squad, players, gws, bank):
    value = lambda s: sum(lineup(s, g)[0] + .1 * sum(p["xp"][g] for p in lineup(s, g)[2]) for g in gws)
    base, ids, out = value(squad), {p["id"] for p in squad}, []
    pools = {k: sorted([p for p in players.values() if p["pos"] == k and p["id"] not in ids], key=lambda p: -p["total"]) for k in range(1, 5)}
    for old in squad:
        rest = [p for p in squad if p is not old]
        ok = [p for p in pools[old["pos"]] if p["price"] <= old["price"] + bank + 1e-9 and sum(r["team"] == p["team"] for r in rest) < 3]
        for new in ok[:12]:
            out.append(dict(out=old, inn=new, gain=round(value(rest + [new]) - base, 1), diff=round(new["price"] - old["price"], 1)))
    best, used = [], set()
    for t in sorted(out, key=lambda t: -t["gain"]):
        if t["gain"] > 0 and t["inn"]["id"] not in used and t["out"]["id"] not in used:
            best.append(t)
            used |= {t["inn"]["id"], t["out"]["id"]}
    return best[:3]

def free_transfers(hist):
    ft, chips = 1, {c["event"]: c["name"] for c in hist["chips"]}
    for row in hist["current"][1:]:
        if chips.get(row["event"]) not in ("wildcard", "freehit"):
            ft = min(5, max(ft - row["event_transfers"], 0) + 1)
    return ft

def retro(players, gw, events):
    db = sqlite3.connect("fpl_demo.db" if DEMO else "fpl_history.db")
    db.execute("create table if not exists pred(gw int, id int, xp real, at text, primary key(gw,id))")
    ev = next(e for e in events if e["id"] == gw)
    if datetime.fromisoformat(ev["deadline_time"].replace("Z", "+00:00")) > datetime.now(timezone.utc):
        db.executemany("insert or replace into pred values(?,?,?,?)", [(gw, p["id"], p["next"], datetime.now().isoformat()) for p in players.values()])
    db.commit()
    rows = []
    for e in events:
        if not (e["finished"] and e.get("data_checked")):
            continue
        pred = dict(db.execute("select id,xp from pred where gw=?", (e["id"],)))
        if pred:
            real = {x["id"]: x["stats"]["total_points"] for x in get(f"event/{e['id']}/live/")["elements"]}
            err = [pred[i] - real[i] for i in pred if i in real and (pred[i] > 1 or real[i] > 0)]
            if err:
                rows.append(dict(gw=e["id"], n=len(err), mae=round(sum(map(abs, err)) / len(err), 2), rmse=round(math.sqrt(sum(x * x for x in err) / len(err)), 2)))
    db.close()
    return rows

def demo():
    random.seed(7)
    teams = [dict(id=i, short_name=f"D{i:02}") for i in range(1, 21)]
    els = []
    for i in range(1, 401):
        t, k = (i - 1) // 20 + 1, (i - 1) % 20
        pos = 1 if k < 2 else 2 if k < 9 else 3 if k < 16 else 4
        m = random.randint(0, 1500)
        els.append(dict(id=i, web_name=f"Demo {i}", team=t, element_type=pos, status="a", minutes=m, starts=m // 85, now_cost=random.randint(40, 90),
            selected_by_percent=random.random() * 40, form=random.random() * 8, expected_goals=m / 90 * random.random() * [0, .1, .3, .6][pos - 1],
            expected_assists=m / 90 * random.random() * .25, expected_goals_conceded_per_90=random.uniform(.8, 2)))
    fx = []
    for g in range(1, 39):
        ids = random.sample(range(1, 21), 20)
        fx += [dict(event=g, finished=g < 18, team_h=a, team_a=b, team_h_difficulty=random.randint(2, 4), team_a_difficulty=random.randint(2, 5)) for a, b in zip(ids[::2], ids[1::2])]
    ev = [dict(id=g, finished=g < 18, data_checked=False, is_current=g == 17, is_next=g == 18, deadline_time="2099-01-01T00:00:00Z") for g in range(1, 39)]
    squad = [1, 21] + [43, 63, 83, 103, 123] + [150, 170, 190, 210, 230] + [257, 277, 297]
    return dict(teams=teams, elements=els, events=ev), fx, squad

def analyse(team_id, ft_override=None):
    if DEMO:
        boot, fx, ids = demo()
    else:
        boot, fx = get("bootstrap-static/"), get("fixtures/")
    nxt = next((e["id"] for e in boot["events"] if e["is_next"]), None)
    if not nxt:
        raise ValueError("Não há próxima Gameweek.")
    players, gws, ticker = model(boot, fx, nxt)
    if DEMO:
        info, bank, ft, chips = dict(name="Equipa de demonstração"), 1.0, 1, []
    else:
        e, hist = get(f"entry/{team_id}/"), get(f"entry/{team_id}/history/")
        cur = e["current_event"]
        if not cur:
            raise ValueError("Esta equipa ainda não tem jornadas disputadas.")
        picks = get(f"entry/{team_id}/event/{cur}/picks/")
        if picks.get("active_chip") == "freehit":
            picks = get(f"entry/{team_id}/event/{cur - 1}/picks/")
        ids = [x["element"] for x in picks["picks"]]
        bank, ft, chips = picks["entry_history"]["bank"] / 10, free_transfers(hist), hist["chips"]
        info = dict(name=e["name"], points=e["summary_overall_points"], rank=e["summary_overall_rank"])
    ft = ft_override if ft_override is not None else ft
    squad = [players[i] for i in ids]
    _, xi, bench, cap, vice = lineup(squad, nxt)
    moves = transfers(squad, players, gws, bank)
    avg = lambda a: round(sum(a) / max(len(a), 1))
    top = max(p["next"] for p in players.values()) or 1
    cats = {"Onze inicial": avg([p["rating"] for p in xi]), "Banco": avg([p["rating"] for p in bench]),
        "Ataque": avg([p["rating"] for p in xi if p["pos"] > 2]), "Defesa": avg([p["rating"] for p in xi if p["pos"] < 3]),
        "Titularidade": avg([p["start"] for p in xi]), "Calendário": avg([100 * (5 - next(r["avg"] for r in ticker if r["club"] == p["club"])) / 3 for p in xi]),
        "Capitão": round(100 * cap["next"] / top), "Diferenciação": round(100 - min(100, sum(p["own"] for p in xi) / 11 * 2))}
    weights = [.3, .08, .12, .1, .15, .12, .1, .03]
    rating = round(sum(min(v, 100) * w for v, w in zip(cats.values(), weights)))
    need = 1 if ft >= 4 else 2 if ft else 6
    act = bool(moves) and moves[0]["gain"] >= need
    if act:
        m = moves[0]
        advice = f"Vender {m['out']['name']} e comprar {m['inn']['name']}: +{m['gain']} pts esperados em {len(gws)} jornadas" + (f" (+{m['gain'] - 4:.1f} depois do hit de -4)." if not ft else " face a não fazer nada.")
    else:
        advice = f"Guardar a transferência: nenhuma troca atinge o mínimo de {need} pts de ganho em {len(gws)} jornadas."
    half = [c["name"] for c in chips if (c["event"] <= 19) == (nxt <= 19)]
    weeks = {g: lineup(squad, g) for g in gws if nxt > 19 or g <= 19}
    chip = [f"Disponíveis nesta metade: {', '.join(c for c in ['wildcard', 'freehit', 'bboost', '3xc'] if c not in half) or 'nenhum'}.",
        "Bench Boost: melhor jornada no horizonte é a GW%d (banco %.1f xP)." % max(((g, sum(p["xp"][g] for p in w[2])) for g, w in weeks.items()), key=lambda x: x[1]),
        "Triple Captain: melhor é a GW%d (capitão %.1f xP)." % max(((g, w[3]["xp"][g]) for g, w in weeks.items()), key=lambda x: x[1])]
    if nxt <= 19:
        chip.append("O 1.º conjunto de chips expira no prazo da GW19 (2 jan. 2027, 13:30 GMT). Não os deixes perder.")
    ev = next(e for e in boot["events"] if e["id"] == nxt)
    market = [p for p in players.values() if p["id"] not in ids and p["start"] >= 60]
    return dict(demo=DEMO, info=info, gw=nxt, gws=gws, deadline=ev["deadline_time"], updated=datetime.now().strftime("%d/%m/%Y %H:%M"),
        bank=bank, ft=ft, rating=rating, cats=cats, xi=xi, bench=bench, cap=cap, vice=vice, moves=moves, advice=advice, chips=chip,
        diffs=sorted([p for p in market if p["own"] < 10], key=lambda p: -p["total"])[:8], top=sorted(market, key=lambda p: -p["total"])[:8],
        ticker=ticker, retro=retro(players, nxt, boot["events"]))

PAGE = r"""<!doctype html><html lang="pt-PT"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>FPL Intelligence</title>
<style>body{margin:0;background:#22002a;color:#f5effa;font:15px/1.5 "Trebuchet MS",sans-serif}main{max-width:1000px;margin:auto;padding:16px}
h1,h2{line-height:1.1}h2{margin-top:36px;border-bottom:3px solid #963cff;padding-bottom:6px}.s{overflow-x:auto}table{border-collapse:collapse;width:100%}
td,th{padding:6px 8px;border-bottom:1px solid #ffffff22;text-align:left;white-space:nowrap}b.x{color:#00ff87}input,button{font:inherit;padding:8px;border-radius:4px;border:0}
button{background:#00ff87;color:#22002a;font-weight:bold}.big{font-size:64px;color:#00ff87;font-weight:bold}meter{width:120px}
.d1,.d2{background:#017a45}.d3{background:#55505c}.d4{background:#b01657}.d5{background:#70002f}.w{background:#ffd23f;color:#222;padding:8px}</style>
<main><h1>FPL Intelligence</h1><input id="id" inputmode="numeric" placeholder="ID da equipa"> <input id="ft" size="12" placeholder="FT (opcional)"> <button onclick="go()">Analisar equipa</button><div id="o"></div></main>
<script>
const $=i=>document.getElementById(i),e=s=>String(s??'').replace(/[&<>"]/g,c=>'&#'+c.charCodeAt()+';'),P=['','GR','DEF','MED','AVA'];
const tab=(h,r)=>'<div class="s"><table><tr>'+h.map(x=>'<th>'+x).join('')+r.map(c=>'<tr>'+c.map(x=>'<td>'+x).join('')).join('')+'</table></div>';
const squad=(l,d)=>tab(['Jogador','Pos','Rating','GW (±)','5 GW','Titular','Forma','xGI/90','£','Posse','Confiança'],l.map(p=>[e(p.name)+' <small>'+p.club+'</small>'+(p.id==d.cap.id?' (C)':p.id==d.vice.id?' (V)':''),P[p.pos],p.rating,'<b class="x">'+p.next+'</b> ±'+p.sd,p.total,p.start+'%',p.form,p.xgi,p.price,p.own.toFixed(1)+'%',p.conf]));
async function go(){localStorage.setItem('fplid',$('id').value);$('o').textContent='A analisar…';const r=await fetch('/api?id='+encodeURIComponent($('id').value)+'&ft='+encodeURIComponent($('ft').value)),d=await r.json();
if(d.error){$('o').textContent=d.error;return}
const all=[...d.xi,...d.bench],news=all.filter(p=>p.news);
$('o').innerHTML=(d.demo?'<p class="w">DEMONSTRAÇÃO: jogadores, equipas e números são fictícios.</p>':'')+
`<h2>Relatório GW${d.gw}: ${e(d.info.name)}</h2><p>Prazo: ${new Date(d.deadline).toLocaleString('pt-PT')}. Banco £${d.bank}m, ${d.ft} transferência(s) (estimativa). Pontos ${d.info.points??'–'}, ranking ${d.info.rank??'–'}.<br><small>Fonte: API oficial FPL, lida em ${d.updated}. Ratings e xP são previsões deste modelo.</small></p>
<span class="big">${d.rating}</span>/100`+tab(['Categoria','Nota',''],Object.entries(d.cats).map(([k,v])=>[k,v,`<meter max="100" value="${v}"></meter>`]))+
`<h2>O que eu faria</h2><p><b class="x">${e(d.advice)}</b><br>Capitão: ${e(d.cap.name)} (${d.cap.next} xP). Vice: ${e(d.vice.name)} (${d.vice.next} xP).</p>
<h2>Onze recomendado</h2>`+squad(d.xi,d)+'<h2>Banco, por ordem</h2>'+squad(d.bench,d)+
'<h2>Três melhores transferências</h2>'+tab(['Sai','Entra','Dif. £','Ganho 5 GW','Titular','Confiança','Risco'],d.moves.map(m=>[e(m.out.name),e(m.inn.name),m.diff,'<b class="x">+'+m.gain+'</b>',m.inn.start+'%',m.inn.conf,e(m.inn.news||'Sem alerta oficial')]))+
'<small>Usa preços actuais; o teu preço de venda real pode ser inferior.</small>'+
'<h2>Lesões e disponibilidade</h2>'+(news.length?tab(['Jogador','Informação oficial FPL','Publicada (UTC)'],news.map(p=>[e(p.name),e(p.news),e(p.news_at)])):'<p>Sem alertas oficiais no plantel.</p>')+
'<h2>Chips</h2>'+d.chips.map(c=>'<p>'+e(c)).join('')+
'<h2>Melhores alvos</h2>'+squad(d.top,d)+'<h2>Diferenciais (menos de 10% de posse)</h2>'+squad(d.diffs,d)+
'<h2>Calendário</h2>'+tab(['Clube',...d.gws.map(g=>'GW'+g)],d.ticker.map(t=>[t.club,...t.gws.map(w=>w.length?w.map(f=>`<span class="d${f[1]}">&nbsp;${f[0]}&nbsp;</span>`).join(' '):'Blank')]))+
'<h2>Precisão do modelo</h2>'+(d.retro.length?tab(['GW','Jogadores','MAE','RMSE'],d.retro.map(x=>[x.gw,x.n,x.mae,x.rmse])):'<p>Ainda sem jornadas avaliadas. As previsões desta jornada ficam guardadas antes do prazo.</p>')}
$('id').value=localStorage.getItem('fplid')||'';if($('id').value)go();
</script></html>"""

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url, code, kind = urlparse(self.path), 200, "application/json"
        if url.path == "/":
            body, kind = PAGE, "text/html"
        elif url.path == "/api":
            q = parse_qs(url.query)
            try:
                tid = q.get("id", [""])[0].strip()
                if not DEMO and not tid.isdigit():
                    raise ValueError("Introduz o ID numérico (está no URL da página Points no site da FPL).")
                ft = q.get("ft", [""])[0]
                body = json.dumps(analyse(tid, max(0, min(5, int(ft))) if ft else None))
            except Exception as ex:
                code, body = 400, json.dumps({"error": f"Não foi possível analisar: {ex}"})
        else:
            code, body = 404, "{}"
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.end_headers()
        self.wfile.write(body.encode())

if __name__ == "__main__":
    web = "PORT" in os.environ  # definido pelo alojamento
    port = int(os.environ.get("PORT", 8000))
    server = ThreadingHTTPServer(("0.0.0.0" if web else "127.0.0.1", port), Handler)
    print(f"FPL Intelligence na porta {port}" + (" (DEMONSTRAÇÃO)" if DEMO else ""))
    if not web:
        webbrowser.open(f"http://127.0.0.1:{port}")
    server.serve_forever()
