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
# cells の1件: [サークル名, ジャンル, 説明文, X, Webサイト, WebカタログID, 執筆者名, pixiv]（後ろ2つは下で付け足す）
_extra = {}
# WCサークルの説明文（検索用）: code wc_{Id} → Description
_desc = {}
for _d in ('Day2', 'Day3'):
    try:
        for _c in json.load(open(f'{ROOT}/data/wc/circles_{_d}.json')):
            _desc[f'wc_{_c["Id"]}'] = _c.get('Description') or ''
            _extra[str(_c['Id'])] = [_c.get('Author') or '', _c.get('PixivUrl') or '']
    except FileNotFoundError:
        pass
for _k, _cs in cells.items():
    if _k.startswith('3_'):  # マップは3日目のみ
        for _c in _cs.values():
            _c += _extra.get(str(_c[5]), ['', ''])

HALL_ORDER = ['e123', 'e7', 's12', 'w12']
HALLNAME = {'e123': '東1・2・3', 'e7': '東7', 's12': '南1・2', 'w12': '西1・2'}
HALLSHORT = {'e123': '東123', 'e7': '東7', 's12': '南12', 'w12': '西12'}
DAYLABEL = {'2': '12/30（水）', '3': '12/31（木）'}

# 机番号（ア01 など）→ マップ上のセル位置
sloc = {}
for hall in HALL_ORDER:
    mc = json.load(open(f'{ROOT}/data/wc/mapdata/excel_{hall}.json'))['mapcsv']
    sloc[hall] = {r['space']: r['locate'] for r in mc if not r.get('isLocationLabel')}

