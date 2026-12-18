# -*- coding: utf-8 -*-
"""生成答题站首页 index.html。

规则：优先取「目录名 == 页面文件名（不含 .html）」的页面；没有时在该目录里
找带题库数组（const ALL / const bank）的 *题库.html，同样自动收录成一张课程卡。
所以以后加课程，把生成页按这个命名放好，跑一次本脚本（或跑 build_course_app.py
全量构建）首页就会多一张卡，不需要手改首页。

从页面自身提取信息，不维护第二份配置：
  题量 / 题型分布   <- const ALL = [...] 或 const bank = [...] 的 JSON
  作答记录键        <- const STORE_KEY = "..."（首页据此读各课进度）
  错题本键          <- const WRONG_KEY = "..."
  范围分档          <- const SCOPE_CN = {...} + 题目的 set 字段
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
COURSE_DIR = os.path.join(ROOT, 'courses')
OUT = os.path.join(ROOT, 'index.html')

TYPE_ORDER = ['单选题', '多选题', '判断题', '填空题', '计算题', '简答题']


def norm_type(t):
    t = str(t or '')
    m = re.match(r'^[（(]([^,，)）]+)', t)
    if m:
        t = m.group(1)
    return t.strip() or '其他'


def grab_json_after(src, names):
    """解析 const ALL = [...] / const bank = [...]，用 raw_decode 避免被题干里的括号干扰。"""
    dec = json.JSONDecoder()
    for name in names:
        m = re.search(r'const %s = \[' % name, src)
        if not m:
            continue
        idx = src.index('[', m.end() - 1)
        try:
            data, _ = dec.raw_decode(src[idx:])
        except Exception:
            continue
        if isinstance(data, list) and data:
            return data
    return None


def scan_page(html_path, course):
    src = open(html_path, encoding='utf-8').read()
    qs = grab_json_after(src, ['ALL', 'bank'])
    if not qs:
        return None

    h1 = re.search(r'<h1[^>]*>(.*?)</h1>', src, re.S)
    title = re.sub(r'<[^>]+>', '', h1.group(1)) if h1 else course
    title = re.sub(r'[^\u4e00-\u9fa5A-Za-z0-9·\-与.]', '', title).strip() or course

    types = {}
    for q in qs:
        t = norm_type(q.get('type'))
        types[t] = types.get(t, 0) + 1
    ordered = [(t, types[t]) for t in TYPE_ORDER if t in types]
    ordered += [(t, n) for t, n in types.items() if t not in TYPE_ORDER]

    # 范围分档：SCOPE_CN 给出中文名，题目的 set 给出题量
    scopes = []
    mcn = re.search(r'const SCOPE_CN = (\{.*?\});', src, re.S)
    if mcn:
        try:
            cn = json.loads(mcn.group(1))
        except Exception:
            cn = {}
        cnt = {}
        for q in qs:
            s = q.get('set')
            if s:
                cnt[s] = cnt.get(s, 0) + 1
        # 按页面里 SCOPE_CN 的定义顺序输出，不写死键名清单：
        # 以后新增范围（如 paper 随堂真题）只要页面带 SCOPE_CN，首页就自动跟上
        order = [k for k in cn if k != 'all']
        for key in order + [k for k in cnt if k not in order]:
            if key in cnt:
                scopes.append([cn.get(key, key), cnt[key]])

    keys = re.search(r'const STORE_KEY = "([^"]+)"', src)
    wkey = re.search(r'const WRONG_KEY = "([^"]+)"', src)
    skey = re.search(r'const STATS_KEY = "([^"]+)"', src)

    return {
        'name': title,
        'file': os.path.basename(html_path),
        'rel': 'courses/%s' % os.path.basename(html_path),
        'size': os.path.getsize(html_path),
        'mtime': os.path.getmtime(html_path),
        'total': len(qs),
        'types': ordered,
        'scopes': scopes,
        'ans_key': keys.group(1) if keys else '',
        'wrong_key': wkey.group(1) if wkey else '',
        'stats_key': skey.group(1) if skey else '',
        'has_book': 'data-tab="book"' in src,
        'has_scope': 'id="scopeBar"' in src,
    }


def scan():
    found = []
    if not os.path.isdir(COURSE_DIR):
        return found
    for f in sorted(os.listdir(COURSE_DIR)):
        if not f.endswith('.html'):
            continue
        page = os.path.join(COURSE_DIR, f)
        if not os.path.isfile(page):
            continue
        info = scan_page(page, f[:-5])
        if info:
            found.append(info)
    # 按题量降序（不用文件 mtime，保证任何机器、任何时间重建结果逐字节一致）
    found.sort(key=lambda x: (-x['total'], x['name']))
    return found


CSS = '''
:root{color-scheme:dark}
*{box-sizing:border-box}
button:focus-visible,a:focus-visible,input:focus-visible{outline:2px solid #7fb2ff;outline-offset:2px}
html[data-theme="light"] button:focus-visible,html[data-theme="light"] a:focus-visible,html[data-theme="light"] input:focus-visible{outline-color:#2563eb}
@media (prefers-reduced-motion:reduce){*,*::before,*::after{transition:none!important;animation:none!important}}
body{margin:0;padding:24px 20px 48px;background:#0f1419;color:#e3e9f0;
  font-family:system-ui,-apple-system,"Segoe UI","Microsoft YaHei",sans-serif;line-height:1.6}
.wrap{max-width:1120px;margin:0 auto}
header{position:relative;padding-right:92px;margin-bottom:6px}
h1{margin:0;font-size:26px;letter-spacing:.5px;color:#e3e9f0}
.sub{margin:6px 0 0;color:#93a1b3;font-size:14px}
.tags{display:flex;flex-wrap:wrap;gap:6px;margin:10px 0 0}
.tag{font-size:12px;line-height:1.5;padding:3px 10px;border-radius:999px;
  background:#1c2a44;color:#a9c7ff;border:1px solid #2b4470;white-space:nowrap}
.theme-btn{position:absolute;right:0;top:2px;padding:6px 12px;font-size:13px;border-radius:8px;cursor:pointer;
  background:#1b2430;color:#c3cedb;border:1px solid #2a3441}
.theme-btn:hover{background:#223042}
.stats{display:flex;flex-wrap:wrap;gap:10px;margin:18px 0 14px}
.stat{background:#161d26;border:1px solid #222c38;border-radius:10px;padding:10px 16px;min-width:120px}
.stat b{display:block;font-size:22px;color:#7fb2ff;font-variant-numeric:tabular-nums}
.stat span{font-size:12.5px;color:#93a1b3}
.tools{display:flex;align-items:center;gap:10px;margin:0 0 16px;flex-wrap:wrap}
input#q{flex:1 1 240px;min-width:0;padding:9px 12px;border-radius:9px;border:1px solid #2a3441;
  background:#0d1319;color:#e3e9f0;font-size:14px;outline:none}
input#q:focus{border-color:#2d6cdf}
input#q::placeholder{color:#6b7889}
.hint{font-size:13px;color:#93a1b3}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(420px,100%),1fr));gap:14px}
.course{display:block;padding:16px 18px;border-radius:12px;text-decoration:none;
  background:#161d26;border:1px solid #222c38;box-shadow:0 2px 10px #00000066;
  transition:border-color .15s,transform .15s,background .15s}
.course:hover{border-color:#2d6cdf;background:#1a2330;transform:translateY(-2px)}
.ctop{display:flex;align-items:baseline;gap:10px}
.cname{font-size:17px;font-weight:600;color:#e3e9f0;flex:1;min-width:0;
  overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.cnum{font-size:20px;font-weight:600;color:#7fb2ff;font-variant-numeric:tabular-nums;white-space:nowrap}
.cnum small{font-size:12px;color:#93a1b3;font-weight:400;margin-left:2px}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin:10px 0 0}
.chip{font-size:12px;padding:2px 8px;border-radius:999px;background:#243040;color:#b9c6d6}
.scopes{margin:10px 0 0;font-size:12.5px;color:#93a1b3;display:flex;flex-wrap:wrap;gap:2px 10px;line-height:1.5}
.scopes b{color:#a9c7ef;font-weight:600}
.prog{display:flex;align-items:center;gap:10px;margin:14px 0 0}
.bar{flex:1;height:6px;border-radius:999px;background:#243040;overflow:hidden}
.bar i{display:block;height:100%;width:0;background:#2d6cdf;border-radius:999px;transition:width .4s}
.ptxt{font-size:12.5px;color:#93a1b3;white-space:nowrap;font-variant-numeric:tabular-nums}
.ptxt.done{color:#7ee2ac}
.weak-line{margin:8px 0 0;font-size:12.5px;color:#f2c14e}
.cfoot{display:flex;gap:10px;margin:12px 0 0;font-size:12px;color:#6c7a8c}
.cfoot .path{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.cfoot .time{white-space:nowrap}
.empty{color:#93a1b3;padding:24px 2px}
footer{margin-top:26px;padding-top:14px;border-top:1px solid #222c38;
  font-size:12.5px;color:#6c7a8c;line-height:1.9}
footer code{background:#161d26;border:1px solid #222c38;border-radius:5px;padding:1px 5px;color:#a9c7ef}
html[data-theme="light"]{color-scheme:light}
html[data-theme="light"] body{background:#f4f6f8;color:#1f2937}
html[data-theme="light"] h1{color:#111827}
html[data-theme="light"] .tag{background:#eef4ff;color:#1d4ed8;border-color:#bfd4fb}
html[data-theme="light"] .sub,html[data-theme="light"] .hint,html[data-theme="light"] .scopes,
html[data-theme="light"] .ptxt,html[data-theme="light"] footer{color:#4b5563}
html[data-theme="light"] .theme-btn{background:#fff;color:#374151;border-color:#d1d5db}
html[data-theme="light"] .theme-btn:hover{background:#f3f4f6}
html[data-theme="light"] .stat,html[data-theme="light"] .course{background:#fff;border-color:#e2e8f0;
  box-shadow:0 2px 8px #00000012}
html[data-theme="light"] .stat b{color:#2563eb}
html[data-theme="light"] .cname{color:#111827}
html[data-theme="light"] .cnum{color:#2563eb}
html[data-theme="light"] .chip{background:#e8edf3;color:#374151}
html[data-theme="light"] input#q{background:#fff;color:#1f2937;border-color:#d1d5db}
html[data-theme="light"] input#q::placeholder{color:#9ca3af}
html[data-theme="light"] .scopes b{color:#1d4ed8}
html[data-theme="light"] .bar{background:#e2e8f0}
html[data-theme="light"] .bar i{background:#2563eb}
html[data-theme="light"] .course:hover{background:#f8fafc;border-color:#2563eb}
html[data-theme="light"] .cfoot{color:#6b7280}
html[data-theme="light"] .weak-line{color:#b45309}
html[data-theme="light"] footer{border-top-color:#e2e8f0}
html[data-theme="light"] footer code{background:#fff;border-color:#e2e8f0;color:#1d4ed8}
@media (max-width:620px){
  body{padding:16px 14px 32px}
  h1{font-size:21px}
  header{padding-right:54px}
  .sub-x{display:none}
  .theme-btn{padding:5px 9px}
  .stats{gap:8px}
  .stat{padding:8px 12px;min-width:0;flex:1 1 44%}
  .stat b{font-size:19px}
  .grid{grid-template-columns:1fr}
  .cname{font-size:15.5px}
  .cfoot{flex-direction:column;gap:2px}
}
'''

JS = '''
(function(){
  var fmt = function(n){ return n.toLocaleString('zh-CN'); };
  var cards = [].slice.call(document.querySelectorAll('.course'));
  var tot = {total:0, done:0, wrong:0, opened:0};
  cards.forEach(function(el){
    var total = parseInt(el.dataset.total,10) || 0;
    tot.total += total;
    var done = 0, wrong = 0;
    try {
      var raw = JSON.parse(localStorage.getItem(el.dataset.ansKey) || '{}') || {};
      Object.keys(raw).forEach(function(k){
        var v = raw[k];
        if (Array.isArray(v)) v = v.join('');
        if (String(v == null ? '' : v).trim()) done++;
      });
    } catch(e){}
    try {
      wrong = Object.keys(JSON.parse(localStorage.getItem(el.dataset.wrongKey) || '{}') || {}).length;
    } catch(e){}
    if (done > 0) tot.opened++;
    tot.done += done;
    tot.wrong += wrong;
    var pct = total ? Math.min(100, Math.round(done / total * 100)) : 0;
    el.querySelector('.bar i').style.width = pct + '%';
    var t = el.querySelector('.ptxt');
    if (done === 0) {
      t.textContent = '未开始';
    } else {
      t.textContent = '已答 ' + fmt(done) + '/' + fmt(total) + ' · ' + pct + '%' +
        (wrong ? ' · 错题 ' + wrong : '');
      if (pct >= 100) t.classList.add('done');
    }
    var wk = el.querySelector('.weak-line');
    if (wk && el.dataset.statsKey) {
      try {
        var st = JSON.parse(localStorage.getItem(el.dataset.statsKey) || 'null') || {};
        var best = null;
        Object.keys(st).forEach(function(k){
          var o = st[k];
          if (!o || !o.t) return;
          var p = o.r / o.t;
          if (!best || p < best.p || (p === best.p && o.t > best.t)) {
            best = {name: o.name || k, p: p, r: o.r, t: o.t};
          }
        });
        if (best) {
          wk.hidden = false;
          wk.textContent = '薄弱：' + best.name + ' · 正确率 ' + Math.round(best.p * 100) + '%（' + best.r + '/' + best.t + '）';
        }
      } catch(e){}
    }
  });
  var s = document.getElementById('stats');
  if (s) s.innerHTML =
    '<div class="stat"><b>' + cards.length + '</b><span>个题库</span></div>' +
    '<div class="stat"><b>' + fmt(tot.total) + '</b><span>道题目</span></div>' +
    '<div class="stat"><b>' + fmt(tot.done) + '</b><span>已作答</span></div>' +
    '<div class="stat"><b>' + fmt(tot.wrong) + '</b><span>错题待清</span></div>';

  var q = document.getElementById('q'), hint = document.getElementById('hint');
  if (q) q.oninput = function(){
    var kw = this.value.trim().toLowerCase();
    var n = 0;
    cards.forEach(function(el){
      var hit = !kw || el.dataset.search.indexOf(kw) >= 0;
      el.style.display = hit ? '' : 'none';
      if (hit) n++;
    });
    if (hint) hint.textContent = kw ? ('匹配 ' + n + ' / ' + cards.length + ' 门') : '按 / 搜索课程';
    var grid = document.getElementById('grid');
    var old = document.getElementById('noHit');
    if (!n && !old) {
      var p = document.createElement('p');
      p.id = 'noHit'; p.className = 'empty'; p.textContent = '没有匹配的课程，换个关键词。';
      grid.parentNode.insertBefore(p, grid.nextSibling);
    } else if (n && old) { old.remove(); }
  };
  if (q){
    q.addEventListener('keydown', function(e){
      if (e.key === 'Escape'){ if (this.value){ this.value = ''; this.oninput(); } this.blur(); }
      else if (e.key === 'Enter'){
        var first = cards.filter(function(el){ return el.style.display !== 'none'; })[0];
        if (first) first.click();
      }
    });
  }
  document.addEventListener('keydown', function(e){
    if (e.key === '/' && q && document.activeElement !== q && !/^(INPUT|TEXTAREA)$/.test((e.target && e.target.tagName) || '')){
      e.preventDefault(); q.focus(); q.select();
    }
  });
  if (hint) hint.textContent = '按 / 搜索课程';

  var btn = document.getElementById('themeBtn');
  if (btn) btn.onclick = function(){
    var next = document.documentElement.dataset.theme === 'light' ? 'dark' : 'light';
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem('theme_v1', next); } catch(e){}
    btn.textContent = next === 'light' ? '🌙 深色' : '☀ 浅色';
  };
  if (btn) btn.textContent = document.documentElement.dataset.theme === 'light' ? '🌙 深色' : '☀ 浅色';
  if ('serviceWorker' in navigator && /^https?:$/.test(location.protocol)) {
    try { navigator.serviceWorker.register('./sw.js').catch(function(){}); } catch(e){}
  }
})();
'''


def esc(s):
    return (str(s).replace('&', '&amp;').replace('<', '&lt;')
            .replace('>', '&gt;').replace('"', '&quot;'))


def card_html(c):
    chips = ''.join('<span class="chip">%s %d</span>' % (esc(t), n) for t, n in c['types'])
    if c['scopes']:
        sc = '<div class="scopes">范围：' + ' / '.join('<b>%s</b> %d' % (esc(n), v) for n, v in c['scopes']) + '</div>'
    else:
        sc = ''
    search = ' '.join([c['name'], c['rel']] + [t2 for t2, _ in c['types']]).lower()
    return '''<a class="course" href="%(rel)s" data-total="%(total)d" data-ans-key="%(ak)s"
   data-wrong-key="%(wk)s" data-stats-key="%(sk)s" data-search="%(search)s">
  <div class="ctop"><span class="cname">%(name)s</span><span class="cnum">%(total)d<small>题</small></span></div>
  <div class="chips">%(chips)s</div>
  %(sc)s
  <div class="prog"><div class="bar"><i></i></div><span class="ptxt">未开始</span></div>
  <div class="weak-line" hidden></div>
  <div class="cfoot"><span class="path">%(rel)s</span><span class="time">%(kb)d KB</span></div>
</a>''' % {
        'rel': esc(c['rel']), 'total': c['total'], 'ak': esc(c['ans_key']),
        'wk': esc(c['wrong_key']), 'sk': esc(c.get('stats_key', '')),
        'search': esc(search), 'name': esc(c['name']),
        'chips': chips, 'sc': sc, 'kb': max(1, round(c['size'] / 1024)),
    }


def build(out=OUT):
    courses = scan()
    if not courses:
        print('!! 未扫描到任何课程页，未生成首页')
        return 0
    total = sum(c['total'] for c in courses)
    cards = '\n'.join(card_html(c) for c in courses)
    html = '''<!DOCTYPE html>
<html lang="zh-CN" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="icon" href="data:image/svg+xml,%%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'%%3E%%3Ctext y='.9em' font-size='90'%%3E%%F0%%9F%%93%%9A%%3C/text%%3E%%3C/svg%%3E">
<meta name="theme-color" content="#0f1419">
<link rel="manifest" href="manifest.webmanifest">
<link rel="apple-touch-icon" href="icons/icon-192.png">
<meta name="keywords" content="大数据专业复习资料,大三上复习科目,离线答题站,刷题,答案册">
<meta name="description" content="大数据专业复习资料 · 大三上复习科目｜离线答题站：%d 个题库 · %d 道题，单文件离线刷题，含答案册、选项乱序、顺序刷题、全卷作答、随机抽卷、模拟考试、章节薄弱统计与错题本。">
<title>离线答题站 · 大数据专业复习资料 · 大三上复习科目</title>
<script>try{if(localStorage.getItem("theme_v1")==="light")document.documentElement.dataset.theme="light";}catch(e){}</script>
<style>%s</style>
</head>
<body>
<div class="wrap">
<header>
  <div>
    <h1>📚 离线答题站</h1>
    <p class="sub">%d 个题库 · %d 道题<span class="sub-x"> · 单文件离线，点卡片直接进入</span></p>
    <div class="tags" aria-label="内容标签"><span class="tag">大数据专业复习资料</span><span class="tag">大三上复习科目</span></div>
  </div>
  <button class="theme-btn" id="themeBtn">☀ 浅色</button>
</header>
<div class="stats" id="stats"></div>
<div class="tools">
  <input id="q" type="text" placeholder="过滤题库 / 题型（如 计算机网络、理论考试、判断）">
  <span class="hint" id="hint"></span>
</div>
<div class="grid" id="grid">
%s
</div>
<footer>
  作答记录、错题本存在本机浏览器里，换浏览器或清缓存会丢；每个题库的进度独立计数。<br>
  新增课程：把题库 JSON 放进 <code>builder/banks/</code> 并在 <code>builder/build_course_app.py</code> 的清单里登记，重跑后首页自动多一张卡。
</footer>
</div>
<script>%s</script>
</body>
</html>
''' % (len(courses), total, CSS, len(courses), total, cards, JS)
    open(out, 'w', encoding='utf-8').write(html)
    print('首页已生成:', out)
    for c in courses:
        print('  %-14s %4d 题  %s' % (c['name'], c['total'], c['rel']))
    print('  合计 %d 个题库 / %d 题，体积 %.1f KB' % (len(courses), total, os.path.getsize(out) / 1024))
    return len(courses)


if __name__ == '__main__':
    build()
