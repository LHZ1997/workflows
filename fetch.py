"""每天抓取中国相关新闻，生成 site/index.html（只用 Python 标准库）"""
import html, os, re, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime

def gnews(q, lang="en"):
    tail = {"en": "hl=en-US&gl=US&ceid=US:en", "zh": "hl=zh-CN&gl=CN&ceid=CN:zh-Hans"}[lang]
    return f"https://news.google.com/rss/search?q={urllib.parse.quote(q + ' when:2d')}&{tail}"

# 想增减来源，改这里即可
SOURCES = {
    "路透社": gnews("China site:reuters.com"),
    "美联社": gnews("China site:apnews.com"),
    "BBC 中文": "https://feeds.bbci.co.uk/zhongwen/simp/rss.xml",
    "联合早报": gnews("中国 site:zaobao.com.sg", "zh"),
}
BJ = timezone(timedelta(hours=8))

def parse(data, limit=20):
    items = []
    for it in ET.fromstring(data).iter("item"):
        title = (it.findtext("title") or "").strip()
        link = (it.findtext("link") or "").strip()
        if not title or not link.startswith("http"):
            continue
        try:
            when = parsedate_to_datetime(it.findtext("pubDate"))
        except (TypeError, ValueError):
            when = datetime(1970, 1, 1, tzinfo=timezone.utc)
        if it.find("source") is not None:  # Google News 标题末尾带媒体名
            title = re.sub(r"\s+-\s+[^-]+$", "", title)
        items.append((when, title, link))
    return sorted(items, reverse=True)[:limit]

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return parse(r.read())

def render(results):
    e = html.escape
    now = datetime.now(BJ)
    merged = sorted(((w, t, l, n) for n, items in results.items() for w, t, l in (items or [])), reverse=True)
    chips = '<button data-s="" aria-pressed="true">全部</button>' + "".join(
        f'<button data-s="{e(n)}" aria-pressed="false">{e(n)}</button>' for n in results)
    failed = "、".join(n for n, items in results.items() if items is None)
    note = f"<p>{e(failed)}本次抓取失败，其他来源正常。</p>" if failed else ""
    rows, last = "", None
    for w, t, l, n in merged:
        w = w.astimezone(BJ)
        if w.date() != last:
            if last: rows += "</section>"
            last = w.date()
            rows += f"<section><h2>{w:%m月%d日}</h2>"
        rows += (f'<a class="item" data-s="{e(n)}" href="{e(l)}" target="_blank" rel="noopener">'
                 f'<span>{e(t)}</span><small>{e(n)}　{w:%H:%M}</small></a>')
    if last: rows += "</section>"
    return f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>中国新闻日报</title>
<style>
:root{{color-scheme:light dark;--bg:#fff;--fg:#17212b;--mute:#66737f;--line:#e3e8ec;--accent:#1456a0}}
@media(prefers-color-scheme:dark){{:root{{--bg:#12171c;--fg:#e6eaee;--mute:#909ca7;--line:#29323a;--accent:#82b7f0}}}}
body{{margin:0 auto;max-width:42rem;padding:0 1.1rem 3rem;background:var(--bg);color:var(--fg);font:1.05rem/1.55 system-ui,"PingFang SC",sans-serif}}
h1{{font-size:1.5rem;margin:1.2rem 0 0}} p,small{{color:var(--mute);font-size:.82rem}} p{{margin:.2rem 0}}
.bar{{position:sticky;top:0;background:var(--bg);padding:.7rem 0;border-bottom:1px solid var(--line)}}
.chips{{display:flex;gap:.5rem;overflow-x:auto;margin-bottom:.6rem}}
button,input{{font:inherit;font-size:.9rem;border:1px solid var(--line);border-radius:2rem;background:none;color:inherit;padding:.4rem .9rem}}
button{{white-space:nowrap;cursor:pointer}} button[aria-pressed=true]{{background:var(--accent);border-color:var(--accent);color:var(--bg)}}
input{{width:100%;box-sizing:border-box;border-radius:.5rem}}
h2{{font-size:.9rem;color:var(--accent);margin:1.6rem 0 0}}
.item{{display:block;padding:.85rem 0;border-bottom:1px solid var(--line);color:inherit;text-decoration:none}}
.item span{{display:block}} .item:visited{{color:var(--mute)}} .item:hover span{{color:var(--accent)}}
[hidden]{{display:none!important}}
</style>
<header><h1>中国新闻日报</h1><p>更新于 {now:%m月%d日 %H:%M}（北京时间）</p>{note}</header>
<div class="bar"><div class="chips">{chips}</div><input type="search" placeholder="搜索标题" aria-label="搜索标题"></div>
<main>{rows}</main><p id="none" hidden>没有匹配的新闻，换个关键词或点“全部”。</p>
<script>
let src="";const q=document.querySelector("input"),bs=document.querySelectorAll("button");
function apply(){{const k=q.value.trim().toLowerCase();let c=0;
document.querySelectorAll(".item").forEach(a=>{{const ok=(!src||a.dataset.s===src)&&a.textContent.toLowerCase().includes(k);a.hidden=!ok;if(ok)c++}});
document.querySelectorAll("section").forEach(s=>s.hidden=!s.querySelector(".item:not([hidden])"));
document.getElementById("none").hidden=c>0}}
bs.forEach(b=>b.onclick=()=>{{src=b.dataset.s;bs.forEach(x=>x.setAttribute("aria-pressed",x===b));apply();scrollTo(0,0)}});
q.oninput=apply;
</script></html>"""

if __name__ == "__main__":
    results = {}
    for name, url in SOURCES.items():
        try:
            results[name] = fetch(url)
        except Exception as ex:
            print(name, "抓取失败:", ex)
            results[name] = None
    if not any(results.values()):
        raise SystemExit("所有来源都失败，保留昨天的页面")
    os.makedirs("site", exist_ok=True)
    with open("site/index.html", "w", encoding="utf-8") as f:
        f.write(render(results))