# マーカーの机番号を配置データの表記にそろえる（'東Ｍ36ab' → 'M36ab'）。ずれているとポップアップで候補が引けない
unmatched = []
for m in markers:
    sp = m['space']
    if re.sub(r'[ab]+$', '', sp) not in sloc[m['hall']]:
        sp = re.sub(r'^[東西南](?=\D\d)', '', unicodedata.normalize('NFKC', sp).strip())
        if re.sub(r'[ab]+$', '', sp) in sloc[m['hall']]:
            m['space'] = sp
        else:
            unmatched.append(m['space'])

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
        # マップは3日目のみなので、2日目のカードは場所の表示だけにする
        loc = (f'<span class="loc"><b>{E(p["sp"])}</b><span>{HALLSHORT[hall]}</span></span>' if p['day'] != '3' else
               f'<button type="button" class="loc" data-jump title="会場マップでこの場所を表示">'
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
/* 色・寸法は公式 classic-webcatalog（header_gold / bundle / map.css）の実値に準拠 */
:root{
  --pink:#fc0087;--pink-d:#a10357;--pink-l:#ffe6f3;
  --gold:#d3c300;--gold-d:#a89400;--tab:#ffe0cb;--tab-ink:#d2621a;
  --blue:#1855cf;--cyan:#59d5db;--cyan-d:#3b989d;
  --bg:#f3f3f3;--inner:#f2f2f2;--line:#c8c8c8;--line2:#999;
  --ink:#333;--sub:#666;--mute:#707070;
  --d2:#ffd729;--d3:#ff6767;
  --e123:#87eef9;--e123d:#3dadbf;--e7:#abe073;--e7d:#547700;--s12:#db86b9;--s12d:#a85587;--w12:#f5e916;--w12d:#b29d22;
  --pin:#fc0087;--fav:#2f6fed;--hit:#ff9300;--sel:#1855cf;
}
*{box-sizing:border-box}
[hidden]{display:none!important}
html{scroll-behavior:smooth;scroll-padding-top:8px}
body{margin:0;background:var(--bg);color:var(--ink);font-family:"Hiragino Kaku Gothic ProN","Hiragino Sans",Meiryo,"Noto Sans JP",sans-serif;font-size:13px;line-height:1.5}
a{color:var(--blue)}
button,input,select{font:inherit;color:inherit}
button,select{cursor:pointer}
:focus-visible{outline:2px solid var(--blue);outline-offset:1px}
b{font-variant-numeric:tabular-nums}
.wrap{max-width:1200px;margin:0 auto;padding:0 15px}

/* 公式 .c-btn */
.c-btn{display:inline-block;vertical-align:middle;padding:9px 12px;line-height:1;text-align:center;text-decoration:none;white-space:nowrap;color:#fff;border:1px solid #666;border-radius:3px;background-color:#8a8a8a;background-image:linear-gradient(rgba(255,255,255,.17),rgba(0,0,0,.1))}
.c-btn:hover{filter:brightness(1.07)}
.c-btn--action{background-color:var(--pink);border-color:var(--pink-d);font-weight:700}
.c-btn--blue{background-color:var(--cyan);border-color:var(--cyan-d);color:#123c3f;font-weight:700}
.c-btn--silver{background-color:#fff;border-color:#858585;color:#3f3f3f}
.c-btn--mini{padding:6px 8px;font-size:12px}
.c-btn--e123,.c-btn--e7,.c-btn--s12,.c-btn--w12{color:#222}
.c-btn--e123{background-color:var(--e123);border-color:var(--e123d)}
.c-btn--e7{background-color:var(--e7);border-color:var(--e7d)}
.c-btn--s12{background-color:var(--s12);border-color:var(--s12d)}
.c-btn--w12{background-color:var(--w12);border-color:var(--w12d)}

/* header（ゴールド） */
.top{background:linear-gradient(#fffbe0,#f1e27a 55%,#e3cf3c);border-bottom:3px solid var(--gold-d)}
.top .wrap{display:flex;align-items:center;gap:16px;min-height:72px}
.top h1{margin:0;font-size:22px;line-height:1.2;color:#4a3f00}
.top .sub{margin:3px 0 0;font-size:12px;color:#5c5000}
.userstate{margin-left:auto;padding:7px 14px;border-radius:3px;background:#50d3d9;color:#0d3d40;font-size:11px;line-height:1.5;text-align:center;box-shadow:0 0 0 1px #fff,inset 3px 4px 5px rgba(5,1,1,.15)}
.userstate b{font-size:15px}

/* 本体＋タブナビ */
.base{max-width:1200px;margin:0 auto;background:#fff}
.tabnav{display:flex;gap:5px;padding:10px 10px 0;background:var(--tab)}
.tabnav>*{display:block;min-width:112px;padding:8px 12px 6px;border:0;border-bottom:4px solid #ff9f00;border-radius:3px 3px 0 0;background:#fff1e8;color:#b0561c;font-size:13px;font-weight:700;line-height:1.5;text-align:center;text-decoration:none;white-space:nowrap}
.tabnav>*:hover,.tabnav>.on{background:#fff;color:var(--tab-ink)}
.tabnav>[href="#list"]{border-color:#4a94c8}
.tabnav>#fin{border-color:var(--pink)}
.tabnav>.on{border-bottom-color:#fff!important}
.tabnav b{margin-left:4px;font-weight:400}
.sec{padding:18px 15px 22px}
.sec-title{margin:0;padding:8px 0 8px 10px;border-left:10px solid var(--pink);font-size:20px;font-weight:700;line-height:1}

/* 検索欄＋日付タブ */
.headrow{display:flex;flex-wrap:wrap;align-items:flex-end;justify-content:space-between;gap:10px 20px;margin-top:14px}
.searchbox{display:flex;align-items:center;gap:12px;padding-bottom:8px}
.searchbox>span{width:62px;color:var(--sub);font-size:12px;line-height:1.2}
.searchbox form,.search{display:flex}
.searchbox input,.search input{width:250px;height:32px;padding:5px 8px;border:1px solid var(--line);border-right:0;border-radius:3px 0 0 3px;background:#fff}
.sbtn{flex:none;display:grid;place-items:center;width:34px;height:32px;padding:0;border:1px solid var(--pink-d);border-radius:0 3px 3px 0;background:var(--pink);color:#fff}
.daytabs{display:flex;gap:5px}
.daytabs>*{min-width:91px;height:38px;padding:0 12px;border:0;border-radius:3px 3px 0 0;background:#b3b3b3;color:#fff;font-size:16px;font-weight:700;line-height:38px;text-align:center;white-space:nowrap}
.daytabs small,.daytabs b{margin-left:5px;font-size:11px;font-weight:400}
.daytabs>button:hover{background:#999}
.daytabs>[aria-pressed=true],.daytabs>.on{background:var(--inner)!important;color:var(--blue)}
.inner{padding:10px;background:var(--inner)}

/* ホール切替 */
.hallrow{display:flex;flex-wrap:wrap;align-items:center;gap:8px 14px;margin-bottom:10px}
.lbl{color:var(--sub);font-size:12px;white-space:nowrap}
.seg{display:inline-flex;flex-wrap:wrap;gap:6px}
.seg.hall button{min-width:104px;padding:10px 12px;font-size:14px;font-weight:700}
.seg.hall button b{margin-left:7px;padding:1px 7px;border-radius:9px;background:rgba(255,255,255,.75);font-size:11px}
.seg.hall button[aria-pressed=false]{opacity:.62}
.seg.hall button[aria-pressed=false]:hover{opacity:1}
.seg.hall button[aria-pressed=true]{box-shadow:0 0 0 2px #fff,0 0 0 4px var(--pink)}
#mc3{margin-left:auto;font-size:12px;font-weight:400;color:var(--sub)}

/* マップ */
.mapframe{position:relative}
.mapscroll{display:grid;overflow:auto;height:min(72vh,820px);padding-top:40px;min-height:420px;border:1px solid silver;background:#fff;cursor:grab;overscroll-behavior:contain;user-select:none;-webkit-user-select:none}
.mapscroll.dragging{cursor:grabbing}
.sizer{position:relative;margin:auto}
.canvas{position:absolute;left:0;top:0;transform-origin:0 0;--inv:1}
.canvas img.tile,.mmcanvas img.tile{position:absolute;width:513px;height:513px;display:block;pointer-events:none}
.tiles{position:absolute;inset:0;pointer-events:none}
.genre{position:absolute;left:0;top:0;z-index:3;pointer-events:none;fill:rgba(252,0,135,.2)}
.pin{position:absolute;transform:translate(-50%,-50%) scale(var(--inv));cursor:pointer}
.pin.item{width:17px;height:17px;border-radius:50%;background:var(--pin);border:2.5px solid #fff;box-shadow:0 0 0 1.5px rgba(0,0,0,.6),0 1px 4px rgba(0,0,0,.4);z-index:8}
.pin.fav{width:13px;height:13px;border-radius:2px;background:var(--fav);border:2px solid #fff;box-shadow:0 0 0 1.5px rgba(0,0,0,.55);transform:translate(-50%,-50%) scale(var(--inv)) rotate(45deg);z-index:7}
.pin.hit{width:10px;height:10px;border-radius:50%;background:var(--hit);border:1.5px solid #fff;box-shadow:0 0 0 1px rgba(0,0,0,.5);z-index:5}
.hicell,.selcell{position:absolute;z-index:4;width:60px;height:80px;display:none;pointer-events:none}
.hicell{border:calc(2px * var(--inv)) solid var(--pink);background:rgba(252,0,135,.14)}
.selcell{border:calc(3px * var(--inv)) solid var(--sel);background:rgba(24,85,207,.2)}
.ping{position:absolute;width:44px;height:44px;margin:-22px 0 0 -22px;border-radius:50%;border:4px solid var(--pink);z-index:9;pointer-events:none;transform:scale(var(--inv));display:none}
.ping.on{display:block;animation:ping 1.1s ease-out 3}
@keyframes ping{0%{opacity:1;transform:scale(calc(var(--inv)*.4))}100%{opacity:0;transform:scale(calc(var(--inv)*2.2))}}

/* 公式 .map-controller */
.mapctl{position:absolute;z-index:30;top:5px;left:10px;right:20px;display:flex;flex-wrap:wrap;gap:5px;pointer-events:none}
.mapctl>*{pointer-events:auto;display:inline-flex;align-items:center;justify-content:center;gap:5px;height:32px;padding:0 8px;border:0;border-radius:0;background:var(--pink);color:#fff;font-size:12px;line-height:32px;white-space:nowrap;box-shadow:0 0 3px #555;cursor:pointer}
.mapctl .sq{width:32px;padding:0;font-size:17px;font-weight:700}
.mapctl button:hover,.mapctl label:hover{background:#d90074}
.mapctl button:disabled{background:#7e0043;color:silver;box-shadow:none;cursor:default}
.mapctl .zl{min-width:46px;background:#fff;color:var(--pink);cursor:default}
.mapctl input{margin:0;accent-color:#fff}
.mapctl b{font-size:11px;font-weight:400}
.mapctl .fsonly,.mapframe .fsclose{display:none}
.sw{display:inline-block;flex:none;width:11px;height:11px;border-radius:50%;border:1.5px solid #fff;box-shadow:0 0 0 1px rgba(0,0,0,.45)}
.sw.item{background:var(--pin)}
.sw.fav{background:var(--fav);border-radius:2px;transform:rotate(45deg);width:10px;height:10px}
.sw.hit{background:var(--hit);width:10px;height:10px}
.minimap{position:absolute;z-index:29;top:44px;left:10px;border:2px solid var(--pink);background:#fff;overflow:hidden}
.mmbody{position:relative;overflow:hidden;cursor:pointer;touch-action:none}
.mmcanvas{position:relative;transform-origin:0 0}
.mmlabel{background:var(--pink);color:#fff;font-size:12px;text-align:center}
.viewport{position:absolute;border:1px solid silver;background:rgba(0,0,0,.4);pointer-events:none}
.hint{margin:6px 0 0;color:var(--sub);font-size:12px}
/* 全画面 */
.mapframe.full{position:fixed;inset:0;z-index:150;background:#fff}
.mapframe.full .mapscroll{height:100%;min-height:0;border:0}
.mapframe.full .mapctl{right:60px}
.mapframe.full .fsonly{display:inline-flex}
.mapframe.full #fs3{display:none}
.mapframe.full .fsclose{display:block;position:absolute;z-index:31;top:5px;right:20px;width:32px;height:32px;padding:0;border:0;background:var(--pink);color:#fff;font-size:18px;line-height:32px}

/* 公式 .m-areabox（ホール別ジャンル） */
.areabox{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:10px;margin-top:10px}
.area{background:#fff;padding-bottom:10px}
.area h4{margin:0;font-size:14px;font-weight:400}
.area h4 button{padding:3px 26px;border:0;background:var(--pink);color:#fff}
.area.e123 h4{background:rgba(135,238,249,.5)}.area.e7 h4{background:rgba(171,224,115,.5)}
.area.s12 h4{background:rgba(219,134,185,.5)}.area.w12 h4{background:rgba(239,221,0,.5)}
.area div{display:flex;flex-wrap:wrap;gap:8px;padding:10px 10px 0}
.area .c-btn{font-size:12px}
.area .c-btn[aria-pressed=true]{box-shadow:0 0 0 2px #fff,0 0 0 4px var(--pink)}

/* 公式 .md-modal（サークルダイアログ） */
#tip{position:fixed;z-index:200;top:84px;right:32px;width:min(460px,calc(100% - 64px));max-height:calc(100% - 108px);display:flex;flex-direction:column;border:2px solid var(--pink);background:#fff;box-shadow:0 4px 24px rgba(0,0,0,.45)}
#tip.left{right:auto;left:32px}
.tip-head{padding:7px 30px 7px 14px;background:var(--pink-l);color:#7a0042;font-size:12px}
.tip-x{position:absolute;z-index:1;top:-17px;right:-17px;width:34px;height:34px;padding:0;border:2px solid #fff;border-radius:50%;background:#333;color:#fff;font-size:18px;line-height:1;box-shadow:0 1px 5px rgba(0,0,0,.5)}
.tip-x:hover{background:var(--pink)}
.tip-scroll{overflow:auto;overscroll-behavior:contain;padding:0 18px 16px}
.tc{padding:16px 0}
.tc+.tc{border-top:1px solid var(--line)}
.tc-name{margin:0;padding-left:12px;border-left:5px solid var(--pink);font-size:20px;font-weight:700;line-height:1.35;overflow-wrap:anywhere}
.modal-cut{margin-top:12px;text-align:center}
.modal-cut img{max-width:161px;max-height:228px;border:1px solid var(--line)}
.md-btn{display:flex;flex-wrap:wrap;justify-content:center;gap:8px;margin:12px 0}
.md-btn .c-btn{min-width:170px}
.panel{display:grid;grid-template-columns:6.5em 1fr;gap:5px 10px;margin:0;align-items:center}
.panel dt{padding:3px 0;background:repeating-linear-gradient(135deg,#ececec 0 3px,#f7f7f7 3px 6px);font-size:12px;text-align:center}
.panel dd{margin:0;min-width:0;overflow-wrap:anywhere}
.panel .sp{font-size:15px}
.tag{display:inline-flex;align-items:center;gap:5px;margin-left:8px;font-size:11px;color:var(--sub);white-space:nowrap}
.fc{display:inline-block;width:16px;height:16px;margin-right:6px;border:1px solid rgba(0,0,0,.4);vertical-align:-3px}
.links{display:flex;flex-wrap:wrap;gap:4px 12px}
.tc-desc{margin:10px 0 0;padding:9px 10px;border:1px solid var(--line);background:#efefef;font-size:12px;line-height:1.7;white-space:pre-wrap;overflow-wrap:anywhere;max-height:11em;overflow:auto}
.tc .empty{margin:0;color:var(--sub)}
.tc-items{margin-top:12px}
.tc-lbl{padding:4px 8px;background:var(--gold);color:#2e2900;font-size:12px;font-weight:700}
.ir{display:flex;align-items:center;gap:10px;padding:8px;border:1px solid var(--line);border-top:0}
.ir>div{flex:1;min-width:0}
.ir img{width:52px;height:77px;object-fit:cover;flex:none;border:1px solid var(--line)}
.ir-t{font-weight:700;overflow-wrap:anywhere}
.ir-m{font-size:12px;color:var(--sub)}
.ir-l{display:flex;flex-wrap:wrap;gap:4px 12px;margin-top:3px;font-size:12px}

/* 一覧 */
#list{border-top:10px solid var(--bg)}
.sec-title .cnt{margin-left:10px;color:var(--pink);font-size:13px;font-weight:400}
.filter{padding:10px;background:var(--inner)}
.chips{display:flex;flex-wrap:wrap;align-items:center;gap:5px}
.chip{padding:4px 8px;border:1px solid var(--line);border-radius:3px;background:#fff;font-size:12px;line-height:1.3}
.chip b{margin-left:4px;color:var(--mute);font-size:11px;font-weight:400}
.chip:hover{border-color:var(--pink)}
.chip[aria-pressed=true]{background:var(--pink);border-color:var(--pink-d);color:#fff}
.chip[aria-pressed=true] b{color:#fff}
.chipsep{width:1px;align-self:stretch;margin:0 6px;background:var(--line)}
.bar{position:sticky;top:0;z-index:60;display:flex;flex-wrap:wrap;align-items:center;gap:8px 18px;padding:9px 10px;border-top:1px solid var(--line);border-bottom:2px solid var(--gold);background:var(--inner)}
.grp{display:flex;align-items:center;gap:7px;min-width:0}
.search input{width:220px}
#fplace button,.vsel button{padding:7px 9px;border:1px solid var(--line2);border-radius:3px;background:#fff;font-size:12px;line-height:1.2}
#fplace button b{margin-left:4px;color:var(--mute);font-size:11px;font-weight:400}
#fplace button:hover,.vsel button:hover{border-color:var(--pink)}
#fplace button[aria-pressed=true],.vsel button[aria-pressed=true]{background:var(--pink);border-color:var(--pink-d);color:#fff}
#fplace button[aria-pressed=true] b{color:#fff}
select{height:32px;padding:4px 6px;border:1px solid var(--line);border-radius:3px;background:#fff}
#reset{margin-left:auto}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(176px,1fr));gap:12px;padding-top:12px}
.ghead{grid-column:1/-1;display:flex;align-items:center;gap:10px;margin-top:8px;padding:6px 10px;background:var(--gold);color:#2e2900;font-size:14px;font-weight:700}
.ghead b{font-size:12px;font-weight:400}
.ghead .dd{width:10px;height:10px;border:1px solid #fff;background:var(--line2)}
.ghead .dd.d2{background:var(--d2)}.ghead .dd.d3{background:var(--d3)}
.empty-list{grid-column:1/-1;padding:40px 0;color:var(--sub);text-align:center}
.card{position:relative;display:flex;flex-direction:column;border:1px solid var(--line);background:#fff}
.card:hover{border-color:var(--pink);box-shadow:0 0 0 1px var(--pink)}
.card.flash{animation:flash 1.8s ease-out}
@keyframes flash{0%,50%{box-shadow:0 0 0 5px var(--pink)}100%{box-shadow:none}}
.card>.rmv{position:absolute;top:5px;right:5px;z-index:3;width:26px;height:26px;padding:0;border:1px solid #fff;border-radius:50%;background:rgba(0,0,0,.62);color:#fff;font-size:15px;line-height:1}
.card>.rmv:hover{background:var(--pink)}
.cover{position:relative;display:block;background:#efefef}
.cover img,.noimg{display:block;width:100%;aspect-ratio:800/1188;object-fit:cover}
.noimg{display:flex;align-items:center;justify-content:center;color:var(--mute);font-size:12px}
.day-badge{position:absolute;top:5px;left:5px;padding:2px 7px;border:1px solid #777;background:#fff;color:#222;font-size:11px;font-weight:700;line-height:1.3}
.day-badge.d2{background:var(--d2);border-color:#9c7735}.day-badge.d3{background:var(--d3);border-color:#b12525}
.body{display:flex;flex:1;flex-direction:column;gap:5px;min-width:0;padding:8px 9px 10px}
.loc{display:flex;align-items:center;gap:6px;width:100%;padding:4px 7px;border:1px solid var(--line2);border-radius:3px;background:#fff;color:#222;font-size:11px;text-align:left;white-space:nowrap}
.loc .sw{display:none}
.loc b{font-size:14px}
.loc .go{margin-left:auto}
[data-hall=e123]>.body .loc{background:var(--e123);border-color:var(--e123d)}
[data-hall=e7]>.body .loc{background:var(--e7);border-color:var(--e7d)}
[data-hall=s12]>.body .loc{background:var(--s12);border-color:var(--s12d)}
[data-hall=w12]>.body .loc{background:var(--w12);border-color:var(--w12d)}
button.loc:hover{filter:brightness(1.08)}
.loc.none{border-style:dashed;color:var(--sub);white-space:normal}
.body h3{margin:0;font-size:13px;line-height:1.45;overflow-wrap:anywhere}
.body h3 a{text-decoration:none}
.body h3 a:hover{text-decoration:underline}
.by,.note{margin:0;color:var(--sub);font-size:12px;overflow-wrap:anywhere}
.meta{display:flex;flex-wrap:wrap;align-items:center;gap:4px 8px}
.price{font-weight:700}
.stock{padding:0 6px;border:1px solid var(--line);color:var(--sub);font-size:11px}
.stock.ok{border-color:#547700;color:#456200}.stock.low{border-color:#d25200;color:#b34600}
.cats{display:flex;flex-wrap:wrap;gap:3px}
.cat{padding:0 6px;background:var(--tab);color:#7a3a0c;font-size:11px}
.cat.src{border:1px solid var(--line);background:#fff;color:var(--sub)}
/* 詳細表示（公式「サークル詳細」一覧風） */
.grid.rows{grid-template-columns:1fr;gap:6px}
.rows .card{flex-direction:row}
.rows .cover{flex:0 0 96px}
.rows .cover img,.rows .noimg{height:143px}
.rows .body{padding:9px 44px 9px 12px}
.rows .loc{width:auto;align-self:flex-start;gap:9px}
.rows .body h3{font-size:16px}

/* 確定・書き出し */
#finp{position:fixed;inset:0;z-index:300;display:flex;align-items:center;justify-content:center;background:rgba(0,0,0,.75)}
.finbox{display:flex;flex-direction:column;width:min(960px,94vw);max-height:86vh;border:2px solid var(--pink);background:#fff}
.finhead{display:flex;flex-wrap:wrap;align-items:center;gap:10px;padding:14px 16px}
.finhead>b{padding-left:12px;border-left:5px solid var(--pink);font-size:18px}
.finbtns{display:flex;flex-wrap:wrap;gap:6px;margin-left:auto}
.finlist{overflow:auto;padding:0 16px 16px}
.finlist table{width:100%;border-collapse:collapse;font-size:12px}
.finlist th{position:sticky;top:0;padding:6px 8px;background:var(--gold);color:#2e2900;text-align:left;white-space:nowrap}
.finlist td{padding:6px 8px;border:1px solid var(--line);white-space:nowrap}
.finlist td:nth-child(4),.finlist td:nth-child(5){white-space:normal}

footer{max-width:1200px;margin:0 auto;padding:16px 15px 40px;color:var(--sub);font-size:12px}

@media (max-width:720px){
  .wrap{padding:0 10px}.sec{padding:14px 8px 18px}.inner,.filter{padding:8px}
  .top .wrap{min-height:58px}.top h1{font-size:18px}.userstate{display:none}
  .tabnav{padding:8px 6px 0;gap:4px}
  .tabnav>*{flex:1 1 auto;min-width:0;padding:7px 4px 5px;font-size:12px}
  .sec-title{font-size:17px}
  .searchbox{flex:1 1 100%}.searchbox>span{display:none}.searchbox form{flex:1}.searchbox input{flex:1;width:auto;min-width:0}
  .searchbox input,.search input,select{font-size:16px}
  #map .seg.hall{display:grid;grid-template-columns:repeat(4,1fr);width:100%}
  .seg.hall button{min-width:0;padding:9px 2px;font-size:12px}.seg.hall button b{margin-left:3px;padding:1px 4px}
  .hallrow .lbl,#tolist{display:none}
  .mapframe:not(.full) .mapctl{position:static;margin-bottom:6px}
  .mapctl>*{height:34px;font-size:11px;padding:0 7px}
  .minimap{top:auto;bottom:10px}
  .mapscroll{height:58vh;min-height:340px}
  .mapframe:not(.full) .mapscroll{padding-top:0}
  .mapframe.full .mapscroll{padding-top:80px}
  .headrow .grp{flex-wrap:wrap}.headrow .grp .lbl{margin-left:0!important}
  .daytabs>*{min-width:0}
  .bar{position:static}
  .search{flex:1 1 100%}.search input{flex:1;width:auto;min-width:0}
  #tip,#tip.left{left:0;right:0;top:auto;bottom:0;width:auto;max-height:56vh;border-width:2px 0 0}
  .tip-x{right:8px}
  .grid{grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:8px}
}
</style>
</head>
<body>
<header class="top"><div class="wrap">
  <div>
    <h1>C109 購入カタログ</h1>
    <p class="sub">コミックマーケット109（2026/12/29–31）会場マップと購入候補の一覧</p>
  </div>
  <div class="userstate">買うリスト<br><b id="total">0</b> 件</div>
</div></header>

<div class="base">
<nav class="tabnav" aria-label="メニュー">
  <a href="#map" class="on">会場MAP</a>
  <a href="#list">購入候補一覧</a>
  <button type="button" id="fin" title="現在の買うリストを確定して書き出す">✓ 確定・書き出し</button>
</nav>

<section id="map" class="sec">
  <h2 class="sec-title">会場MAPからサークルを探そう！</h2>
  <div class="headrow">
    <div class="searchbox"><span>キーワードで検索</span>
      <form id="kwform" role="search"><input type="search" id="kw" placeholder="サークル名・タイトル・説明文など" aria-label="購入候補をキーワードで検索" autocomplete="off"><button class="sbtn" aria-label="検索">__SEARCHICON__</button></form></div>
    <div class="daytabs"><span class="on">3日目<small>12/31（木）</small></span></div>
  </div>
  <div class="inner mpane">
    <div class="hallrow"><span class="lbl">ホール：</span>
      <div class="seg hall" role="group" aria-label="ホール">__HALLBTNS__</div>
      <button type="button" class="c-btn c-btn--silver" id="tolist" title="表示中のホールで一覧を絞り込む">このホールを一覧で ↓</button>
      <b id="mc3"></b></div>
    <div class="mapframe" id="mf3">
      <div class="mapctl" role="group" aria-label="マップ操作">
        <button type="button" class="sq" id="zi3" title="拡大" aria-label="拡大">+</button>
        <button type="button" class="sq" id="zo3" title="縮小" aria-label="縮小">−</button>
        <button type="button" id="zf3" title="ホール全体を表示">全体</button>
        <span class="zl" id="zl3">100%</span>
        <label><input type="checkbox" id="mmt3" checked>ミニマップ</label>
        <label class="lg"><input type="checkbox" data-layer="item" checked><i class="sw item"></i>購入候補<b></b></label>
        <label class="lg"><input type="checkbox" data-layer="fav" checked><i class="sw fav"></i>お気に入り<b></b></label>
        <label class="lg" title="説明文が趣味キーワードに合致したサークル"><input type="checkbox" data-layer="hit" checked><i class="sw hit"></i>趣味ヒット<b></b></label>
        <button type="button" id="fs3">全画面で表示</button>
        <select class="fsonly" id="fshall" aria-label="ホール">__HALLOPTS__</select>
      </div>
      <button type="button" class="fsclose" id="fsx3" title="閉じる" aria-label="全画面を閉じる">×</button>
      <div class="mapscroll" id="ms3"><div class="sizer" id="sz3"><div class="canvas" id="cv3"></div></div></div>
      <div class="minimap" id="mmf3"><div class="mmbody" id="mm3" title="クリック・ドラッグで移動"><div class="mmcanvas" id="mmc3"></div><div class="viewport" id="vp3"></div></div><div class="mmlabel" id="mml3"></div></div>
    </div>
    <p class="hint">ドラッグで移動 ／ ダブルクリック・Ctrl＋ホイールで拡大 ／ スペースをクリックでサークル情報</p>
    <div class="areabox" id="areabox">__AREABOX__</div>
  </div>
  <div id="tip" role="dialog" aria-label="サークル情報" hidden></div>
  <div id="finp" role="dialog" aria-label="買うリスト確定" hidden><div class="finbox">
    <div class="finhead"><b>買うリスト（確定）</b>
      <div class="finbtns">
        <button type="button" class="c-btn c-btn--action" id="fintext">テキストをコピー</button>
        <button type="button" class="c-btn c-btn--blue" id="finjson">JSONダウンロード</button>
        <button type="button" class="c-btn" id="finreset">変更をリセット</button>
        <button type="button" class="c-btn c-btn--silver" id="finclose">閉じる</button>
      </div></div>
    <div class="finlist" id="finlist"></div>
  </div></div>
</section>

<section id="list" class="sec">
  <h2 class="sec-title">購入候補一覧<span class="cnt" id="count"></span></h2>
  <div class="headrow">
    <div class="grp" style="padding-bottom:8px"><span class="lbl">表示形式：</span>
      <div class="seg vsel" role="group" id="vsel" aria-label="表示形式"><button type="button" data-view="cut">カット</button><button type="button" data-view="rows">詳細</button></div>
      <label class="lbl" for="sort" style="margin-left:12px">並び順：</label>
      <select id="sort">
        <option value="space">スペース順（会場の回り順）</option>
        <option value="pasc">価格が安い順</option>
        <option value="pdesc">価格が高い順</option>
        <option value="title">タイトル順</option>
        <option value="orig">登録順</option>
      </select></div>
    <div class="daytabs" role="group" id="fday" aria-label="日付"><button type="button" data-fday="all" aria-pressed="false">ALL<b>__NITEMS__</b></button><button type="button" data-fday="2" aria-pressed="false">2日目<b>__NDAY2__</b></button><button type="button" data-fday="3" aria-pressed="true">3日目<b>__NDAY3__</b></button></div>
  </div>
  <div class="filter chips" id="chips"><span class="lbl">ジャンル：</span>__GENRECHIPS__<span class="chipsep"></span><span class="lbl">出典：</span>__SRCCHIPS__</div>
  <div class="bar">
    <label class="search"><input type="search" id="q" placeholder="タイトル・サークル・番号で検索" autocomplete="off"><span class="sbtn">__SEARCHICON__</span></label>
    <div class="grp"><span class="lbl">場所：</span>
      <div class="seg" role="group" id="fplace"><button type="button" data-place="all" aria-pressed="true">すべて</button>__PLACEBTNS__</div></div>
    <button type="button" class="c-btn c-btn--mini" id="reset" hidden>条件をクリア</button>
  </div>
  <div class="grid" id="grid">
__CARDS__
  </div>
</section>
</div>
<footer>マップ: コミケWebカタログ（classic-webcatalog.circle.ms）公式タイル＋配置データ。詳細は report.md。</footer>

<script>
const MARKERS=__MARKERS__;
const HALLS=__HALLS__;
const SLOC=__SLOC__;
const CELLS=__CELLS__;
const HALLNAME=__HALLNAME__;
const HALLSHORT=__HALLSHORT__;
const DAYLABEL=__DAYLABEL__;
const TS=513,CW=60,CH=80,ZMAX=2.5;
const TYPELABEL={item:'購入候補',fav:'お気に入り',hit:'趣味ヒット'};
const $=s=>document.querySelector(s),$$=s=>[...document.querySelectorAll(s)];
const st={hall:'e123',genre:null,layers:{item:true,fav:true,hit:true}};
// 表示設定（公式と同じくミニマップ・レイヤーのON/OFFを記憶）
const VIEW={mini:true,list:'cut',layers:{}};
try{Object.assign(VIEW,JSON.parse(localStorage.getItem('c109view')||'{}'))}catch(e){}
Object.assign(st.layers,VIEW.layers);
function saveView(){VIEW.layers=st.layers;localStorage.setItem('c109view',JSON.stringify(VIEW))}
const FAVCOLOR=['','#FF944A','#FF00FF','#FFF700','#00B54A','#00B5FF','#9C529C','#0000FF','#00FF00','#FF0000'];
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
for(const k in EDIT.add){const a=EDIT.add[k],c=a.img||a.space;
  if(!EDIT.del.has(c)&&!MARKERS.some(m=>m.type==='item'&&(m.img||m.space)===c))MARKERS.push(a)}
function renorm(){MARKERS.forEach((m,i)=>{m.i=i;m.pair=m.space.replace(/[ab]+$/,'')})}
renorm();
function saveEdit(){localStorage.setItem('c109edit',JSON.stringify({del:[...EDIT.del],add:EDIT.add}))}
let curM=null,curPair=null,curX=innerWidth/2;
function delItem(code){
  EDIT.del.add(code);
  for(const k in EDIT.add)if((EDIT.add[k].img||EDIT.add[k].space)===code)delete EDIT.add[k];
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
    mm:$('#mm'+day),mmf:$('#mmf'+day),mmc:$('#mmc'+day),vp:$('#vp'+day),
    scale:1,fit:1,W:0,H:0,MM:.05,hi:mk('hicell'),sel:mk('selcell'),ping:mk('ping')};
  const visible=()=>MARKERS.filter(m=>m.day===day&&m.hall===st.hall&&st.layers[m.type]);
  const tiles=extra=>{const d=HALLS[day+'_'+st.hall];let h='<div class="tiles">';
    for(let x=0;x<d.cols;x++)for(let y=0;y<d.rows;y++)
      h+=`<img class="tile" src="assets/map/Day${day}_${st.hall}/${x}-${y}.png" style="left:${x*TS}px;top:${y*TS}px;${extra}" draggable="false" alt="">`;
    return h+'</div>'};
  const viewH=()=>M.ms.clientHeight-parseFloat(getComputedStyle(M.ms).paddingTop); // 上部の操作バー分を除いた高さ
  const computeFit=()=>{M.fit=Math.min(M.ms.clientWidth/M.W,viewH()/M.H)};
  const defaultScale=()=>narrow()?Math.min(1,Math.max(M.fit,viewH()/M.H)):M.fit;
  const applyScale=()=>{
    M.sz.style.width=M.W*M.scale+'px';M.sz.style.height=M.H*M.scale+'px';
    M.cv.style.transform=`scale(${M.scale})`;M.cv.style.setProperty('--inv',1/M.scale);
    M.mmf.hidden=!VIEW.mini||M.scale<=M.fit*1.03;
    $('#zi'+day).disabled=M.scale>=ZMAX*.999;$('#zo'+day).disabled=M.scale<=M.fit*1.001;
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
    M.MM=narrow()?Math.min(130/M.W,110/M.H):Math.min(200/M.W,170/M.H);
    let h=tiles(`width:${TS}px;height:${TS}px`);
    visible().forEach(m=>{
      const r=m.type==='hit'?22:40,c=m.type==='item'?'#fc0087':(m.type==='fav'?'#2f6fed':'#ff9300');
      h+=`<div style="position:absolute;left:${m.x-r}px;top:${m.y-r}px;width:${2*r}px;height:${2*r}px;border-radius:50%;background:${c}"></div>`});
    M.mmc.style.width=M.W+'px';M.mmc.style.height=M.H+'px';M.mmc.innerHTML=h;
    M.mmc.style.transform=`scale(${M.MM})`;
    M.mm.style.width=M.W*M.MM+'px';M.mm.style.height=M.H*M.MM+'px';
    $('#mml'+day).textContent=`${day}日目 ${HALLNAME[st.hall]}`};
  const updVP=()=>{
    const c=M.cv.getBoundingClientRect(),r=M.ms.getBoundingClientRect(),k=M.MM/M.scale;
    M.vp.style.left=(r.left-c.left)*k+'px';M.vp.style.top=(r.top-c.top)*k+'px';
    M.vp.style.width=M.ms.clientWidth*k+'px';M.vp.style.height=M.ms.clientHeight*k+'px'};
  M.centerOn=centerOn;M.zoomTo=zoomTo;M.applyScale=applyScale;
  // ジャンルの配置範囲を塗る（公式の「ジャンル表示」相当）
  const genreCells=()=>{
    if(!st.genre)return [];
    const out=new Map(),cells=CELLS[day+'_'+st.hall]||{};
    for(const sp in cells)if(cells[sp][1]===st.genre){const p=sp.replace(/[ab]+$/,''),l=SLOC[st.hall][p];if(l)out.set(p,l)}
    return [...out.values()]};
  M.focusGenre=()=>{
    const ls=genreCells();if(!ls.length)return;
    const xs=ls.map(l=>l[0]),ys=ls.map(l=>l[1]);
    const x0=Math.min(...xs)*CW,x1=(Math.max(...xs)+1)*CW,y0=Math.min(...ys)*CH,y1=(Math.max(...ys)+1)*CH;
    zoomTo(Math.min(1,.94*M.ms.clientWidth/(x1-x0),.86*M.ms.clientHeight/(y1-y0)));
    centerOn((x0+x1)/2,(y0+y1)/2)};
  M.recalc=()=>{computeFit();if(M.scale<M.fit){M.scale=M.fit;applyScale()}updVP()};
  M.render=function(resetView){
    const d=HALLS[day+'_'+st.hall];M.W=d.cols*TS;M.H=d.rows*TS;
    let h=tiles();
    const gc=genreCells();
    if(gc.length)h+=`<svg class="genre" width="${M.W}" height="${M.H}"><path d="${gc.map(l=>`M${l[0]*CW} ${l[1]*CH}h${CW}v${CH}h-${CW}z`).join('')}"/></svg>`;
    visible().sort((a,b)=>PRI[a.type]-PRI[b.type]).forEach(m=>{
      h+=`<div class="pin ${m.type}" style="left:${m.x}px;top:${m.y}px" data-i="${m.i}" title="${esc(m.space+'  '+m.title)}"></div>`});
    M.cv.style.width=M.W+'px';M.cv.style.height=M.H+'px';
    M.cv.innerHTML=h;M.cv.append(M.hi,M.sel,M.ping);M.hi.style.display='none';M.ping.classList.remove('on');
    renderMini();computeFit();
    if(resetView){closeTip();M.scale=defaultScale();applyScale();centerOn(M.W/2,M.H/2)}
    else{if(M.scale<M.fit)M.scale=M.fit;applyScale()}
    updVP()};

  M.ms.addEventListener('scroll',updVP,{passive:true});
  const mmGo=e=>{const r=M.mm.getBoundingClientRect();centerOn((e.clientX-r.left)/M.MM,(e.clientY-r.top)/M.MM)};
  M.mm.addEventListener('pointerdown',e=>{e.preventDefault();M.mm.setPointerCapture(e.pointerId);mmGo(e)});
  M.mm.addEventListener('pointermove',e=>{if(M.mm.hasPointerCapture(e.pointerId))mmGo(e)});
  $('#zi'+day).onclick=()=>zoomTo(M.scale*1.5);
  $('#zo'+day).onclick=()=>zoomTo(M.scale/1.5);
  $('#zf'+day).onclick=()=>{zoomTo(M.fit);centerOn(M.W/2,M.H/2)};
  M.ms.addEventListener('wheel',e=>{if(!e.ctrlKey)return;e.preventDefault();zoomTo(M.scale*Math.exp(-e.deltaY*.01),e.clientX,e.clientY)},{passive:false});
  let clickT=null; // 公式同様、ダブルクリック（拡大）と区別するため少し待ってから開く
  M.ms.addEventListener('dblclick',e=>{e.preventDefault();clearTimeout(clickT);zoomTo(M.scale*2,e.clientX,e.clientY)});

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
    clearTimeout(clickT);
    if(dragged)return;
    const pin=e.target.closest('.pin');
    let pair;
    if(pin)pair=MARKERS[+pin.dataset.i].pair;
    else{const [cx,cy]=cellAt(e);pair=LOC[st.hall].get(cx+','+cy)}
    if(!pair){closeTip();return}
    const hall=st.hall;clickT=setTimeout(()=>{if(st.hall===hall)openPair(M,pair,e.clientX)},220)});
  return M;
}
const MAPS={'3':makeMap('3')};
addEventListener('resize',()=>{for(const m of Object.values(MAPS))m.recalc()});

/* ---------- info panel ---------- */
function linksHTML(c){
  const L=[],seen=new Set();
  [['X(Twitter)',c&&c[3]],['pixiv',c&&c[7]],['Webサイト',c&&c[4]]].forEach(([t,u])=>{
    u=safeUrl(u);if(u&&!seen.has(u)){seen.add(u);L.push(`<a href="${u}" target="_blank" rel="noopener">${t} ↗</a>`)}});
  return L.length?`<div class="links">${L.join('')}</div>`:'';
}
function itemRow(m,thumb){
  const u=safeUrl(m.url),hasCard=m.img&&document.getElementById('c-'+m.img);
  return `<div class="ir">${m.img&&thumb?`<img src="assets/img/${esc(m.img)}.jpg" alt="" onerror="this.remove()">`:''}<div>
    <div class="ir-t">${esc(m.title)}</div><div class="ir-m">${esc(m.circle||'')}${m.price?' · '+esc(fmtPrice(m.price)):''}</div>
    <div class="ir-l">${u?`<a href="${u}" target="_blank" rel="noopener">商品ページ ↗</a>`:''}${hasCard?`<a href="#c-${esc(m.img)}" data-card="${esc(m.img)}">一覧のカードへ ↓</a>`:''}</div></div><button type="button" class="c-btn c-btn--mini" data-del="${esc(m.img||m.space)}" title="買うリストから外す">− 外す</button></div>`;
}
// 公式 md-modal の構成（サークル名 → カット → ボタン → 配置情報/執筆者名… → 頒布物）
function spaceSection(M,sp,c,list){
  const types=[...new Set(list.map(m=>m.type))].sort((a,b)=>PRI[b]-PRI[a]);
  const named=list.find(m=>m.type!=='item'),items=list.filter(m=>m.type==='item');
  const wid=c?c[5]:(list.find(m=>m.wid)||{}).wid;
  let h=`<section class="tc"><h4 class="tc-name">${esc(c?c[0]:(named?named.title:list[0]?.circle||'（サークル情報なし）'))}</h4>`;
  if(items.length===1&&items[0].img)h+=`<div class="modal-cut"><img src="assets/img/${esc(items[0].img)}.jpg" alt="" onerror="this.parentNode.remove()"></div>`;
  h+='<div class="md-btn">';
  if(!items.length)h+=`<button type="button" class="c-btn c-btn--action" data-add="${esc(sp)}">＋ 買うリストに追加</button>`;
  if(wid)h+=`<a class="c-btn c-btn--blue" href="https://classic-webcatalog.circle.ms/Circle/${esc(wid)}" target="_blank" rel="noopener">サークルの詳細へ ↗</a>`;
  h+='</div><dl class="panel">';
  const row=(t,v)=>{if(v)h+=`<dt>${t}</dt><dd>${v}</dd>`};
  row('配置情報',`${esc(DAYLABEL[M.day])} ${esc(HALLSHORT[st.hall])} <b class="sp">${esc(sp)}</b>${types.map(t=>`<span class="tag"><i class="sw ${t}"></i>${TYPELABEL[t]}</span>`).join('')}`);
  row('執筆者名',c&&esc(c[6]));
  row('ジャンル',c&&esc(c[1]));
  row('リンク',linksHTML(c));
  list.filter(m=>m.type==='fav').forEach(m=>row('お気に入り',`<i class="fc" style="background:${FAVCOLOR[m.color]||'#fff'}"></i>${m.memo?esc(m.memo):'登録済み'}`));
  list.filter(m=>m.type==='hit').forEach(m=>row('趣味ヒット',esc(m.genre)));
  h+='</dl>';
  if(c&&c[2])h+=`<p class="tc-desc">${esc(c[2])}</p>`;
  if(items.length)h+=`<div class="tc-items"><div class="tc-lbl">頒布物（購入候補 ${items.length}件）</div>${items.map(m=>itemRow(m,items.length>1)).join('')}</div>`;
  return h+'</section>';
}
function openPair(M,pair,clientX){
  curM=M;curPair=pair;curX=clientX;
  const cells=CELLS[M.day+'_'+st.hall]||{};
  const here=MARKERS.filter(m=>m.day===M.day&&m.hall===st.hall&&m.pair===pair);
  const ca=cells[pair+'a'],cb=cells[pair+'b'];
  let sps,body;
  if(ca&&cb&&ca[0]===cb[0]&&ca[6]===cb[6]){ // 2スペース取りの同一サークルは1件にまとめる
    sps=[pair+'ab'];body=spaceSection(M,sps[0],ca,here);
  }else{
    const own=sp=>here.filter(m=>m.space===sp||(!/\d[ab]$/.test(m.space)&&sp.endsWith(ca||!cb?'a':'b')));
    sps=['a','b'].map(ab=>pair+ab).filter(sp=>cells[sp]||own(sp).length);
    body=sps.map(sp=>spaceSection(M,sp,cells[sp],own(sp))).join('');
  }
  if(!sps.length)body=`<section class="tc"><h4 class="tc-name">${esc(pair)}</h4><p class="empty">このスペースに配置されたサークルはありません。</p></section>`;
  tip.innerHTML=`<div class="tip-head">${M.day}日目 ${esc(DAYLABEL[M.day])} ／ ${esc(HALLNAME[st.hall])} ／ ${esc(pair)}</div><button type="button" class="tip-x" aria-label="閉じる">×</button><div class="tip-scroll">${body}</div>`;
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
  if(ad){const cells=CELLS[curM.day+'_'+st.hall]||{};addSpace(curM,ad.dataset.add,cells[ad.dataset.add.replace(/ab$/,'a')]);openPair(curM,curPair,curX);return}
  const dl=e.target.closest('[data-del]');
  if(dl){delItem(dl.dataset.del);if(curM&&curPair)openPair(curM,curPair,curX);return}
  const a=e.target.closest('a[data-card]');
  if(a){e.preventDefault();showCard(a.dataset.card)}
});
addEventListener('keydown',e=>{
  if(e.key!=='Escape')return;
  if(!$('#finp').hidden)$('#finp').hidden=true;
  else if(!tip.hidden)closeTip();
  else setFull(false)});

/* ---------- controls ---------- */
function updateCounts(){
  const cnt=f=>MARKERS.filter(f).length;
  // マップは3日目のみなので件数も3日目で数える
  const n3=(t,h)=>cnt(m=>m.type===t&&m.day==='3'&&m.hall===h);
  $$('.seg.hall button').forEach(b=>{
    const n=n3('item',b.dataset.hall);b.querySelector('b').textContent=n;
    b.title=`${HALLNAME[b.dataset.hall]}：購入候補 ${n}件`});
  $$('.lg').forEach(b=>b.querySelector('b').textContent=n3(b.querySelector('input').dataset.layer,st.hall));
  $('#mc3').textContent=`${HALLNAME[st.hall]}の購入候補 ${n3('item',st.hall)}件`;
  $('#total').textContent=cnt(m=>m.type==='item');
}
function renderAll(reset){for(const m of Object.values(MAPS))m.render(reset);updateCounts()}
function syncHallUI(){
  $$('.seg.hall button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.hall===st.hall)));
  $$('#areabox [data-genre]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.hall===st.hall&&b.dataset.genre===st.genre)));
  $('#fshall').value=st.hall;
}
function setHall(h,genre=null){
  if(st.hall===h&&st.genre===genre)return;
  const moved=st.hall!==h;st.hall=h;st.genre=genre;syncHallUI();
  if(moved)closeTip();
  renderAll(moved);
  if(genre)MAPS['3'].focusGenre();
}
$$('.seg.hall button').forEach(b=>b.onclick=()=>setHall(b.dataset.hall));
$('#fshall').onchange=e=>setHall(e.target.value);
$('#areabox').addEventListener('click',e=>{
  const b=e.target.closest('button');if(!b)return;
  const g=b.dataset.genre||null,off=g&&st.hall===b.dataset.hall&&st.genre===g;
  setHall(b.dataset.hall,off?null:g);
  if(!off)$('.mpane').scrollIntoView({behavior:'smooth',block:'start'});
});
$$('.lg input').forEach(b=>{b.checked=st.layers[b.dataset.layer];
  b.onchange=()=>{st.layers[b.dataset.layer]=b.checked;saveView();renderAll(false)}});
$('#mmt3').checked=VIEW.mini;
$('#mmt3').onchange=e=>{VIEW.mini=e.target.checked;saveView();MAPS['3'].applyScale()};
function setFull(on){
  const f=$('#mf3'),M=MAPS['3'];if(f.classList.contains('full')===on)return;
  const r=M.ms.getBoundingClientRect(),c=M.cv.getBoundingClientRect(),fit=M.scale<=M.fit*1.03;
  const x=(r.left+M.ms.clientWidth/2-c.left)/M.scale,y=(r.top+M.ms.clientHeight/2-c.top)/M.scale;
  f.classList.toggle('full',on);document.body.style.overflow=on?'hidden':'';
  M.recalc();if(fit)M.zoomTo(M.fit);else M.applyScale();M.centerOn(x,y);
}
$('#fs3').onclick=()=>setFull(true);
$('#fsx3').onclick=()=>setFull(false);
$('#kwform').onsubmit=e=>{e.preventDefault();
  Object.assign(lf,{q:$('#kw').value,day:'all',place:'all',cat:null});syncListUI();applyList();
  $('#list').scrollIntoView({behavior:'smooth'})};
new IntersectionObserver(es=>es.forEach(e=>{
  $('.tabnav [href="#list"]').classList.toggle('on',e.isIntersecting);
  $('.tabnav [href="#map"]').classList.toggle('on',!e.isIntersecting)}),{rootMargin:'0px 0px -60% 0px'}).observe($('#list'));
$('#tolist').onclick=()=>{
  lf.day='3';lf.place=st.hall;syncListUI();applyList();
  $('#list').scrollIntoView({behavior:'smooth'});
};

// 一覧カード → マップ
function jumpTo(card){
  const d=card.dataset,M=MAPS[d.sday];
  if(!M)return;
  setFull(false);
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
  setFull(false);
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
  $('#q').value=lf.q;$('#kw').value=lf.q;$('#sort').value=lf.sort;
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
function setView(v){VIEW.list=v;grid.classList.toggle('rows',v==='rows');$$('#vsel button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.view===v)))}
$$('#vsel button').forEach(b=>b.onclick=()=>{setView(b.dataset.view);saveView()});
setView(VIEW.list);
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

syncHallUI();renderAll(true);syncListUI();applyList();
</script>
</body></html>'''

hall_btns = ''.join(
    f'<button type="button" class="c-btn c-btn--{h}" data-hall="{h}" aria-pressed="{str(h == "e123").lower()}">{HALLSHORT[h]}<b>0</b></button>'
    for h in HALL_ORDER)

hall_opts = ''.join(f'<option value="{h}">{HALLSHORT[h]}</option>' for h in HALL_ORDER)
# ホール別ジャンルボタン（公式マップ下部と同じ構成。少数の飛び地ジャンルは公式同様に出さない）
areabox = ''
for h in HALL_ORDER:
    gs = [g for g, n in collections.Counter(c[1] for c in cells[f'3_{h}'].values()).most_common() if n >= 100]
    areabox += (f'<div class="area {h}"><h4><button type="button" data-hall="{h}">{HALLSHORT[h]}</button></h4><div>'
                + ''.join(f'<button type="button" class="c-btn c-btn--{h}" data-hall="{h}" data-genre="{E(g)}" aria-pressed="false">{E(g)}</button>' for g in gs)
                + '</div></div>')
search_icon = ('<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" aria-hidden="true">'
               '<circle cx="10" cy="10" r="7"/><path d="m21 21-6-6"/></svg>')


def js(o):
    # </script> などでスクリプトが途切れないように
    return json.dumps(o, ensure_ascii=False).replace('</', '<\\/')


subs = {
    'NITEMS': str(len(items)), 'NDAY2': str(day_count['2']), 'NDAY3': str(day_count['3']),
    'HALLBTNS': hall_btns, 'HALLOPTS': hall_opts, 'AREABOX': areabox, 'SEARCHICON': search_icon, 'PLACEBTNS': place_btns,
    'GENRECHIPS': genre_chips, 'SRCCHIPS': src_chips, 'CARDS': '\n'.join(cards),
    'MARKERS': js(markers), 'HALLS': js(halls), 'SLOC': js(sloc), 'CELLS': js(cells),
    'HALLNAME': js(HALLNAME), 'HALLSHORT': js(HALLSHORT), 'DAYLABEL': js(DAYLABEL),
}
doc = re.sub(r'__([A-Z0-9]+)__', lambda m: subs[m.group(1)], TEMPLATE)
open(ROOT + '/index.html', 'w').write(doc)
print('written', len(items), 'cards,', len(markers), 'markers, size', os.path.getsize(ROOT + '/index.html'))
if unmatched:
    print('WARN: 机番号が配置データにないマーカー', len(unmatched), unmatched[:10])
if unresolved:
    print('WARN: スペースを地図上で解決できなかった項目', len(unresolved), unresolved[:10])
