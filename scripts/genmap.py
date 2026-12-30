# -*- coding: utf-8 -*-
"""C109 購入カタログ index.html を生成する。

data/items.json, data/markers.json, data/wc/*, assets/map/* を読み、
「会場マップ → 購入候補一覧」の1枚ページを書き出す。
"""
import os, re, json, html, unicodedata, collections

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
E = html.escape

items = json.load(open(ROOT + '/data/items.json'))
markers = json.load(open(ROOT + '/data/markers.json'))
cells = json.load(open(ROOT + '/data/wc/cells.json'))
# WCサークルの説明文（検索用）: code wc_{Id} → Description
_desc = {}
for _d in ('Day2', 'Day3'):
    try:
        for _c in json.load(open(f'{ROOT}/data/wc/circles_{_d}.json')):
            _desc[f'wc_{_c["Id"]}'] = _c.get('Description') or ''
    except FileNotFoundError:
        pass

HALL_ORDER = ['e123', 'e7', 's12', 'w12']
HALLNAME = {'e123': '東1・2・3', 'e7': '東7', 's12': '南1・2', 'w12': '西1・2'}
HALLSHORT = {'e123': '東123', 'e7': '東7', 's12': '南12', 'w12': '西12'}
DAYLABEL = {'2': '12/30（水）', '3': '12/31（木）'}

# 机番号（ア01 など）→ マップ上のセル位置
sloc = {}
for hall in HALL_ORDER:
    mc = json.load(open(f'{ROOT}/data/wc/mapdata/excel_{hall}.json'))['mapcsv']
    sloc[hall] = {r['space']: r['locate'] for r in mc if not r.get('isLocationLabel')}

halls = {}
for day in ['2', '3']:
    for h in HALL_ORDER:
        d = f'{ROOT}/assets/map/Day{day}_{h}'
        fs = [f for f in os.listdir(d) if f.endswith('.png')]
        xs = [int(f.split('-')[0]) for f in fs]
        ys = [int(f.split('-')[1].split('.')[0]) for f in fs]
        halls[f'{day}_{h}'] = {'cols': max(xs) + 1, 'rows': max(ys) + 1}


def price(p):
    return f"{p:,}円" if isinstance(p, int) else str(p or '')


def price_num(p):
    if isinstance(p, int):
        return p
    m = re.search(r'(\d[\d,]*)\s*円', str(p or ''))
    return int(m.group(1).replace(',', '')) if m else ''


def stockclass(s):
    s = s or ''
    return 'ok' if s.startswith('○') else ('low' if s.startswith('△') else '')


REV = {v: k for k, v in HALLSHORT.items()}
WEEKDAY = {'火': '1', '水': '2', '木': '3'}


def parse_space(s):
    """'チ38b（東123・2日目）' / '水曜日 東Ｌ40b' → 位置情報 dict（解決できなければ None）"""
    if not s:
        return None
    t = unicodedata.normalize('NFKC', s).strip()
    m = re.match(r'^(\D+?)(\d+)([ab]*)\s*\((東123|東7|南12|西12)・(\d)日目\)', t)
    if m:
        blk, num, ab, hs, d = m.groups()
        hall = REV[hs]
    else:
        m = re.match(r'^([火水木])曜日\s*([東南西])(\D)(\d+)([ab]*)', t)
        if not m:
            return None
        w, reg, blk, num, ab = m.groups()
        d = WEEKDAY[w]
        hall = {'南': 's12', '西': 'w12'}.get(reg) or ('e7' if blk.isascii() else 'e123')
    pair = blk + num
    loc = sloc[hall].get(pair)
    if not loc:
        return None
    return {'day': d, 'hall': hall, 'pair': pair, 'sp': pair + ab,
            'x': loc[0] * 60 + 30, 'y': loc[1] * 80 + 40,
            'key': (d, HALL_ORDER.index(hall), blk, int(num), ab)}


# ---- カード ----
SOURCE_CATS = {'Xいいね': 'Xいいね発', 'WC発掘': 'Webカタログ発掘'}
parsed = [parse_space(i.get('space')) for i in items]
order = sorted([k for k, p in enumerate(parsed) if p], key=lambda k: parsed[k]['key'])
space_rank = {k: r for r, k in enumerate(order)}
unresolved = [i.get('space') for i, p in zip(items, parsed) if i.get('space') and not p]

cards = []
place_count = collections.Counter()
for k, (i, p) in enumerate(zip(items, parsed)):
    cats = i.get('cats') or []
    day = str(i['day'])
    title = E(i['title'])
    by = E((i.get('circle') or '') + ((' / ' + i['actor']) if i.get('actor') else ''))
    img = f"assets/img/{i['code']}.jpg"
    q = unicodedata.normalize('NFKC', ' '.join([i['title'], i.get('circle') or '', i.get('actor') or '',
                                                i.get('space') or '', p['sp'] if p else '', ' '.join(cats),
                                                i.get('note') or '', _desc.get(i['code'], ''),
                                                i.get('genre') or '', i.get('subgenre') or '',
                                                i.get('mainchar') or '', i.get('coupling') or ''])).lower()
    if p:
        hall = p['hall']
        group = f"{p['day']}日目 · {HALLNAME[hall]}"
        loc = (f'<button type="button" class="loc" data-jump title="会場マップでこの場所を表示">'
               f'<i class="sw item"></i><b>{E(p["sp"])}</b><span>{HALLSHORT[hall]}</span>'
               f'<span class="go">マップ →</span></button>')
        geo = f' data-hall="{hall}" data-sday="{p["day"]}" data-pair="{E(p["pair"])}" data-x="{p["x"]}" data-y="{p["y"]}"'
    else:
        hall = 'none'
        group = '会場外・スペース未確認（通販・配信など）'
        raw = i.get('space')
        loc = f'<span class="loc none">{E(raw) if raw else "会場外（通販・配信など）"}</span>'
        geo = ' data-hall="none"'
    place_count[hall] += 1
    so = space_rank.get(k, 100000 + k)
    pn = price_num(i.get('price'))
    cover = (f'<img src="{img}" alt="" loading="lazy">' if os.path.exists(ROOT + '/' + img)
             else '<div class="noimg">画像なし</div>')
    tags = ''.join(f'<span class="cat{" src" if c in SOURCE_CATS else ""}">{E(SOURCE_CATS.get(c, c))}</span>' for c in cats)
    cards.append(f'''<article class="card" id="c-{E(i['code'])}" data-i="{k}" data-day="{day}" data-so="{so}" data-price="{pn}" data-cats="{E('|'.join(cats))}" data-q="{E(q)}" data-g="{E(group)}"{geo}>
  <button type="button" class="rmv" data-del="{E(i['code'])}" title="買うリストから外す">−</button>
  <a class="cover" href="{E(i['url'])}" target="_blank" rel="noopener">{cover}<span class="day-badge d{day}">{day}日目</span></a>
  <div class="body">
    {loc}
    <h3><a href="{E(i['url'])}" target="_blank" rel="noopener">{title}</a></h3>
    <p class="by">{by}</p>
    <div class="meta"><span class="price">{E(price(i.get('price')))}</span>{f'<span class="stock {stockclass(i.get("stock"))}">{E(i.get("stock"))}</span>' if i.get('stock') else ''}</div>
    <div class="cats">{tags}</div>
    {f'<p class="note">{E(i["note"])}</p>' if i.get('note') else ''}
  </div>
</article>''')

# ---- リスト用フィルタ ----
cat_count = collections.Counter(c for i in items for c in (i.get('cats') or []))
genre_chips = ''.join(f'<button type="button" class="chip" data-c="{E(c)}">{E(c)}<b>{n}</b></button>'
                      for c, n in cat_count.most_common() if n >= 3 and c not in SOURCE_CATS)
