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
    nav, body = "", ""
    for i, (name, items) in enumerate(results.items()):
        nav += f'<a href="#s{i}">{e(name)}</a>'
        if items is None:
            rows = "<p>这次抓取失败，请查看 Actions 运行日志。</p>"
        elif not items:
            rows = "<p>最近没有新内容。</p>"
        else:
            rows = "<ul>" + "".join(
                f'<li><a href="{e(l)}" target="_blank" rel="noopener">{e(t)}</a>'
                f'<time>{w.astimezone(BJ):%m月%d日 %H:%M}</time></li>' for w, t, l in items) + "</ul>"
        body += f'<section id="s{i}"><h2>{e(name)}</h2>{rows}</section>'
    now = datetime.now(BJ)
    return f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>中国新闻日报</title>
<style>
:root{{color-scheme:light dark;--bg:#f3f6f7;--fg:#14232b;--mute:#5d6f79;--link:#0b5c6b;--line:#cdd9de}}
@media(prefers-color-scheme:dark){{:root{{--bg:#101b21;--fg:#e3ecef;--mute:#93a7b0;--link:#7fc8d4;--line:#2b3d46}}}}
body{{margin:0 auto;max-width:44rem;padding:1.5rem 1rem;background:var(--bg);color:var(--fg);font:1rem/1.6 system-ui,sans-serif}}
h1{{font:700 2.2rem/1.2 "Songti SC",serif;margin:0}} h2{{border-bottom:3px solid var(--fg);margin-top:2.5rem}}
nav a{{margin-right:1rem}} a{{color:var(--link)}} ul{{list-style:none;padding:0}}
li{{padding:.6rem 0;border-bottom:1px solid var(--line)}} li a{{text-decoration:none;display:block}}
time,header p{{color:var(--mute);font-size:.85rem}}
</style>
<header><h1>中国新闻日报</h1><p>更新于 {now:%Y年%m月%d日 %H:%M}（北京时间）</p><nav>{nav}</nav></header>
{body}</html>"""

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
