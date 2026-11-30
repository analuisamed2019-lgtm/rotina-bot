"""Gera o HTML de impressão da semana (A4 deitado) a partir dos dados do app Calendário Pessoal.

Uso:
  python3 -I semana_pdf.py <pasta_db> <eventos_google.json> <segunda AAAA-MM-DD> <hoje AAAA-MM-DD> <saida.html>

<pasta_db>: JSON exportados de data/users/me (cada arquivo tem v = JSON em texto).
<eventos_google.json>: lista [{"date","time","end","title","med":true|false}] (pode ser []).
Depois, converta o HTML em PDF (ex.: Chromium/Playwright page.pdf com landscape).
"""
import json, os, sys, html
from datetime import date, timedelta

WD = ['Segunda', 'Terça', 'Quarta', 'Quinta', 'Sexta', 'Sábado', 'Domingo']
MO = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez']
COL = {'plantao': '#e5484d', 'estudo': '#3b82f6', 'academia': '#f08c2e', 'yoga': '#30a46c', 'pessoal': '#8e4ec6', 'lembrete': '#c99a06'}
PLACES = {'ps': ('Pronto-socorro', '#e5484d'), 'enf': ('Enfermaria', '#3b82f6')}
KIND = {'porta': 'Porta', 'enfermaria': 'Enfermaria'}
E = html.escape


def load(dbdir, name, default):
    p = os.path.join(dbdir, name + '.json')
    if not os.path.exists(p):
        return default
    doc = json.load(open(p))
    doc = doc.get('data', doc)
    try:
        return json.loads(doc['v'])
    except Exception:
        return default


def D(s):
    return date.fromisoformat(s)


def hm(t):
    if not t:
        return ''
    h, m = t.split(':')
    return f"{int(h)}h" if m == '00' else f"{int(h)}h{m}"


def occurs(r, d):
    s = D(r['start'])
    if d < s or (r.get('until') and d >= D(r['until'])) or d.isoformat() in (r.get('skip') or []):
        return False
    diff = (d - s).days
    rule = r.get('rule')
    if rule == 'daily':
        return True
    if rule == 'weekly':
        return diff % 7 == 0
    if rule == 'biweekly':
        return diff % 14 == 0
    if rule == 'monthly':
        return d.day == s.day
    if rule in ('odd', 'even'):
        return diff % 7 == 0 and ('odd' if d.isocalendar()[1] % 2 else 'even') == rule
    return diff == 0


def day_items(d, shifts, tasks, series, gev, places):
    ds = d.isoformat()
    out = []
    for s in shifts:
        if s['date'] == ds:
            pl = places.get(s.get('place') or '')
            name = 'Plantão ' + KIND.get(s.get('kind'), 'Tutora')
            note = s.get('notes') or ''
            if note.strip().lower() in (KIND.get(s.get('kind'), 'tutora').lower(), (pl[0] if pl else '').lower()):
                note = ''
            out.append((s['start'], s['end'], name + (' · ' + pl[0] if pl and pl[0] != KIND.get(s.get('kind')) else ''), pl[1] if pl else COL['plantao'], '', note))
    for t in tasks:
        if t.get('type') == 'preparo':
            continue
        if t.get('date') == ds or (t.get('endDate') and t['date'] < ds <= t['endDate']):
            st = 'done' if t.get('done') else 'miss' if t.get('missed') else ''
            title = ('Lembrete: ' if t.get('type') == 'lembrete' else '') + t['title']
            out.append((t.get('time') or '', t.get('end') or '', title, COL.get(t.get('type'), '#888'), st, t.get('notes') or ''))
    for r in series:
        if r.get('type') == 'preparo' or not occurs(r, d):
            continue
        st = 'done' if ds in (r.get('done') or []) else 'miss' if ds in (r.get('missed') or []) else ''
        out.append((r.get('time') or '', r.get('end') or '', r['title'], COL.get(r.get('type'), '#888'), st, r.get('notes') or ''))
    med = sorted([e for e in gev if e['date'] == ds and e.get('med')], key=lambda e: e['time'])
    if med:
        out.append((med[0]['time'], max(e['end'] for e in med), 'Medway: ' + '; '.join(e['title'] for e in med), COL['estudo'], '', ''))
    for e in gev:
        if e['date'] == ds and not e.get('med'):
            out.append((e['time'], e['end'], e['title'], COL['pessoal'], '', ''))
    out.sort(key=lambda x: x[0] or '00:00')
    return out