src_chips = ''.join(f'<button type="button" class="chip" data-c="{E(c)}">{E(lbl)}<b>{cat_count[c]}</b></button>'
                    for c, lbl in SOURCE_CATS.items() if cat_count[c])
place_btns = ''.join(f'<button type="button" data-place="{h}" aria-pressed="false">{HALLSHORT[h]}<b>{place_count[h]}</b></button>'
                     for h in HALL_ORDER if place_count[h])
if place_count['none']:
    place_btns += f'<button type="button" data-place="none" aria-pressed="false">会場外<b>{place_count["none"]}</b></button>'
day_count = collections.Counter(str(i['day']) for i in items)

mcount = collections.Counter(m['type'] for m in markers)

TEMPLATE = r'''<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="icon" href="assets/favicon.svg" type="image/svg+xml">
<title>C109 購入カタログ — 会場マップ</title>
<style>
:root{
  --bg:#0f0f15;--bg2:#14141c;--panel:#1a1a24;--panel2:#22222e;--line:#2a2a38;--line2:#3a3a4e;
  --ink:#ecebf4;--sub:#a3a0b8;--mute:#6f6c85;
  --d2:#5ec8f8;--d3:#c86bff;--acc:#c86bff;
  --pin:#ff3d81;--fav:#3b82f6;--hit:#ff9f43;--sel:#22d3ee;
  --ok:#7ee2a8;--warn:#ffb36b;--r:12px;
}
*{box-sizing:border-box}
[hidden]{display:none!important}
html{scroll-behavior:smooth;scroll-padding-top:12px}
body{margin:0;background:var(--bg);color:var(--ink);font-family:"Hiragino Kaku Gothic ProN","Hiragino Sans","Noto Sans JP",Meiryo,sans-serif;line-height:1.6;-webkit-font-smoothing:antialiased;font-feature-settings:"palt"}
a{color:var(--d2)}
button{font:inherit;color:inherit;cursor:pointer}
.wrap{max-width:1360px;margin:0 auto;padding:0 20px}
b,.num{font-variant-numeric:tabular-nums}

/* header */
.top{border-bottom:1px solid var(--line);background:linear-gradient(180deg,#171722,var(--bg))}
.top .wrap{display:flex;flex-wrap:wrap;align-items:center;gap:10px 24px;padding-top:16px;padding-bottom:14px}
.top h1{font-size:1.2rem;margin:0;letter-spacing:.02em}
.top .sub{color:var(--sub);font-size:.78rem;margin:0}
.top nav{margin-left:auto;display:flex;gap:6px}
.top nav a{color:var(--ink);text-decoration:none;font-size:.82rem;padding:6px 12px;border:1px solid var(--line);border-radius:999px;background:var(--panel)}
.top nav a:hover{border-color:var(--line2);background:var(--panel2)}
.top nav b{color:var(--sub);font-weight:600;margin-left:4px}

/* bars & controls */
.bar{position:sticky;top:0;z-index:60;background:rgba(15,15,21,.92);backdrop-filter:blur(10px);-webkit-backdrop-filter:blur(10px);border-bottom:1px solid var(--line)}
.bar .wrap{display:flex;flex-wrap:wrap;align-items:center;gap:10px 22px;padding-top:10px;padding-bottom:10px}
.grp{display:flex;align-items:center;gap:8px;min-width:0}
.lbl{font-size:.68rem;color:var(--mute);letter-spacing:.12em;white-space:nowrap}
.seg{display:inline-flex;background:var(--bg2);border:1px solid var(--line);border-radius:10px;padding:3px;gap:2px;max-width:100%;overflow-x:auto;scrollbar-width:none}
.seg button{border:0;background:transparent;border-radius:7px;padding:5px 12px;font-size:.82rem;color:var(--sub);white-space:nowrap;display:inline-flex;align-items:center;gap:6px;transition:background .15s,color .15s}
.seg button:hover{color:var(--ink);background:rgba(255,255,255,.04)}
.seg button[aria-pressed=true]{background:var(--panel2);color:#fff;box-shadow:inset 0 0 0 1px var(--line2)}
.seg button b{font-size:.68rem;font-weight:700;color:var(--mute);background:rgba(255,255,255,.06);border-radius:999px;padding:0 6px;min-width:1.6em;text-align:center}
.seg button[aria-pressed=true] b{color:#fff;background:rgba(255,61,129,.85)}
.seg button.zero{opacity:.5}
.seg.day button[data-day="2"][aria-pressed=true]{box-shadow:inset 0 -2px 0 var(--d2),inset 0 0 0 1px var(--line2)}
.seg.day button[data-day="3"][aria-pressed=true]{box-shadow:inset 0 -2px 0 var(--d3),inset 0 0 0 1px var(--line2)}
.seg.day small{font-size:.7rem;color:var(--mute)}
.seg.day button[aria-pressed=true] small{color:var(--sub)}

/* legend (= layer toggles) */
.legend{display:flex;gap:6px;flex-wrap:wrap}
.lg{display:inline-flex;align-items:center;gap:7px;border:1px solid var(--line);background:var(--panel);border-radius:999px;padding:4px 11px 4px 9px;font-size:.8rem;transition:opacity .15s,border-color .15s}
.lg:hover{border-color:var(--line2)}
.lg b{font-size:.72rem;color:var(--sub);font-weight:700}
.lg[aria-pressed=false]{opacity:.4}
.lg[aria-pressed=false] span{text-decoration:line-through}
.sw{display:inline-block;flex:none;width:12px;height:12px;border-radius:50%;border:2px solid #fff;box-shadow:0 0 0 1px rgba(0,0,0,.5)}
.sw.item{background:var(--pin);width:14px;height:14px}
.sw.fav{background:var(--fav);border-radius:2px;transform:rotate(45deg);width:11px;height:11px}
.sw.hit{background:var(--hit);width:10px;height:10px;border-width:1.5px}
.linkbtn{border:1px solid var(--line);background:transparent;border-radius:999px;padding:4px 12px;font-size:.78rem;color:var(--sub)}
.linkbtn:hover{color:var(--ink);border-color:var(--line2)}
#fin{color:#ff9ec7;border-color:rgba(255,93,162,.5)}
.card{position:relative}
.rmv{position:absolute;top:6px;right:6px;z-index:3;width:24px;height:24px;border-radius:50%;border:0;background:rgba(0,0,0,.6);color:#fff;font-size:.95rem;line-height:1;cursor:pointer}
.rmv:hover{background:#e04f7e}
.ir .rmv{position:static;width:22px;height:22px;flex:none;font-size:.85rem;align-self:center}
.editbtn{display:block;width:100%;margin:8px 0 4px;padding:7px;border-radius:9px;border:1px dashed var(--line2);background:transparent;color:var(--sub);font-size:.8rem;cursor:pointer}
.editbtn.add:hover{border-color:#ff5da2;color:#ff9ec7}
#finp{position:fixed;inset:0;background:rgba(0,0,0,.65);z-index:60;display:flex;align-items:center;justify-content:center}
.finbox{background:var(--panel);border:1px solid var(--line);border-radius:14px;width:min(960px,94vw);max-height:86vh;display:flex;flex-direction:column}
.finhead{display:flex;align-items:center;gap:10px;padding:12px 16px;border-bottom:1px solid var(--line);flex-wrap:wrap}
.finhead>b{font-size:.95rem}
.finbtns{margin-left:auto;display:flex;gap:6px;flex-wrap:wrap}
.finbtns button{border:1px solid var(--line);background:var(--panel2);color:var(--ink);border-radius:8px;padding:5px 11px;font-size:.78rem;cursor:pointer}
.finbtns button:hover{border-color:var(--line2);color:#fff}
.finlist{overflow:auto;padding:4px 16px 16px}
.finlist table{width:100%;border-collapse:collapse;font-size:.8rem}
.finlist th{position:sticky;top:0;background:var(--panel);text-align:left;color:var(--sub);padding:8px 8px 4px;border-bottom:1px solid var(--line)}
.finlist td{padding:5px 8px;border-bottom:1px solid var(--line);white-space:nowrap}
.finlist td:nth-child(5){white-space:normal}
#tolist{margin-left:auto}

/* map */
#map{padding-bottom:8px}
.mapframe{position:relative;margin:14px auto 0;max-width:1360px;padding:0 20px}
.mapscroll{position:relative;display:grid;overflow:auto;height:min(76vh,920px);min-height:420px;border:1px solid var(--line);border-radius:var(--r);background:#f4f4f6;cursor:grab;overscroll-behavior:contain;user-select:none;-webkit-user-select:none}
.mapscroll.dragging{cursor:grabbing}
.sizer{position:relative;margin:auto}
.canvas{position:absolute;left:0;top:0;transform-origin:0 0;--inv:1}
.canvas img.tile{position:absolute;width:513px;height:513px;display:block;pointer-events:none}
.tiles{position:absolute;inset:0;filter:saturate(.28) contrast(.96);pointer-events:none}
.mmcanvas .tiles{filter:saturate(.2) brightness(1.02)}
.pin{position:absolute;transform:translate(-50%,-50%) scale(var(--inv));cursor:pointer}
.pin.item{width:18px;height:18px;border-radius:50%;background:var(--pin);border:2.5px solid #fff;box-shadow:0 0 0 1.5px rgba(0,0,0,.55),0 2px 6px rgba(0,0,0,.45);z-index:8}
.pin.fav{width:13px;height:13px;border-radius:2px;background:var(--fav);border:2px solid #fff;box-shadow:0 0 0 1.5px rgba(0,0,0,.5);transform:translate(-50%,-50%) scale(var(--inv)) rotate(45deg);z-index:7}
.pin.hit{width:10px;height:10px;border-radius:50%;background:var(--hit);border:1.5px solid #fff;box-shadow:0 0 0 1px rgba(0,0,0,.45);z-index:5}
.hicell,.selcell{position:absolute;width:60px;height:80px;display:none;pointer-events:none;border-radius:calc(3px * var(--inv))}
.hicell{z-index:4;border:calc(2px * var(--inv)) solid var(--pin);background:rgba(255,61,129,.12)}
.selcell{z-index:4;border:calc(3px * var(--inv)) solid var(--sel);background:rgba(34,211,238,.18)}
.ping{position:absolute;width:44px;height:44px;margin:-22px 0 0 -22px;border-radius:50%;border:3px solid var(--sel);z-index:9;pointer-events:none;transform:scale(var(--inv));display:none}
.ping.on{display:block;animation:ping 1.1s ease-out 3}
@keyframes ping{0%{opacity:1;transform:scale(calc(var(--inv)*.4))}100%{opacity:0;transform:scale(calc(var(--inv)*2.2))}}

.mapui{position:absolute;z-index:30}
.zoomctl{left:32px;bottom:12px;display:flex;flex-direction:column;background:rgba(26,26,36,.94);border:1px solid var(--line2);border-radius:10px;overflow:hidden;box-shadow:0 6px 20px rgba(0,0,0,.35)}
.zoomctl button{border:0;background:transparent;width:40px;height:34px;font-size:1.05rem;line-height:1}
.zoomctl button+button{border-top:1px solid var(--line)}
.zoomctl button:hover{background:var(--panel2)}
.zoomctl .zl{font-size:.62rem;color:var(--sub);text-align:center;padding:3px 0;border-top:1px solid var(--line)}
.hint{left:50%;transform:translateX(-50%);bottom:12px;font-size:.7rem;color:#e6e4f0;background:rgba(20,20,28,.78);padding:4px 12px;border-radius:999px;white-space:nowrap;pointer-events:none}
.minimap{right:32px;bottom:12px;background:#fff;border:2px solid var(--line2);border-radius:8px;overflow:hidden;box-shadow:0 6px 20px rgba(0,0,0,.45);cursor:pointer}
.minimap .mmcanvas{position:relative;transform-origin:0 0}
.minimap .viewport{position:absolute;border:2px solid var(--pin);background:rgba(255,61,129,.12);pointer-events:none}

/* info panel */
#tip{position:fixed;z-index:200;top:96px;right:32px;width:min(370px,calc(100% - 64px));max-height:calc(100% - 24px);display:flex;flex-direction:column;background:var(--panel);border:1px solid var(--line2);border-radius:var(--r);box-shadow:0 14px 40px rgba(0,0,0,.6);font-size:.82rem}
#tip.left{right:auto;left:32px}
.tip-head{display:flex;align-items:center;gap:8px;padding:10px 12px 8px 14px;border-bottom:1px solid var(--line)}
.tip-head .where{font-size:.74rem;color:var(--sub)}
.tip-x{margin-left:auto;border:0;background:var(--panel2);width:28px;height:28px;border-radius:8px;font-size:1rem;color:var(--sub)}
.tip-x:hover{color:#fff;background:var(--line2)}
.tip-scroll{overflow:auto;overscroll-behavior:contain;padding:4px 14px 12px}
.tc{padding:10px 0 12px}
.tc+.tc{border-top:1px dashed var(--line2)}
.tc-head{display:flex;align-items:center;flex-wrap:wrap;gap:6px}
.tc .sp{font-weight:800;font-size:.95rem;color:var(--sel);letter-spacing:.02em}
.tag{display:inline-flex;align-items:center;gap:5px;font-size:.66rem;padding:1px 8px 1px 6px;border-radius:999px;background:var(--bg2);border:1px solid var(--line)}
.tag .sw{transform:scale(.8)}.tag .sw.fav{transform:scale(.8) rotate(45deg)}
.tc-name{margin:4px 0 0;font-size:1rem;line-height:1.4;overflow-wrap:anywhere}
.tc-genre{font-size:.72rem;color:var(--sub);margin-top:2px}
.tc-desc{margin:8px 0 0;padding:8px 10px;background:var(--bg2);border-radius:8px;color:#d6d4e2;font-size:.78rem;line-height:1.7;white-space:pre-wrap;overflow-wrap:anywhere;max-height:9.5em;overflow:auto}
.tc .empty{color:var(--sub);margin:6px 0 0}
.note-row{margin-top:6px;font-size:.74rem;padding:3px 8px;border-radius:6px;overflow-wrap:anywhere}
.note-row.fav{background:rgba(59,130,246,.14);color:#b8d0ff}
.note-row.hit{background:rgba(255,159,67,.13);color:#ffd2a6}
.tc-items{margin-top:10px}
.tc-lbl{font-size:.68rem;color:var(--mute);letter-spacing:.1em;margin-bottom:4px}
.ir{display:flex;gap:10px;padding:8px;border-radius:8px;background:rgba(255,61,129,.08);border:1px solid rgba(255,61,129,.25)}
.ir+.ir{margin-top:6px}
.ir img{width:52px;height:77px;object-fit:cover;border-radius:4px;flex:none;background:#000}
.ir-t{font-weight:700;font-size:.8rem;line-height:1.45;overflow-wrap:anywhere}
.ir-m{font-size:.74rem;color:var(--sub)}
.ir-l,.links{display:flex;flex-wrap:wrap;gap:6px;margin-top:6px}
.links{margin-top:10px}
.ir-l a,.links a{font-size:.72rem;text-decoration:none;color:var(--ink);background:var(--panel2);border:1px solid var(--line2);border-radius:999px;padding:2px 10px}
.ir-l a:hover,.links a:hover{border-color:var(--d2);color:var(--d2)}

/* list */
#list{margin-top:28px;border-top:1px solid var(--line)}
.listhead{display:flex;flex-wrap:wrap;align-items:center;gap:8px 12px;padding-top:22px;padding-bottom:12px}
.sortgrp{margin-left:auto}
.listhead h2{margin:0;font-size:1.1rem}
.listhead .cnt{color:var(--sub);font-size:.82rem}
.search{position:relative;flex:1 1 200px;max-width:300px}
.search input{width:100%;background:var(--bg2);border:1px solid var(--line);border-radius:10px;padding:7px 12px 7px 32px;color:var(--ink);font:inherit;font-size:.84rem;outline:none}
.search input:focus{border-color:var(--d2)}
.search svg{position:absolute;left:10px;top:50%;transform:translateY(-50%);opacity:.5}
select{background:var(--bg2);border:1px solid var(--line);border-radius:10px;color:var(--ink);font:inherit;font-size:.82rem;padding:6px 10px}
.chips{display:flex;flex-wrap:wrap;gap:6px;padding-bottom:14px}
.chips .lbl{align-self:center;margin-right:2px}
.chip{border:1px solid var(--line);background:var(--panel);border-radius:999px;padding:3px 11px;font-size:.76rem;color:var(--sub)}
.chip b{font-weight:600;color:var(--mute);margin-left:5px;font-size:.68rem}
.chip:hover{color:var(--ink);border-color:var(--line2)}
.chip[aria-pressed=true]{background:var(--acc);border-color:var(--acc);color:#fff}
.chip[aria-pressed=true] b{color:rgba(255,255,255,.8)}
.chipsep{width:1px;background:var(--line);margin:2px 6px}
#reset{margin-left:auto}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(190px,1fr));gap:16px;padding-top:16px;padding-bottom:60px}
.ghead{grid-column:1/-1;display:flex;align-items:center;gap:10px;margin-top:10px;font-size:.86rem;font-weight:700;color:var(--ink)}
.ghead::after{content:"";flex:1;height:1px;background:var(--line)}
.ghead b{font-size:.72rem;color:var(--sub);font-weight:600}
.ghead .dd{width:8px;height:8px;border-radius:50%;background:var(--mute)}
.ghead .dd.d2{background:var(--d2)}.ghead .dd.d3{background:var(--d3)}
.empty-list{grid-column:1/-1;color:var(--sub);text-align:center;padding:40px 0}
.card{background:var(--panel);border:1px solid var(--line);border-radius:var(--r);overflow:hidden;display:flex;flex-direction:column;transition:border-color .2s,transform .2s}
.card:hover{border-color:var(--line2)}
.card.flash{animation:flash 1.6s ease-out}
@keyframes flash{0%,40%{border-color:var(--sel);box-shadow:0 0 0 3px rgba(34,211,238,.45)}100%{box-shadow:none}}
.cover{position:relative;display:block;background:#000}
.cover img,.noimg{width:100%;aspect-ratio:800/1188;object-fit:cover;display:block}
.noimg{display:flex;align-items:center;justify-content:center;color:var(--mute);font-size:.8rem;background:#15151d}
.day-badge{position:absolute;top:8px;left:8px;background:rgba(0,0,0,.72);padding:1px 9px;border-radius:999px;font-size:.7rem;font-weight:700}
.day-badge.d2{color:var(--d2)}.day-badge.d3{color:var(--d3)}.day-badge.d0,.day-badge.d1{color:var(--warn)}
.body{padding:10px 12px 12px;display:flex;flex-direction:column;gap:6px;flex:1}
.loc{display:flex;align-items:center;gap:7px;width:100%;text-align:left;border:1px solid var(--line2);background:var(--bg2);border-radius:8px;padding:5px 8px;font-size:.76rem;color:var(--sub)}
.loc b{color:var(--ink);font-size:.9rem;letter-spacing:.02em}
.loc span,.loc b{white-space:nowrap}
.loc .go{margin-left:auto;font-size:.66rem;color:var(--d2);white-space:nowrap}
button.loc:hover{border-color:var(--sel);background:rgba(34,211,238,.08)}
.loc.none{border-style:dashed;color:var(--mute);background:transparent;font-size:.72rem}
.body h3{font-size:.88rem;margin:0;line-height:1.45;overflow-wrap:anywhere}
.body h3 a{color:var(--ink);text-decoration:none}
.body h3 a:hover{color:var(--d2)}
.by{font-size:.74rem;color:var(--sub);margin:0;overflow-wrap:anywhere}
.meta{display:flex;flex-wrap:wrap;gap:6px 10px;align-items:center;font-size:.8rem}
.price{font-weight:700;color:var(--ink)}
.stock{font-size:.68rem;padding:0 8px;border-radius:999px;border:1px solid var(--line);color:var(--sub)}
.stock.ok{color:var(--ok);border-color:#2f5d43}.stock.low{color:var(--warn);border-color:#6b4a2f}
.cats{display:flex;flex-wrap:wrap;gap:4px}
.cat{font-size:.64rem;background:#24243a;color:#bdb9dc;padding:0 8px;border-radius:999px}
.cat.src{background:transparent;border:1px solid var(--line);color:var(--mute)}
.note{font-size:.72rem;color:var(--sub);margin:0;line-height:1.6}
footer{color:var(--mute);font-size:.74rem;padding-bottom:40px}

.maps2{display:grid;grid-template-columns:repeat(auto-fit,minmax(560px,1fr));gap:14px;margin-top:14px}
.mpane{min-width:0}
.mtitle{margin:0 0 8px;font-size:1rem;display:flex;align-items:baseline;gap:8px}
.mtitle small{color:var(--mute);font-weight:400}
.mtitle .mcount{margin-left:auto;font-size:.72rem;color:var(--mute);font-weight:400}
.mtitle.d2{color:#7ec8f5}.mtitle.d3{color:#e0a4ff}
.mapframe .mapscroll{max-height:62vh}
@media (max-width:720px){
  .wrap,.mapframe{padding:0 12px}
  .bar .wrap{gap:8px 14px}
  #map .bar{position:static}
  #map .legend+*,.grp:has(.legend) .lbl{display:none}
  .seg button{padding:5px 9px}
  .lg{padding:3px 9px 3px 7px;font-size:.74rem}
  #tolist{display:none}
  .mapscroll{height:62vh;min-height:360px}
  .hint{display:none}
  .zoomctl{left:22px}
  .minimap{right:22px}
  #tip,#tip.left{position:fixed;left:0;right:0;bottom:0;top:auto;width:auto;max-height:52vh;border-radius:16px 16px 0 0;z-index:200}
  .grid{grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px}
}
</style>
</head>
<body>
<header class="top"><div class="wrap">
  <div>
    <h1>C109 購入カタログ</h1>
    <p class="sub">コミックマーケット109（2026/12/29–31）— 会場マップと購入候補の一覧</p>
  </div>
  <nav><a href="#map">会場マップ</a><a href="#list">購入候補一覧<b>__NITEMS__</b></a></nav>
</div></header>

<section id="map">
  <div class="bar"><div class="wrap">
    <div class="grp"><span class="lbl">ホール</span>
      <div class="seg hall" role="group" aria-label="ホール">__HALLBTNS__</div></div>
    <div class="grp"><span class="lbl">凡例</span>
      <div class="legend" role="group" aria-label="凡例（クリックで表示切替）">
        <button type="button" class="lg" data-layer="item" aria-pressed="true" title="クリックで表示/非表示"><i class="sw item"></i><span>購入候補</span><b></b></button>
        <button type="button" class="lg" data-layer="fav" aria-pressed="true" title="クリックで表示/非表示"><i class="sw fav"></i><span>お気に入り</span><b></b></button>
        <button type="button" class="lg" data-layer="hit" aria-pressed="true" title="説明文が趣味キーワードに合致したサークル。クリックで表示/非表示"><i class="sw hit"></i><span>趣味ヒット</span><b></b></button>
      </div></div>
    <button type="button" class="linkbtn" id="tolist" title="表示中の日付・ホールで一覧を絞り込む">このホールを一覧で ↓</button>
    <button type="button" class="linkbtn" id="fin" title="現在の買うリストを確定して書き出す">✓ 確定・書き出し</button>
  </div></div>

  <div class="wrap maps2">
    <div class="mpane">
      <h3 class="mtitle d3">3日目 <small>12/31（木）</small><b class="mcount" id="mc3"></b></h3>
      <div class="mapframe">
        <div class="mapscroll" id="ms3"><div class="sizer" id="sz3"><div class="canvas" id="cv3"></div></div></div>
        <div class="mapui zoomctl" aria-label="ズーム">
          <button type="button" id="zi3" title="拡大">＋</button>
          <button type="button" id="zo3" title="縮小">−</button>
          <button type="button" id="zf3" title="ホール全体を表示" style="font-size:.7rem">全体</button>
          <div class="zl" id="zl3">100%</div>
        </div>
        <div class="mapui hint">ドラッグで移動 · Ctrl+ホイールでズーム · スペースをクリックで詳細</div>
        <div class="mapui minimap" id="mm3" title="クリックで移動"><div class="mmcanvas" id="mmc3"></div><div class="viewport" id="vp3"></div></div>
      </div>
    </div>
  </div>
  <div id="tip" role="dialog" aria-label="スペース情報" hidden></div>
  <div id="finp" role="dialog" aria-label="買うリスト確定" hidden><div class="finbox">
    <div class="finhead"><b>買うリスト（確定）</b>
      <div class="finbtns">
        <button type="button" id="fintext">テキストをコピー</button>
        <button type="button" id="finjson">JSONダウンロード</button>
        <button type="button" id="finreset">変更をリセット</button>
        <button type="button" id="finclose">閉じる</button>
      </div></div>
    <div class="finlist" id="finlist"></div>
  </div></div>
</section>

<section id="list">
  <div class="wrap listhead"><h2>購入候補一覧</h2><span class="cnt" id="count"></span>
    <div class="grp sortgrp"><span class="lbl">並び順</span>
      <select id="sort">
        <option value="space">スペース順（会場の回り順）</option>
        <option value="pasc">価格が安い順</option>
        <option value="pdesc">価格が高い順</option>
        <option value="title">タイトル順</option>
        <option value="orig">登録順</option>
      </select></div></div>
  <div class="wrap chips" id="chips"><span class="lbl">ジャンル</span>__GENRECHIPS__<span class="chipsep"></span><span class="lbl">出典</span>__SRCCHIPS__</div>
  <div class="bar"><div class="wrap">
    <label class="search"><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/></svg>
      <input type="search" id="q" placeholder="タイトル・サークル・番号で検索" autocomplete="off"></label>
    <div class="grp"><span class="lbl">日付</span>
      <div class="seg" role="group" id="fday"><button type="button" data-fday="all" aria-pressed="false">すべて<b>__NITEMS__</b></button><button type="button" data-fday="2" aria-pressed="false">2日目<b>__NDAY2__</b></button><button type="button" data-fday="3" aria-pressed="true">3日目<b>__NDAY3__</b></button></div></div>
    <div class="grp"><span class="lbl">場所</span>
      <div class="seg" role="group" id="fplace"><button type="button" data-place="all" aria-pressed="true">すべて</button>__PLACEBTNS__</div></div>
    <button type="button" class="linkbtn" id="reset" hidden>条件をクリア</button>
  </div></div>
  <div class="wrap grid" id="grid">
__CARDS__
  </div>
</section>
<footer class="wrap">マップ: コミケWebカタログ（classic-webcatalog.circle.ms）公式タイル＋配置データ。詳細は report.md。</footer>

<script>
const MARKERS=__MARKERS__;
const HALLS=__HALLS__;
const SLOC=__SLOC__;
const CELLS=__CELLS__;
const HALLNAME=__HALLNAME__;
const DAYLABEL=__DAYLABEL__;
const TS=513,CW=60,CH=80,ZMAX=2.5;
const TYPELABEL={item:'購入候補',fav:'お気に入り',hit:'趣味ヒット'};
const $=s=>document.querySelector(s),$$=s=>[...document.querySelectorAll(s)];
const st={hall:'e123',layers:{item:true,fav:true,hit:true}};
const tip=$('#tip');
const mk=c=>{const d=document.createElement('div');d.className=c;return d};
const narrow=()=>innerWidth<=720;
function esc(s){return String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
function safeUrl(u){u=String(u||'').trim();return /^https?:\/\//i.test(u)?esc(u):''}
function fmtPrice(p){return typeof p==='number'?p.toLocaleString('ja-JP')+'円':(p||'')}
// セル座標 → 机番号
const LOC={};
for(const h in SLOC){const m=new Map();for(const [k,l] of Object.entries(SLOC[h]))m.set(l[0]+','+l[1],k);LOC[h]=m}
/* ---------- 手動編集（localStorageに保存） ---------- */
const EDIT=JSON.parse(localStorage.getItem('c109edit')||'{"del":[],"add":{}}');
EDIT.del=new Set(EDIT.del);
for(let i=MARKERS.length-1;i>=0;i--){const m=MARKERS[i];if(m.type==='item'&&EDIT.del.has(m.img||m.space))MARKERS.splice(i,1)}
for(const k in EDIT.add)MARKERS.push(EDIT.add[k]);
function renorm(){MARKERS.forEach((m,i)=>{m.i=i;m.pair=m.space.replace(/[ab]+$/,'')})}
renorm();
function saveEdit(){localStorage.setItem('c109edit',JSON.stringify({del:[...EDIT.del],add:EDIT.add}))}
let curM=null,curPair=null,curX=innerWidth/2;
function delItem(code){
  EDIT.del.add(code);
  for(let i=MARKERS.length-1;i>=0;i--){const m=MARKERS[i];if(m.type==='item'&&(m.img||m.space)===code)MARKERS.splice(i,1)}
  renorm();rmCard(code);
  saveEdit();updateCounts();renderAll(false);
}
function addSpace(M,sp,c){
  const wid=c&&c[5],l=SLOC[st.hall][sp.replace(/[ab]+$/,'')];
  const m={type:'item',title:c?c[0]:sp,circle:c?c[0]:'',price:'',img:wid?`wc_${wid}`:'',url:wid?`https://classic-webcatalog.circle.ms/Circle/${wid}`:'',day:M.day,hall:st.hall,space:sp,x:l?l[0]*60+30:0,y:l?l[1]*80+40:0,cats:['手動追加'],wid};
  EDIT.del.delete(m.img||m.space);EDIT.add[M.day+':'+sp]=m;MARKERS.push(m);renorm();
  saveEdit();updateCounts();renderAll(false);
}
const PRI={hit:0,fav:1,item:2};

/* ---------- map ---------- */
function makeMap(day){
  const M={day,ms:$('#ms'+day),sz:$('#sz'+day),cv:$('#cv'+day),
    mm:$('#mm'+day),mmc:$('#mmc'+day),vp:$('#vp'+day),
    scale:1,fit:1,W:0,H:0,MM:.05,hi:mk('hicell'),sel:mk('selcell'),ping:mk('ping')};
  const visible=()=>MARKERS.filter(m=>m.day===day&&m.hall===st.hall&&st.layers[m.type]);
  const tiles=extra=>{const d=HALLS[day+'_'+st.hall];let h='<div class="tiles">';
    for(let x=0;x<d.cols;x++)for(let y=0;y<d.rows;y++)
      h+=`<img class="tile" src="assets/map/Day${day}_${st.hall}/${x}-${y}.png" style="left:${x*TS}px;top:${y*TS}px;${extra}" draggable="false" alt="">`;
    return h+'</div>'};
  const computeFit=()=>{M.fit=Math.min(M.ms.clientWidth/M.W,M.ms.clientHeight/M.H)};
  const defaultScale=()=>narrow()?Math.min(1,Math.max(M.fit,M.ms.clientHeight/M.H)):M.fit;
  const applyScale=()=>{
    M.sz.style.width=M.W*M.scale+'px';M.sz.style.height=M.H*M.scale+'px';
    M.cv.style.transform=`scale(${M.scale})`;M.cv.style.setProperty('--inv',1/M.scale);
    M.mm.hidden=M.scale<=M.fit*1.03;
    $('#zl'+day).textContent=Math.round(M.scale*100)+'%'};
  const centerOn=(x,y,fx=.5,fy=.5)=>{
    const r=M.ms.getBoundingClientRect(),c=M.cv.getBoundingClientRect();
    M.ms.scrollLeft+=c.left+x*M.scale-(r.left+M.ms.clientWidth*fx);
    M.ms.scrollTop+=c.top+y*M.scale-(r.top+M.ms.clientHeight*fy)};
  const zoomTo=(ns,cx,cy)=>{
    const r=M.ms.getBoundingClientRect();
    if(cx==null){cx=r.left+M.ms.clientWidth/2;cy=r.top+M.ms.clientHeight/2}
    ns=Math.max(M.fit,Math.min(ZMAX,ns));
    const c0=M.cv.getBoundingClientRect(),px=(cx-c0.left)/M.scale,py=(cy-c0.top)/M.scale;
    M.scale=ns;applyScale();
    const c1=M.cv.getBoundingClientRect();
    M.ms.scrollLeft+=c1.left+px*ns-cx;M.ms.scrollTop+=c1.top+py*ns-cy;
    updVP()};
  const renderMini=()=>{
    M.MM=Math.min(200/M.W,170/M.H);
    let h=tiles(`width:${TS}px;height:${TS}px`);
    visible().forEach(m=>{
      const r=m.type==='hit'?22:40,c=m.type==='item'?'#ff3d81':(m.type==='fav'?'#3b82f6':'#ff9f43');
      h+=`<div style="position:absolute;left:${m.x-r}px;top:${m.y-r}px;width:${2*r}px;height:${2*r}px;border-radius:50%;background:${c}"></div>`});
    M.mmc.style.width=M.W+'px';M.mmc.style.height=M.H+'px';M.mmc.innerHTML=h;
    M.mmc.style.transform=`scale(${M.MM})`;
    M.mm.style.width=M.W*M.MM+'px';M.mm.style.height=M.H*M.MM+'px'};
  const updVP=()=>{
    const c=M.cv.getBoundingClientRect(),r=M.ms.getBoundingClientRect(),k=M.MM/M.scale;
    M.vp.style.left=(r.left-c.left)*k+'px';M.vp.style.top=(r.top-c.top)*k+'px';
    M.vp.style.width=M.ms.clientWidth*k+'px';M.vp.style.height=M.ms.clientHeight*k+'px'};
  M.centerOn=centerOn;M.zoomTo=zoomTo;
  M.recalc=()=>{computeFit();if(M.scale<M.fit){M.scale=M.fit;applyScale()}updVP()};
  M.render=function(resetView){
    const d=HALLS[day+'_'+st.hall];M.W=d.cols*TS;M.H=d.rows*TS;
    let h=tiles();
    visible().sort((a,b)=>PRI[a.type]-PRI[b.type]).forEach(m=>{
      h+=`<div class="pin ${m.type}" style="left:${m.x}px;top:${m.y}px" data-i="${m.i}" title="${esc(m.space+'  '+m.title)}"></div>`});
    M.cv.style.width=M.W+'px';M.cv.style.height=M.H+'px';
    M.cv.innerHTML=h;M.cv.append(M.hi,M.sel,M.ping);M.hi.style.display='none';
    renderMini();computeFit();
    if(resetView){closeTip();M.scale=defaultScale();applyScale();centerOn(M.W/2,M.H/2)}
    else{if(M.scale<M.fit)M.scale=M.fit;applyScale()}
    updVP()};

  M.ms.addEventListener('scroll',updVP,{passive:true});
  M.mm.addEventListener('click',e=>{const r=M.mm.getBoundingClientRect();centerOn((e.clientX-r.left)/M.MM,(e.clientY-r.top)/M.MM)});
  $('#zi'+day).onclick=()=>zoomTo(M.scale*1.5);
  $('#zo'+day).onclick=()=>zoomTo(M.scale/1.5);
  $('#zf'+day).onclick=()=>{zoomTo(M.fit);centerOn(M.W/2,M.H/2)};
  M.ms.addEventListener('wheel',e=>{if(!e.ctrlKey)return;e.preventDefault();zoomTo(M.scale*Math.exp(-e.deltaY*.01),e.clientX,e.clientY)},{passive:false});
  M.ms.addEventListener('dblclick',e=>{e.preventDefault();zoomTo(M.scale*2,e.clientX,e.clientY)});

  let drag=null,dragged=false;
  M.ms.addEventListener('pointerdown',e=>{if(e.pointerType!=='mouse'||e.button!==0)return;dragged=false;drag={x:e.clientX,y:e.clientY,l:M.ms.scrollLeft,t:M.ms.scrollTop}});
  addEventListener('pointermove',e=>{
    if(!drag)return;const dx=e.clientX-drag.x,dy=e.clientY-drag.y;
    if(!dragged&&Math.hypot(dx,dy)>4){dragged=true;M.ms.classList.add('dragging')}
    if(dragged){M.ms.scrollLeft=drag.l-dx;M.ms.scrollTop=drag.t-dy}});
  addEventListener('pointerup',()=>{drag=null;M.ms.classList.remove('dragging')});

  const cellAt=e=>{const r=M.cv.getBoundingClientRect();return [Math.floor((e.clientX-r.left)/M.scale/CW),Math.floor((e.clientY-r.top)/M.scale/CH)]};
  M.cv.addEventListener('mousemove',e=>{
    if(dragged)return;
    const [cx,cy]=cellAt(e),pair=LOC[st.hall].get(cx+','+cy);
    M.hi.style.display=pair?'block':'none';
    if(pair){M.hi.style.left=cx*CW+'px';M.hi.style.top=cy*CH+'px'}});
  M.cv.addEventListener('mouseleave',()=>M.hi.style.display='none');
  M.cv.addEventListener('click',e=>{
    if(dragged)return;
    const pin=e.target.closest('.pin');
    let pair;
    if(pin)pair=MARKERS[+pin.dataset.i].pair;
    else{const [cx,cy]=cellAt(e);pair=LOC[st.hall].get(cx+','+cy)}
    if(!pair){closeTip();return}
    openPair(M,pair,e.clientX)});
  return M;
}
const MAPS={'3':makeMap('3')};
addEventListener('resize',()=>{for(const m of Object.values(MAPS))m.recalc()});

/* ---------- info panel ---------- */
function linksHTML(c,wid){
  const L=[],id=c?c[5]:wid;
  if(id)L.push(`<a href="https://classic-webcatalog.circle.ms/Circle/${esc(id)}" target="_blank" rel="noopener">Webカタログ ↗</a>`);
  const x=c&&safeUrl(c[3]),w=c&&safeUrl(c[4]);
  if(x)L.push(`<a href="${x}" target="_blank" rel="noopener">X(Twitter) ↗</a>`);
  if(w&&w!==x)L.push(`<a href="${w}" target="_blank" rel="noopener">Webサイト ↗</a>`);
  return L.length?`<div class="links">${L.join('')}</div>`:'';
}
function itemRow(m){
  const u=safeUrl(m.url),hasCard=m.img&&document.getElementById('c-'+m.img);
  return `<div class="ir">${m.img?`<img src="assets/img/${esc(m.img)}.jpg" alt="" onerror="this.remove()">`:''}<div>
    <div class="ir-t">${esc(m.title)}</div><div class="ir-m">${esc(m.circle||'')}${m.price?' · '+esc(fmtPrice(m.price)):''}</div>
    <div class="ir-l">${u?`<a href="${u}" target="_blank" rel="noopener">商品ページ ↗</a>`:''}${hasCard?`<a href="#c-${esc(m.img)}" data-card="${esc(m.img)}">一覧のカードへ ↓</a>`:''}</div></div><button type="button" class="rmv" data-del="${esc(m.img||m.space)}" title="買うリストから外す">−</button></div>`;
}
function spaceSection(sp,c,list){
  const types=[...new Set(list.map(m=>m.type))].sort((a,b)=>PRI[b]-PRI[a]);
  let h=`<section class="tc"><div class="tc-head"><span class="sp">${esc(sp)}</span>${types.map(t=>`<span class="tag"><i class="sw ${t}"></i>${TYPELABEL[t]}</span>`).join('')}</div>`;
  const named=list.find(m=>m.type!=='item');
  h+=`<h4 class="tc-name">${esc(c?c[0]:(named?named.title:list[0]?.circle||'（サークル情報なし）'))}</h4>`;
  if(c&&c[1])h+=`<div class="tc-genre">${esc(c[1])}</div>`;
  if(c&&c[2])h+=`<p class="tc-desc">${esc(c[2])}</p>`;
  list.filter(m=>m.type==='fav').forEach(m=>h+=`<div class="note-row fav">お気に入り${m.memo?'：'+esc(m.memo):''}</div>`);
  list.filter(m=>m.type==='hit').forEach(m=>h+=`<div class="note-row hit">趣味ヒット：${esc(m.genre)}</div>`);
  const items=list.filter(m=>m.type==='item');
  if(items.length)h+=`<div class="tc-items"><div class="tc-lbl">購入候補 ${items.length}件</div>${items.map(itemRow).join('')}</div>`;
  else h+=`<button type="button" class="editbtn add" data-add="${esc(sp)}">＋ 買うリストに追加</button>`;
  const wid=(list.find(m=>m.wid)||{}).wid;
  return h+linksHTML(c,wid)+'</section>';
}
function openPair(M,pair,clientX){
  curM=M;curPair=pair;curX=clientX;
  const cells=CELLS[M.day+'_'+st.hall]||{};
  const here=MARKERS.filter(m=>m.day===M.day&&m.hall===st.hall&&m.pair===pair);
  const sps=['a','b'].map(ab=>pair+ab).filter(sp=>cells[sp]||here.some(m=>m.space===sp));
  let body=sps.map(sp=>spaceSection(sp,cells[sp],here.filter(m=>m.space===sp))).join('');
  if(!sps.length)body=`<section class="tc"><div class="tc-head"><span class="sp">${esc(pair)}</span></div><p class="empty">このスペースに配置されたサークルはありません。</p></section>`;
  tip.innerHTML=`<div class="tip-head"><span class="where">${M.day}日目 ${esc(DAYLABEL[M.day])} · ${esc(HALLNAME[st.hall])} · ${esc(pair)}</span><button type="button" class="tip-x" aria-label="閉じる">×</button></div><div class="tip-scroll">${body}</div>`;
  tip.classList.toggle('left',clientX>innerWidth/2);
  tip.hidden=false;tip.querySelector('.tip-scroll').scrollTop=0;
  for(const m of Object.values(MAPS))m.sel.style.display='none';
  const l=SLOC[st.hall][pair];
  if(l){M.sel.style.left=l[0]*CW+'px';M.sel.style.top=l[1]*CH+'px';M.sel.style.display='block'}
}
function closeTip(){tip.hidden=true;for(const m of Object.values(MAPS))m.sel.style.display='none'}
tip.addEventListener('click',e=>{
  if(e.target.closest('.tip-x'))return closeTip();
  const ad=e.target.closest('[data-add]');
  if(ad){const cells=CELLS[curM.day+'_'+st.hall]||{};addSpace(curM,ad.dataset.add,cells[ad.dataset.add]);openPair(curM,curPair,curX);return}
  const dl=e.target.closest('[data-del]');
  if(dl){delItem(dl.dataset.del);if(curM&&curPair)openPair(curM,curPair,curX);return}
  const a=e.target.closest('a[data-card]');
  if(a){e.preventDefault();showCard(a.dataset.card)}
});
addEventListener('keydown',e=>{if(e.key==='Escape'){closeTip();const f=$('#finp');if(f)f.hidden=true}});

/* ---------- controls ---------- */
function press(btns,on){btns.forEach(b=>b.setAttribute('aria-pressed',String(b===on)))}
function updateCounts(){
  const cnt=f=>MARKERS.filter(f).length;
  $$('.seg.hall button').forEach(b=>{
    const n2=cnt(m=>m.type==='item'&&m.day==='2'&&m.hall===b.dataset.hall);
    const n3=cnt(m=>m.type==='item'&&m.day==='3'&&m.hall===b.dataset.hall);
    b.querySelector('b').textContent=n2+n3;b.classList.toggle('zero',!(n2+n3));
    b.title=`${HALLNAME[b.dataset.hall]}：購入候補 2日目${n2}件・3日目${n3}件`});
  $$('.lg').forEach(b=>b.querySelector('b').textContent=cnt(m=>m.type===b.dataset.layer&&m.hall===st.hall));
  const mc2=$('#mc2');if(mc2)mc2.textContent='購入候補 '+cnt(m=>m.type==='item'&&m.day==='2'&&m.hall===st.hall)+'件';
  $('#mc3').textContent='購入候補 '+cnt(m=>m.type==='item'&&m.day==='3'&&m.hall===st.hall)+'件';
}
function renderAll(reset){for(const m of Object.values(MAPS))m.render(reset);updateCounts()}
function setHall(h){if(st.hall===h)return;st.hall=h;press($$('.seg.hall button'),$(`.seg.hall button[data-hall="${h}"]`));closeTip();renderAll(true)}
$$('.seg.hall button').forEach(b=>b.onclick=()=>setHall(b.dataset.hall));
$$('.lg').forEach(b=>b.onclick=()=>{
  const k=b.dataset.layer;st.layers[k]=!st.layers[k];b.setAttribute('aria-pressed',String(st.layers[k]));renderAll(false);
});
$('#tolist').onclick=()=>{
  lf.day='3';lf.place=st.hall;syncListUI();applyList();
  $('#list').scrollIntoView({behavior:'smooth'});
};

// 一覧カード → マップ
function jumpTo(card){
  const d=card.dataset,M=MAPS[d.sday];
  if(!M)return;
  if(d.hall!==st.hall)setHall(d.hall);
  M.ms.closest('.mpane').scrollIntoView({behavior:'smooth',block:'center'});
  if(M.scale<.7)M.zoomTo(1);
  M.centerOn(+d.x,+d.y,.5,narrow()?.22:.5);
  M.ping.style.left=d.x+'px';M.ping.style.top=d.y+'px';
  M.ping.classList.remove('on');void M.ping.offsetWidth;M.ping.classList.add('on');
  openPair(M,d.pair,innerWidth*.4);
}
function showCard(code){
  const c=document.getElementById('c-'+code);if(!c)return;
  if(c.hidden){lf.q='';lf.day='all';lf.place='all';lf.cat=null;syncListUI();applyList()}
  c.scrollIntoView({behavior:'smooth',block:'center'});
  c.classList.remove('flash');void c.offsetWidth;c.classList.add('flash');
}

/* ---------- list ---------- */
const grid=$('#grid'),cards=$$('.card');
function rmCard(code){const el=document.getElementById('c-'+code);if(!el)return;const ix=cards.indexOf(el);if(ix>=0)cards.splice(ix,1);el.remove()}
EDIT.del.forEach(rmCard);
grid.addEventListener('click',e=>{const d=e.target.closest('[data-del]');if(d){e.preventDefault();delItem(d.dataset.del)}});
const lf={q:'',day:'3',place:'all',cat:null,sort:'space'};
const pnum=c=>c.dataset.price===''?null:+c.dataset.price;
const SORTS={
  space:(a,b)=>a.dataset.so-b.dataset.so,
  pasc:(a,b)=>(pnum(a)??1e9)-(pnum(b)??1e9)||a.dataset.so-b.dataset.so,
  pdesc:(a,b)=>(pnum(b)??-1)-(pnum(a)??-1)||a.dataset.so-b.dataset.so,
  title:(a,b)=>a.querySelector('h3').textContent.localeCompare(b.querySelector('h3').textContent,'ja'),
  orig:(a,b)=>a.dataset.i-b.dataset.i,
};
function syncListUI(){
  $('#q').value=lf.q;$('#sort').value=lf.sort;
  $$('#fday button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.fday===lf.day)));
  $$('#fplace button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.place===lf.place)));
  $$('#chips .chip').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.c===lf.cat)));
  const act=[lf.q&&`「${lf.q}」`,lf.day!=='all'&&lf.day+'日目',lf.place!=='all'&&$(`#fplace [data-place="${lf.place}"]`).firstChild.textContent,lf.cat].filter(Boolean);
  $('#reset').hidden=!act.length;$('#reset').textContent=`${act.join('・')} ✕ クリア`;
}
function applyList(){
  const q=lf.q.normalize('NFKC').toLowerCase().trim().split(/\s+/).filter(Boolean);
  const vis=cards.filter(c=>{const d=c.dataset;
    return (lf.day==='all'||d.day===lf.day)&&(lf.place==='all'||d.hall===lf.place)
      &&(!lf.cat||d.cats.split('|').includes(lf.cat))&&q.every(w=>d.q.includes(w));
  }).sort(SORTS[lf.sort]);
  const out=[];
  if(lf.sort==='space'){
    const n={};vis.forEach(c=>n[c.dataset.g]=(n[c.dataset.g]||0)+1);
    let g=null;
    vis.forEach(c=>{if(c.dataset.g!==g){g=c.dataset.g;const h=document.createElement('div');h.className='ghead';
      h.innerHTML=`<span class="dd d${c.dataset.sday||''}"></span>${esc(g)}<b>${n[g]}件</b>`;out.push(h)}out.push(c)});
  }else out.push(...vis);
  if(!vis.length){const e=document.createElement('div');e.className='empty-list';e.textContent='条件に合う候補はありません';out.push(e)}
  cards.forEach(c=>c.hidden=true);vis.forEach(c=>c.hidden=false);
  grid.replaceChildren(...out,...cards.filter(c=>c.hidden));
  $('#count').textContent=vis.length===cards.length?`全 ${cards.length} 件`:`${vis.length} 件 / 全 ${cards.length} 件`;
}
let qt;
$('#q').addEventListener('input',e=>{clearTimeout(qt);qt=setTimeout(()=>{lf.q=e.target.value;syncListUI();applyList()},120)});
$('#sort').onchange=e=>{lf.sort=e.target.value;applyList()};
$$('#fday button').forEach(b=>b.onclick=()=>{lf.day=b.dataset.fday;syncListUI();applyList()});
$$('#fplace button').forEach(b=>b.onclick=()=>{lf.place=b.dataset.place;syncListUI();applyList()});
$$('#chips .chip').forEach(b=>b.onclick=()=>{lf.cat=lf.cat===b.dataset.c?null:b.dataset.c;syncListUI();applyList()});
$('#reset').onclick=()=>{Object.assign(lf,{q:'',day:'all',place:'all',cat:null});syncListUI();applyList()};
grid.addEventListener('click',e=>{const b=e.target.closest('[data-jump]');if(b)jumpTo(b.closest('.card'))});

/* ---------- 確定・書き出し ---------- */
const finp=$('#finp'),finlist=$('#finlist');
const pri=m=>(m.cats||[]).includes('最優先')?0:1;
const finalList=()=>MARKERS.filter(m=>m.type==='item')
  .sort((a,b)=>pri(a)-pri(b)||(a.day+a.hall+a.space).localeCompare(b.day+b.hall+b.space,'ja'));
$('#fin').onclick=()=>{
  const list=finalList();
  $('#finp b').textContent=`買うリスト（確定） ${list.length}件`;
  finlist.innerHTML=`<table><thead><tr><th>日</th><th>ホール</th><th>スペース</th><th>サークル</th><th>頒布物</th><th>価格</th></tr></thead><tbody>${
    list.map(m=>`<tr><td>${m.day}日目</td><td>${esc(HALLNAME[m.hall]||'')}</td><td>${esc(m.space)}</td><td>${esc(m.circle||'')}</td><td>${esc(m.title)}</td><td>${esc(fmtPrice(m.price))}</td></tr>`).join('')
  }</tbody></table>`;
  finp.hidden=false;
};
$('#finclose').onclick=()=>finp.hidden=true;
finp.addEventListener('click',e=>{if(e.target===finp)finp.hidden=true});
$('#fintext').onclick=()=>{
  const t=finalList().map(m=>`${m.day}日目 ${HALLNAME[m.hall]||''} ${m.space} | ${m.circle||''} | ${m.title} | ${fmtPrice(m.price)}`).join('\n');
  navigator.clipboard.writeText(t).then(()=>{$('#fintext').textContent='コピーしました'});
};
$('#finjson').onclick=()=>{
  const data={del:[...EDIT.del],add:Object.values(EDIT.add),
    items:finalList().map(m=>({code:m.img,day:m.day,hall:m.hall,space:m.space,circle:m.circle,title:m.title,price:m.price,url:m.url}))};
  const a=document.createElement('a');
  a.href=URL.createObjectURL(new Blob([JSON.stringify(data,null,1)],{type:'application/json'}));
  a.download='comiket-list.json';a.click();
};
$('#finreset').onclick=()=>{if(confirm('手動の追加・削除を全部リセットしますか？（確定前の状態に戻ります）')){localStorage.removeItem('c109edit');location.reload()}};

renderAll(true);syncListUI();applyList();
</script>
</body></html>'''

