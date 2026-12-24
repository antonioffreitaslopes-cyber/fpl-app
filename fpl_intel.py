#!/usr/bin/env python3
"""FPL Intelligence v0.1 (Python 3.9+, sem dependências).
Uso: python fpl_intel.py  (depois abrir http://127.0.0.1:8000)"""
import hmac, json, math, os, unicodedata, re, urllib.error, random, sqlite3, sys, webbrowser, time, urllib.request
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

def model(boot, fixtures, first_gw, live=()):
    last, rec = [g for g, _ in live], {}
    for _, els in live:
        for x in els:
            r = rec.setdefault(x["id"], [0, 0])
            r[0] += x["stats"]["minutes"]; r[1] += x["stats"].get("starts", 0)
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
        rn = sum(f["finished"] and f["event"] in last and p["team"] in (f["team_h"], f["team_a"]) for f in fixtures)
        if rn and p["id"] in rec:  # 65% minutos recentes
            share = .35 * share + .65 * min(rec[p["id"]][0] / (90 * rn), 1)
            start = .35 * start + .65 * min(rec[p["id"]][1] / rn, 1)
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
        sv = sum(math.exp(-saves) * saves**k / math.factorial(k) * (k // 3) for k in range(20))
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
                total += (p60 + pany + mf * (xg * att * gp + xa * att * 3 + sv + bonus - yellow)
                          + p60 * (cs * cp + 2 * pdc - (lam / 2 - (1 - math.exp(-2 * lam)) / 4 if pos < 3 else 0)))
                if i == 0:
                    var += mf * (xg * att * gp * gp + xa * att * 9) + p60 * cs * (1 - cs) * cp * cp + 4 * pany * (1 - p60) + 1
            xp[g] = round(max(total, 0), 2)
        players[p["id"]] = dict(id=p["id"], name=p["web_name"], pos=pos, team=p["team"], club=teams[p["team"]]["short_name"],
            price=p["now_cost"] / 10, own=num(p["selected_by_percent"]), form=num(p["form"]), xgi=round((xg + xa), 2),
            xp=xp, next=xp[gws[0]], total=round(sum(xp.values()), 1), sd=round(math.sqrt(var), 1),
            start=round(100 * avail * start), conf="alta" if m > 900 and avail == 1 else "média" if m > 360 and avail >= .75 else "baixa",
            news=p.get("news", ""), news_at=(p.get("news_added") or "")[:16].replace("T", " "), minutes=m)
    for pos in range(1, 5):  # 50 = titular mediano na posição; 95 = média dos 3 melhores
        same = [q for q in players.values() if q["pos"] == pos]
        regs = sorted(q["total"] for q in same if q["start"] >= 60) or [1]
        med, elite = max(regs[len(regs) // 2], .1), sum(regs[-3:]) / len(regs[-3:])
        for q in same:
            t = q["total"]
            q["rating"] = round(min(100, 50 * t / med if t <= med else 50 + 45 * (t - med) / max(elite - med, .1)))
    ticker = [dict(club=teams[t]["short_name"], avg=sum(d for g in gws for _, d, _ in cal[t][g]) / max(1, sum(len(cal[t][g]) for g in gws)) or 5,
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

def analyse(team_id, ft_override=None, swaps=()):
    if DEMO:
        boot, fx, ids = demo()
    else:
        boot, fx = get("bootstrap-static/"), get("fixtures/")
    nxt = next((e["id"] for e in boot["events"] if e["is_next"]), None)
    if not nxt:
        raise ValueError("Não há próxima Gameweek.")
    live = [] if DEMO else [(g, get(f"event/{g}/live/")["elements"]) for g in [e["id"] for e in boot["events"] if e["finished"]][-5:]]
    players, gws, ticker = model(boot, fx, nxt, live)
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
    done = []  # transferências que o utilizador comunicou ao chat
    for o, i in swaps:
        if o in ids and i in players and i not in ids:
            ids[ids.index(o)] = i
            bank, ft = round(bank + players[o]["price"] - players[i]["price"], 1), max(ft - 1, 0)
            done.append([o, i])
    squad = [players[i] for i in ids]
    _, xi, bench, cap, vice = lineup(squad, nxt)
    moves = transfers(squad, players, gws, bank)
    avg = lambda a: round(sum(a) / max(len(a), 1))
    top = max(p["next"] for p in players.values()) or 1
    cats = {"Onze inicial": avg([p["rating"] for p in xi]), "Banco": avg([p["rating"] for p in bench]),
        "Ataque": avg([p["rating"] for p in xi if p["pos"] > 2]), "Defesa": avg([p["rating"] for p in xi if p["pos"] < 3]),
        "Titularidade": avg([max(0, 2 * p["start"] - 100) for p in xi]), "Calendário": avg([max(0, min(100, 50 + 50 * (3 - next(r["avg"] for r in ticker if r["club"] == p["club"])))) for p in xi]),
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
    return dict(real={g: {x["id"]: x["stats"]["total_points"] for x in els} for g, els in live}, players=players, swaps=done, demo=DEMO, info=info, gw=nxt, gws=gws, deadline=ev["deadline_time"], updated=datetime.now().strftime("%d/%m/%Y %H:%M"),
        bank=bank, ft=ft, rating=rating, cats=cats, xi=xi, bench=bench, cap=cap, vice=vice, moves=moves, advice=advice, chips=chip,
        diffs=sorted([p for p in market if p["own"] < 10], key=lambda p: -p["total"])[:8], top=sorted(market, key=lambda p: -p["total"])[:8],
        ticker=ticker, retro=retro(players, nxt, boot["events"]))

def norm(t):
    return unicodedata.normalize("NFKD", t.lower().replace("ø", "o")).encode("ascii", "ignore").decode().lower().strip()

def find(name, pool):
    n = norm(name)
    hit = [p for p in pool if norm(p["name"]) == n] or [p for p in pool if n and n in norm(p["name"])]
    if len(hit) != 1:
        raise ValueError(f"'{name}': " + ("vários jogadores: " + ", ".join(f"{p['name']} ({p['club']})" for p in hit[:6]) if hit else "não encontrado"))
    return hit[0]

hits = []

def ai_key():
    return os.environ.get("OPENROUTER_API_KEY") or os.environ.get("GROQ_API_KEY")

def groq(body):  # OpenRouter se houver chave, senão Groq (mesmo formato)
    url = "https://api.groq.com/openai/v1/chat/completions"
    if os.environ.get("OPENROUTER_API_KEY"):
        url = "https://openrouter.ai/api/v1/chat/completions"
        body.update(model=os.environ.get("CHAT_MODEL", "openrouter/free"), max_tokens=2000)
        body.pop("max_completion_tokens", None); body.pop("reasoning_effort", None)
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Authorization": "Bearer " + ai_key(), "Content-Type": "application/json", "User-Agent": "fpl-intel"})
    try:
        return json.load(urllib.request.urlopen(req, timeout=90))["choices"][0]["message"]
    except urllib.error.HTTPError as ex:
        raise ValueError({401: "chave inválida.", 404: "sem modelo disponível, vê a privacidade no OpenRouter.", 413: "pedido demasiado grande.",
            429: "limite gratuito atingido, tenta mais tarde."}.get(ex.code, f"o serviço de IA respondeu {ex.code}."))
    except KeyError:
        raise ValueError("o modelo gratuito falhou, tenta de novo.")

def tool(name, desc, *args):
    return {"type": "function", "function": {"name": name, "description": desc, "parameters": {"type": "object", "properties": {a: {"type": "string"} for a in args}, "required": list(args)}}}

TOOLS = [tool("registar_transferencia", "Só para transferências que o utilizador confirma já ter feito na FPL; nunca para hipóteses.", "sai", "entra"),
    tool("pesquisar_noticias", "Pesquisa notícias actuais na web.", "pergunta")]

def brief(d):
    f = lambda p: f"{p['name']} {p['club']} {['', 'GR', 'DEF', 'MED', 'AVA'][p['pos']]} £{p['price']} xP {p['next']}/{p['total']} tit {p['start']}% posse {p['own']}" + (f" [{p['news'][:80]}]" if p["news"] else "")
    return "\n".join([f"GW{d['gw']} prazo {d['deadline']} banco {d['bank']} FT {d['ft']} rating {d['rating']} {d['info']}", "ONZE: " + "; ".join(map(f, d["xi"])),
        "BANCO: " + "; ".join(map(f, d["bench"])), f"Capitão {d['cap']['name']}, vice {d['vice']['name']}. {d['advice']}", "ALVOS: " + "; ".join(map(f, d["top"][:5])),
        "DIFERENCIAIS: " + "; ".join(map(f, d["diffs"][:4])), "CALENDÁRIO mais fácil: " + ", ".join(f"{t['club']} {t['avg']:.1f}" for t in d["ticker"][:6]), *d["chips"]])

def chat(q):
    if not ai_key():
        raise ValueError("Falta OPENROUTER_API_KEY no servidor. Usa o botão Copiar resumo.")
    hits[:] = [t for t in hits if time.time() - t < 600]
    if len(hits) >= 30:
        raise ValueError("Demasiados pedidos, espera uns minutos.")
    hits.append(time.time())
    secret = os.environ.get("APP_PASSWORD", "")
    if "PORT" in os.environ and not secret:
        raise ValueError("Define APP_PASSWORD no servidor.")
    if secret and not hmac.compare_digest(secret.encode(), str(q.get("password", "")).encode()):
        raise ValueError("Palavra-passe do chat incorrecta.")
    tid, ft = str(q.get("id", "")), int(q["ft"]) if q.get("ft") else None
    if not DEMO and not tid.isdigit():
        raise ValueError("Introduz primeiro o ID da equipa.")
    d, links = analyse(tid, ft, q.get("swaps", [])), []
    msgs = [{"role": "assistant" if m["role"] == "assistant" else "user", "content": str(m["content"])[:600]} for m in q["messages"][-6:]]
    for step in range(3):
        system = ("Analista FPL crítico e independente. Português de Portugal, curto. Usa só os dados abaixo (xP é de um modelo não validado) ou pesquisa; nunca inventes. Sem ferramenta de pesquisa, só conheces as notícias da FPL indicadas abaixo. "
            f"Hoje {datetime.now():%d/%m/%Y}.{' DADOS FICTÍCIOS.' if DEMO else ''}\n" + brief(d))
        r = groq({"model": os.environ.get("CHAT_MODEL", "openai/gpt-oss-120b"), "messages": [{"role": "system", "content": system}] + msgs,
            "tools": TOOLS[:1] if os.environ.get("OPENROUTER_API_KEY") else TOOLS, "tool_choice": "auto" if step < 2 else "none", "reasoning_effort": "low", "max_completion_tokens": 1200})
        calls = r.get("tool_calls")
        if not calls:
            break
        msgs.append({"role": "assistant", "content": r.get("content") or "", "tool_calls": calls})
        for c in calls:
            try:
                a = json.loads(c["function"]["arguments"])
                if c["function"]["name"] == "pesquisar_noticias":
                    out = groq({"model": "groq/compound-mini", "messages": [{"role": "user", "content": "Premier League, responde curto com data e URL das fontes: " + a["pergunta"][:300]}]})["content"][:2000]
                    links += [[u, u] for u in re.findall(r"https://[^\s)\]>】]+", out)]
                else:
                    old = find(a["sai"], d["xi"] + d["bench"])
                    new = find(a["entra"], [p for p in d["players"].values() if p["pos"] == old["pos"]])
                    d = analyse(tid, ft, d["swaps"] + [[old["id"], new["id"]]])
                    out = f"Registado: {old['name']} -> {new['name']}."
            except Exception as ex:
                out = f"Erro: {ex}"
            msgs.append({"role": "tool", "tool_call_id": c["id"], "content": out})
    return dict(reply=r.get("content") or "Sem resposta, tenta de novo.", swaps=d["swaps"], links=links[:5])

PAGE = r"""<!doctype html><html lang="pt-PT"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="manifest" href="/manifest.json"><title>FPL Intelligence</title>
<style>body{margin:0;background:#22002a;color:#f5effa;font:15px/1.5 "Trebuchet MS",sans-serif}main{max-width:1000px;margin:auto;padding:16px}
h1,h2{line-height:1.1}h2{margin-top:36px;border-bottom:3px solid #963cff;padding-bottom:6px}.s{overflow-x:auto}table{border-collapse:collapse;width:100%}
td,th{padding:6px 8px;border-bottom:1px solid #ffffff22;text-align:left;white-space:nowrap}b.x{color:#00ff87}input,button{font:inherit;padding:8px;border-radius:4px;border:0}
button{background:#00ff87;color:#22002a;font-weight:bold}.big{font-size:64px;color:#00ff87;font-weight:bold}meter{width:120px}
.d1,.d2{background:#017a45}.d3{background:#55505c}.d4{background:#b01657}.d5{background:#70002f}nav{position:sticky;top:0;background:#22002a;overflow-x:auto;white-space:nowrap}nav a{display:inline-block;color:#00ff87;padding:10px}input{max-width:100%}.w{background:#ffd23f;color:#222;padding:8px}</style>
<main><h1>FPL Intelligence</h1><nav id="n"></nav><input id="id" inputmode="numeric" placeholder="ID da equipa"> <input id="ft" size="12" placeholder="FT (opcional)"> <button onclick="go()">Analisar equipa</button><div id="o"></div><div id="cb" hidden><h2>Chat</h2><div id="c"></div><p><input id="q" placeholder="Ex.: vendi X e comprei Y" style="width:60%" onkeydown="if(event.key=='Enter')send()"> <button id="b" onclick="send()">Enviar</button></p><input id="pw" type="password" placeholder="Palavra-passe do chat"> <button onclick="reset()">Limpar chat e alterações</button></div></main>
<script>
const $=i=>document.getElementById(i),e=s=>String(s??'').replace(/[&<>"]/g,c=>'&#'+c.charCodeAt()+';'),P=['','GR','DEF','MED','AVA'];
const tab=(h,r)=>'<div class="s"><table><tr>'+h.map(x=>'<th>'+x).join('')+r.map(c=>'<tr>'+c.map(x=>'<td>'+x).join('')).join('')+'</table></div>';
const squad=(l,d)=>tab(['Jogador','Pos','Rating','GW (±)','5 GW','Titular','Forma','xGI/90','£','Posse','Confiança'],l.map(p=>[e(p.name)+' <small>'+p.club+'</small>'+(p.id==d.cap.id?' (C)':p.id==d.vice.id?' (V)':''),P[p.pos],p.rating,'<b class="x">'+p.next+'</b> ±'+p.sd,p.total,p.start+'%',p.form,p.xgi,p.price,p.own.toFixed(1)+'%',p.conf]));
let S=JSON.parse(localStorage.getItem('swaps')||'[]'),H=JSON.parse(localStorage.getItem('chat')||'[]');
function show(extra){$('c').innerHTML=H.map(m=>'<p style="white-space:pre-wrap"><b>'+(m.role=='user'?'Tu':'Analista')+':</b> '+e(m.content)+(m.links||[]).map(l=>'<br><a style="color:#00ff87" target="_blank" rel="noopener" href="'+e(l[0])+'">'+e(l[1])+'</a>').join('')).join('')+(extra?'<p>'+e(extra):'')}
function save(){localStorage.setItem('swaps',JSON.stringify(S));localStorage.setItem('chat',JSON.stringify(H.slice(-30)))}
function reset(){S=[];H=[];save();show();go()}
async function send(){const t=$('q').value.trim();if(!t||$('b').disabled)return;$('b').disabled=true;H.push({role:'user',content:t});show('A pensar…');
try{const d=await(await fetch('/chat',{method:'POST',body:JSON.stringify({id:$('id').value,ft:$('ft').value,password:$('pw').value,swaps:S,messages:H})})).json();
if(d.error)throw Error(d.error);const changed=JSON.stringify(S)!=JSON.stringify(d.swaps);S=d.swaps;H.push({role:'assistant',content:d.reply,links:d.links});$('q').value='';save();show();if(changed)go()}
catch(x){H.pop();show(x.message)}$('b').disabled=false}
let D;
function extras(d){D=d;const all=[...d.xi,...d.bench],k='hist'+$('id').value,h=JSON.parse(localStorage.getItem(k)||'{}');
if(new Date(d.deadline)>new Date())h[d.gw]={r:d.rating,p:Object.fromEntries(all.map(p=>[p.id,p.next]))};localStorage.setItem(k,JSON.stringify(h));
$('o').innerHTML+='<h2>Capitães</h2>'+tab(['Jogador','xP','±','Titular'],[...d.xi].sort((a,b)=>b.next-a.next).slice(0,3).map(p=>[e(p.name),p.next,p.sd,p.start+'%']))+
'<h2>Histórico</h2>'+tab(['GW','Rating','Erro médio'],Object.entries(h).map(([g,v])=>{const re=d.real[g],x=re?Object.entries(v.p).map(([i,n])=>Math.abs(n-(re[i]??0))):[];return[g,v.r,x.length?(x.reduce((a,b)=>a+b,0)/x.length).toFixed(2):'–']}))+
'<h2>Rival</h2><input id="rv" inputmode="numeric" placeholder="ID do rival"> <button onclick="rival()">Comparar</button><div id="rr"></div><p><button onclick="copy()">Copiar resumo</button><h2>Transferências</h2><p>Já fizeste uma na FPL? Regista-a aqui ('+S.length+' registada(s)).</p><input id="sai" placeholder="Sai (nome)"> <input id="entra" placeholder="Entra (nome)"> <button onclick="reg()">Registar</button> <button onclick="reset()">Anular registos</button><p id="te"></p>';
$('n').innerHTML=[...document.querySelectorAll('h2')].filter(x=>x.offsetParent).map((x,i)=>{x.id='s'+i;return'<a href="#s'+i+'">'+e(x.textContent.split(':')[0])+'</a>'}).join('')}
async function rival(){const r=await(await fetch('/api?id='+encodeURIComponent($('rv').value))).json();if(r.error){$('rr').textContent=r.error;return}
const m=[...D.xi,...D.bench],t=[...r.xi,...r.bench],has=(l,p)=>l.some(q=>q.id==p.id),x=l=>e(l.map(p=>p.name+' ('+p.next+')').join(', ')||'nenhum'),sum=d=>d.xi.reduce((a,p)=>a+p.next,d.cap.next).toFixed(1);
$('rr').innerHTML=`<p>xP com onze óptimo: tu ${sum(D)}, rival ${sum(r)}.<p>Só teus: ${x(m.filter(p=>!has(t,p)))}<p>Só dele: ${x(t.filter(p=>!has(m,p)))}`}
function copy(){const f=l=>l.map(p=>`${p.name} (${p.club}, £${p.price}, xP ${p.next}, titular ${p.start}%)`).join('; ');navigator.clipboard.writeText(`Analisa a minha equipa FPL, GW${D.gw}. Banco £${D.bank}m, FT ${D.ft}. Onze: ${f(D.xi)}. Banco: ${f(D.bench)}. Sugestão do modelo: ${D.advice}`).then(()=>alert('Copiado'))}
async function reg(){const u=new URLSearchParams({id:$('id').value,ft:$('ft').value,swaps:S.map(x=>x.join('-')).join(),sai:$('sai').value,entra:$('entra').value}),d=await(await fetch('/api?'+u)).json();
if(d.error){$('te').textContent=d.error;return}S=d.swaps;save();go()}
async function go(){localStorage.setItem('fplid',$('id').value);$('o').textContent='A analisar…';const r=await fetch('/api?id='+encodeURIComponent($('id').value)+'&ft='+encodeURIComponent($('ft').value)+'&swaps='+S.map(x=>x.join('-')).join()),d=await r.json();
if(d.error){$('o').textContent=d.error;return}$('cb').hidden=!d.chat;
const all=[...d.xi,...d.bench],news=all.filter(p=>p.news);
$('o').innerHTML=(d.demo?'<p class="w">DEMONSTRAÇÃO: jogadores, equipas e números são fictícios.</p>':'')+
`<h2>Relatório GW${d.gw}: ${e(d.info.name)}</h2><p>Prazo: ${new Date(d.deadline).toLocaleString('pt-PT')}. Banco £${d.bank}m, ${d.ft} transferência(s) (estimativa). Pontos ${d.info.points??'–'}, ranking ${d.info.rank??'–'}.<br><small>Fonte: API oficial FPL, lida em ${d.updated}. Ratings e xP são previsões deste modelo.</small></p>
<span class="big">${d.rating}</span>/100<br><small>Jogadores: 50 = titular mediano na posição, 95 = nível dos melhores.</small>`+tab(['Categoria','Nota',''],Object.entries(d.cats).map(([k,v])=>[k,v,`<meter max="100" value="${v}"></meter>`]))+
`<h2>O que eu faria</h2><p><b class="x">${e(d.advice)}</b><br>Capitão: ${e(d.cap.name)} (${d.cap.next} xP). Vice: ${e(d.vice.name)} (${d.vice.next} xP).</p>
<h2>Onze recomendado</h2>`+squad(d.xi,d)+'<h2>Banco, por ordem</h2>'+squad(d.bench,d)+
'<h2>Três melhores transferências</h2>'+tab(['Sai','Entra','Dif. £','Ganho 5 GW','Titular','Confiança','Risco'],d.moves.map(m=>[e(m.out.name),e(m.inn.name),m.diff,'<b class="x">+'+m.gain+'</b>',m.inn.start+'%',m.inn.conf,e(m.inn.news||'Sem alerta oficial')]))+
'<small>Usa preços actuais; o teu preço de venda real pode ser inferior.</small>'+
'<h2>Lesões e disponibilidade</h2>'+(news.length?tab(['Jogador','Informação oficial FPL','Publicada (UTC)'],news.map(p=>[e(p.name),e(p.news),e(p.news_at)])):'<p>Sem alertas oficiais no plantel.</p>')+
'<h2>Chips</h2>'+d.chips.map(c=>'<p>'+e(c)).join('')+
'<h2>Melhores alvos</h2>'+squad(d.top,d)+'<h2>Diferenciais (menos de 10% de posse)</h2>'+squad(d.diffs,d)+
'<h2>Calendário</h2>'+tab(['Clube',...d.gws.map(g=>'GW'+g)],d.ticker.map(t=>[t.club,...t.gws.map(w=>w.length?w.map(f=>`<span class="d${f[1]}">&nbsp;${f[0]}&nbsp;</span>`).join(' '):'Blank')]))+
'<h2>Precisão do modelo</h2>'+(d.retro.length?tab(['GW','Jogadores','MAE','RMSE'],d.retro.map(x=>[x.gw,x.n,x.mae,x.rmse])):'<p>Ainda sem jornadas avaliadas. As previsões desta jornada ficam guardadas antes do prazo.</p>');extras(d)}
$('id').value=localStorage.getItem('fplid')||'';show();if($('id').value)go();
</script></html>"""

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url, code, kind = urlparse(self.path), 200, "application/json"
        if url.path == "/":
            body, kind = PAGE, "text/html"
        elif url.path == "/manifest.json":
            body = json.dumps({"name": "FPL Intelligence", "short_name": "FPL", "start_url": "/", "display": "standalone", "background_color": "#22002a", "theme_color": "#22002a"})
        elif url.path == "/api":
            q = parse_qs(url.query)
            try:
                tid = q.get("id", [""])[0].strip()
                if not DEMO and not tid.isdigit():
                    raise ValueError("Introduz o ID numérico (está no URL da página Points no site da FPL).")
                ft = q.get("ft", [""])[0]
                sw = [[int(n) for n in x.split("-")] for x in q.get("swaps", [""])[0].split(",") if x]
                d = analyse(tid, max(0, min(5, int(ft))) if ft else None, sw)
                if q.get("sai"):  # transferência registada à mão
                    mine = d["xi"] + d["bench"]
                    old = find(q["sai"][0], mine)
                    new = find(q.get("entra", [""])[0], [p for p in d["players"].values() if p["pos"] == old["pos"]])
                    if new["id"] in [p["id"] for p in mine]:
                        raise ValueError(f"{new['name']} já está no plantel.")
                    d = analyse(tid, max(0, min(5, int(ft))) if ft else None, d["swaps"] + [[old["id"], new["id"]]])
                d.pop("players")
                d["chat"] = bool(ai_key())
                body = json.dumps(d)
            except Exception as ex:
                code, body = 400, json.dumps({"error": f"Não foi possível analisar: {ex}"})
        else:
            code, body = 404, "{}"
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.end_headers()
        self.wfile.write(body.encode())

    def do_POST(self):
        code = 200
        try:
            size = int(self.headers.get("Content-Length", 0))
            if self.path != "/chat" or size > 100_000:
                raise ValueError("Pedido inválido.")
            body = chat(json.loads(self.rfile.read(size)))
        except Exception as ex:
            code, body = 400, {"error": f"Chat: {ex}"}
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.end_headers()
        self.wfile.write(json.dumps(body).encode())

if __name__ == "__main__":
    web = "PORT" in os.environ  # definido pelo alojamento
    port = int(os.environ.get("PORT", 8000))
    server = ThreadingHTTPServer(("0.0.0.0" if web else "127.0.0.1", port), Handler)
    print(f"FPL Intelligence na porta {port}" + (" (DEMONSTRAÇÃO)" if DEMO else ""))
    if not web:
        webbrowser.open(f"http://127.0.0.1:{port}")
    server.serve_forever()