def main():
    dbdir, gpath, monday_s, today_s, outp = sys.argv[1:6]
    mon, today = D(monday_s), D(today_s)
    days = [mon + timedelta(i) for i in range(7)]
    shifts, tasks, series = load(dbdir, 'shifts', []), load(dbdir, 'tasks', []), load(dbdir, 'series', [])
    notes, study, energy, money = load(dbdir, 'notes', []), load(dbdir, 'study', {}), load(dbdir, 'energy', {}), load(dbdir, 'money', {})
    settings = load(dbdir, 'settings', {})
    places = {p['id']: (p['name'], p['c']) for p in settings.get('places') or []} or PLACES
    gev = json.load(open(gpath)) if os.path.exists(gpath) else []
    iso = mon.isocalendar()[1]

    # --- colunas da semana
    cols = []
    for d in days:
        its = day_items(d, shifts, tasks, series, gev, places)
        rows = ''.join(
            f'<div class="it {st}" style="--c:{c}"><span class="ck">{"✓" if st=="done" else "✕" if st=="miss" else ""}</span>'
            f'<div><b>{E(hm(a) + ("–" + hm(b) if b and b > a else "") if a else "dia todo")}</b> {E(t)}'
            f'{f"<i>{E(n[:70])}</i>" if n else ""}</div></div>' for a, b, t, c, st, n in its)
        sh = sum(1 for s in shifts if s['date'] == d.isoformat())
        cols.append(f'<div class="day{" today" if d == today else ""}"><div class="dh"><span>{WD[d.weekday()]}</span><b>{d.day}/{d.month:02d}</b></div>'
                    f'<div class="its">{rows or "<div class=free>livre</div>"}</div>'
                    f'<div class="fill"><span>Estudo: ____ h</span><span>Energia: ☐1 ☐2 ☐3 ☐4 ☐5</span></div></div>')

    # --- pendências
    pend = []
    for t in tasks:
        if t.get('date') and t['date'] < today_s and not t.get('done') and not t.get('missed') and t.get('type') != 'preparo' and not t.get('endDate'):
            pend.append(f'{E(t["title"])} <small>(era {D(t["date"]).day}/{D(t["date"]).month:02d})</small>')
    for n in sorted(notes, key=lambda n: (not n.get('pin'), -n.get('upd', 0))):
        pend.append(E(n['text']))
    # dias de estudo sem horas anotadas (últimos 14 dias, segundo a Medway)
    log, med = study.get('log', {}), study.get('med', {})
    miss_st = [d for d in (today - timedelta(i) for i in range(1, 15)) if med.get(d.isoformat()) and d.isoformat() not in log]
    if miss_st:
        pend.append('Anotar horas de estudo: ' + ', '.join(f'{d.day}/{d.month:02d}' for d in sorted(miss_st)))
    miss_en = [d for d in (today - timedelta(i) for i in range(1, 8)) if not (energy.get(d.isoformat()) or {}).get('m')]
    if miss_en:
        pend.append('Registrar energia: ' + ', '.join(f'{d.day}/{d.month:02d}' for d in sorted(miss_en)))
    close = money.get('close') or {}
    m25 = today_s[:7] if today.day >= 25 else None
    if m25 and m25 not in close:
        pend.append('Fechamento do dia 25 (recebido, fatura, investido)')

    # --- próximos compromissos (depois da semana, 21 dias)
    nxt = []
    for d in (days[-1] + timedelta(i) for i in range(1, 22)):
        for a, b, t, c, st, n in day_items(d, shifts, tasks, series, gev, places):
            if t.startswith('Plantão'):
                continue
            nxt.append(f'<li><b>{d.day}/{d.month:02d}</b> {E(hm(a)) + " " if a else ""}{E(t)}</li>')
    nxt = nxt[:10]

    # --- estudo: meta 1000 h
    big = study.get('big') or {'h': 1000, 'from': '2026-11-02', 'to': '2027-12-31'}
    done_h = sum(v.get('h', 0) for k, v in log.items() if big['from'] <= k <= today_s and v.get('h', 0) > 0)
    wk_h = sum(v.get('h', 0) for k, v in log.items() if monday_s <= k <= days[-1].isoformat() and v.get('h', 0) > 0)
    pct = done_h / big['h'] * 100
    # --- plantões da semana
    wsh = [s for s in shifts if monday_s <= s['date'] <= days[-1].isoformat()]

    def hours(s):
        a, b = [int(x[:2]) * 60 + int(x[3:]) for x in (s['start'], s['end'])]
        return ((b - a) % 1440 or 1440) / 60
    val = sum(hours(s) * (s.get('v12') or 2200) / 12 for s in wsh)

    css = """@page{size:A4 landscape;margin:9mm}*{box-sizing:border-box}body{font-family:Arial,Helvetica,sans-serif;color:#12181c;margin:0;font-size:9.5px}
h1{font-size:17px;margin:0}.top{display:flex;justify-content:space-between;align-items:baseline;border-bottom:2px solid #1c5961;padding-bottom:4px;margin-bottom:6px}
.top span{color:#4f5b64;font-size:10px}.grid{display:grid;grid-template-columns:repeat(7,1fr);gap:4px}
.day{border:1px solid #cfd6da;border-radius:6px;display:flex;flex-direction:column;min-height:265px}.day.today{border:2px solid #1c5961}
.dh{display:flex;justify-content:space-between;background:#eef2f3;padding:3px 5px;border-radius:6px 6px 0 0;font-size:10px}.dh span{font-weight:700}
.its{padding:3px 4px;flex:1;display:flex;flex-direction:column;gap:3px}.it{display:flex;gap:3px;border-left:3px solid var(--c);padding-left:3px;line-height:1.25}
.it b{font-weight:700}.it i{display:block;color:#4f5b64;font-style:normal;font-size:8.5px}.it.done div{text-decoration:line-through;color:#6b7780}.it.miss div{text-decoration:line-through;color:#c93636}
.ck{width:9px;height:9px;border:1px solid #8a959c;border-radius:2px;flex:none;margin-top:1px;font-size:8px;line-height:8px;text-align:center}
.free{color:#9aa5ad}.fill{border-top:1px dashed #cfd6da;padding:3px 4px;display:flex;flex-direction:column;gap:2px;color:#4f5b64;font-size:8.5px}
.bot{display:grid;grid-template-columns:1.3fr 1fr 1fr;gap:6px;margin-top:6px}.box{border:1px solid #cfd6da;border-radius:6px;padding:5px 7px}
.box h3{font-size:10px;margin:0 0 4px;text-transform:uppercase;letter-spacing:.04em;color:#1c5961}.box ul{margin:0;padding:0;list-style:none}
.box li{margin:2px 0}.chk li:before{content:"☐ ";color:#4f5b64}.box small{color:#6b7780}.bar{height:6px;background:#e6ebed;border-radius:4px;overflow:hidden;margin:3px 0}
.bar i{display:block;height:100%;background:#3b82f6}.lines div{border-bottom:1px solid #dfe4e7;height:13px}.foot{color:#9aa5ad;font-size:8px;margin-top:4px;text-align:right}"""
    first, last = days[0], days[-1]
    body = f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><title>Semana {first.day}/{first.month:02d}</title><style>{css}</style></head><body>