day_btns = ''.join(
    f'<button type="button" data-day="{d}" aria-pressed="{str(d == "3").lower()}">{d}日目 <small>{DAYLABEL[d]}</small></button>'
    for d in ['2', '3'])
hall_btns = ''.join(
    f'<button type="button" data-hall="{h}" aria-pressed="{str(h == "e123").lower()}">{HALLSHORT[h]}<b>0</b></button>'
    for h in HALL_ORDER)


def js(o):
    # </script> などでスクリプトが途切れないように
    return json.dumps(o, ensure_ascii=False).replace('</', '<\\/')


subs = {
    'NITEMS': str(len(items)), 'NDAY2': str(day_count['2']), 'NDAY3': str(day_count['3']),
    'DAYBTNS': day_btns, 'HALLBTNS': hall_btns, 'PLACEBTNS': place_btns,
    'GENRECHIPS': genre_chips, 'SRCCHIPS': src_chips, 'CARDS': '\n'.join(cards),
    'MARKERS': js(markers), 'HALLS': js(halls), 'SLOC': js(sloc), 'CELLS': js(cells),
    'HALLNAME': js(HALLNAME), 'DAYLABEL': js(DAYLABEL),
}
doc = re.sub(r'__([A-Z0-9]+)__', lambda m: subs[m.group(1)], TEMPLATE)
open(ROOT + '/index.html', 'w').write(doc)
print('written', len(items), 'cards,', len(markers), 'markers, size', os.path.getsize(ROOT + '/index.html'))
if unresolved:
    print('WARN: スペースを地図上で解決できなかった項目', len(unresolved), unresolved[:10])