<div class="top"><h1>Semana de {first.day} {MO[first.month-1]} a {last.day} {MO[last.month-1]} {last.year}</h1><span>Semana {iso} · {"ímpar" if iso % 2 else "par"} · impresso em {today.day}/{today.month:02d}</span></div>
<div class="grid">{''.join(cols)}</div>
<div class="bot">
 <div class="box"><h3>Pendências e notas</h3><ul class="chk">{''.join(f'<li>{p}</li>' for p in pend) or '<li>Nada pendente</li>'}</ul></div>
 <div class="box"><h3>Próximos compromissos</h3><ul>{''.join(nxt) or '<li>—</li>'}</ul>
  <h3 style="margin-top:6px">Plantões da semana</h3><div>{len(wsh)} plantões · {sum(hours(s) for s in wsh):.0f} h · R$ {val:,.0f}</div></div>
 <div class="box"><h3>Estudo · meta {big['h']} h</h3><div><b>{done_h:.1f} h</b> de {big['h']} h ({pct:.1f}%) · semana: {wk_h:.1f} h</div><div class="bar"><i style="width:{min(100,pct):.1f}%"></i></div>
  <h3 style="margin-top:6px">Anotações</h3><div class="lines"><div></div><div></div><div></div><div></div></div></div>
</div><div class="foot">Calendário Pessoal · ✓ feito · ✕ não realizado · ☐ marcar à mão</div></body></html>"""
    body = body.replace('R$ ' + f'{val:,.0f}', 'R$ ' + f'{val:,.0f}'.replace(',', '.'))
    open(outp, 'w').write(body)
    print(json.dumps({'pend': len(pend), 'next': len(nxt), 'shifts': len(wsh)}))


if __name__ == '__main__':
    main()
