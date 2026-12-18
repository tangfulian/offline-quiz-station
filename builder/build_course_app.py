# -*- coding: utf-8 -*-
"""用现成的刷题页做模板，换题库后生成两门课的刷题页。"""
import json
import os
import re
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
TPL = os.path.join(HERE, 'template.html')
OUT_DIR = os.path.join(REPO, 'courses')

PATCHES = [
    # 这批题库的 type 是「单选题」这种裸写法，取不到题型时直接用它
    ("function qtype(q){ const m = TYPE_RE.exec(q.type || ''); return m ? m[1].trim() : ''; }",
     "function qtype(q){ const m = TYPE_RE.exec(q.type || ''); "
     "return m ? m[1].trim() : String(q.type || '').trim(); }"),
    # 没有分值信息，按每题 1 分计
    (r"function scoreOf(q){ const m = /,\s*([\d.]+)\s*分/.exec(q.type || ''); return m ? parseFloat(m[1]) : 0; }",
     r"function scoreOf(q){ const m = /,\s*([\d.]+)\s*分/.exec(q.type || ''); return m ? parseFloat(m[1]) : 1; }"),
    # 无答案的题：作答后判为「待自评」，不判错
    ('  if (v===undefined || (Array.isArray(v)?v.length===0:String(v).trim()==="")) return {st:"blank"};',
     '  if (v===undefined || (Array.isArray(v)?v.length===0:String(v).trim()==="")) return {st:"blank"};\n'
     '  if (!String(q.right_answer||"").trim()) return {st:"manual"};   '
     '// 题库没给答案，交给自己对照'),
    ('（无参考）', '（题库未给答案）'),
    # 多空填空：去掉答案里的 (1)(2) 编号，用户把所有空一次填入也能判对
    (r'    const variants = ref.split(/[;；]|\n(?=\(\d+\))/).map(normText).filter(Boolean);' + '\n'
     r'    if (variants.some(x=>x===u || (x.length>=2 && (u.includes(x)||x.includes(u))))) return {st:"right"};',
     r'    const variants = ref.split(/[;；]|\n(?=\(\d+\))/).map(s=>normText(s).replace(/^\(\d+\)/,"")).filter(Boolean);' + '\n'
     # 标了 multi_blank 的多空题：少填空不给判对，交自评，避免只填一个空也亮绿
     r'    if (q.multi_blank && variants.length>1 && !variants.every(x=>u.includes(x))) return {st:"manual"};' + '\n'
     r'    if (variants.length>1 && variants.every(x=>u.includes(x))) return {st:"right"};' + '\n'
     r'    if (variants.some(x=>x===u || (x.length>=2 && (u.includes(x)||x.includes(u))))) return {st:"right"};'),
    # 题干配图
    # 题干走 md()：教材原题带小问换行与转发表，纯文本会挤成一行、表格变成一串竖线
    ('<div class="q-title">${esc(item.title)}</div>',
     '<div class="q-title">${md(item.title)}</div>'
     '${(item.imgs||[]).map(s=>`<img class="qimg" src="${s}" alt="题目配图">`).join("")}${item.math?`<div class="mathwarn">⚠ 本题原文含 Word 公式，符号可能显示不全</div>`:""}'),
    ('<div class="q-title">${esc(q.title)}</div>',
     '<div class="q-title">${md(q.title)}</div>'
     '${(q.imgs||[]).map(s=>`<img class="qimg" src="${s}" alt="题目配图">`).join("")}${q.math?`<div class="mathwarn">⚠ 本题原文含 Word 公式，符号可能显示不全</div>`:""}'),
    # ---- 支持「计算题」：与简答一样是主观题，用大文本框 + 对照参考 ----
    ("const isShort = (t === '简答题');",
     "const isShort = (t === '简答题' || t === '计算题' || t === '综合论述题');"),
    ('const SEC_ORDER = ["单选题", "多选题", "判断题", "填空题", "简答题"];',
     'const SEC_ORDER = ["单选题", "多选题", "判断题", "填空题", "计算题", "简答题", "综合论述题"];'),
    ('const SEC_CN = {单选题:"一", 多选题:"二", 判断题:"三", 填空题:"四", 简答题:"五"};',
     'const SEC_CN = {单选题:"一", 多选题:"二", 判断题:"三", 填空题:"四", 计算题:"五", 简答题:"六", 综合论述题:"七"};'),
    ('    简答题: parseInt(document.getElementById("qShort").value, 10) || 0,',
     '    简答题: parseInt(document.getElementById("qShort").value, 10) || 0,\n'
     '    计算题: parseInt(document.getElementById("qCalc").value, 10) || 0,'),
    ('    <label>简答 <input id="qShort" type="number" value="4" min="0"></label>',
     '    <label>简答 <input id="qShort" type="number" value="4" min="0"></label>\n'
     '    <label>计算 <input id="qCalc" type="number" value="0" min="0"></label>'),
    ('const order = {单选题:0, 多选题:1, 判断题:2, 填空题:3, 简答题:4};',
     'const order = {单选题:0, 多选题:1, 判断题:2, 填空题:3, 计算题:4, 简答题:5, 综合论述题:6};'),
    # 抽卷：综合论述题与简答题共用「简答」配额（源卷两类各 4 道、各 20 分，题量太小不单独设框）
    ('  const byType = {};\n  bank.forEach(q=>{ const t = qtype(q); (byType[t] = byType[t] || []).push(q); });',
     '  const byType = {};\n'
     '  bank.forEach(q=>{ let t = qtype(q); if (t === "综合论述题") t = "简答题";'
     ' (byType[t] = byType[t] || []).push(q); });'),
    # ---- 卡片上显示所属章节（题库带了 chapter 字段才显示）----
    ('''    <div class="q-num">${esc(item.number)} · ${esc(t)} ${hasWrong(item.number)?"<span class='badge manual'>⚠ 错题</span>":""}</div>''',
     '''    <div class="q-num">${esc(item.number)} · ${esc(t)} ${item.chapter?`<span class="orig">${esc(item.chapter)}</span>`:""} ${hasWrong(item.number)?"<span class='badge manual'>⚠ 错题</span>":""}</div>'''),
    ('''<div class="q-num"><span>${esc(num)}</span><span class="badge">${esc(t)}</span>
        <span class="badge js-badge" data-idx="${idx}"></span></div>''',
     '''<div class="q-num"><span>${esc(num)}</span><span class="badge">${esc(t)}</span>${q.chapter?`<span class="orig">${esc(q.chapter)}</span>`:""}
        <span class="badge js-badge" data-idx="${idx}"></span></div>'''),
    ('''    <div class="q-num"><span>${idx+1}</span><span class="badge">${esc(t)}</span>
      <span class="badge js-ebadge" data-idx="${idx}"></span>''',
     '''    <div class="q-num"><span>${idx+1}</span><span class="badge">${esc(t)}</span>${q.chapter?`<span class="orig">${esc(q.chapter)}</span>`:""}
      <span class="badge js-ebadge" data-idx="${idx}"></span>'''),
    # ---- 查询支持按章节 / 来源检索，并给出命中数 ----
    ('''  const res = bank.filter(q => q.number===kw ||
     String(q.title).toLowerCase().includes(kw) ||
     (q.options||[]).some(o=>String(o).toLowerCase().includes(kw)));
  searchResult.innerHTML = res.length
    ? res.map(q=>renderCard(q,true)).join("")
    : "<p>没有找到匹配题目</p>";''',
     '''  const res = bank.filter(q => q.number===kw ||
     String(q.title).toLowerCase().includes(kw) ||
     String(q.chapter||'').toLowerCase().includes(kw) ||
     String(q.src||'').toLowerCase().includes(kw) ||
     (q.options||[]).some(o=>String(o).toLowerCase().includes(kw)));
  searchResult.innerHTML = res.length
    ? `<p class="info-text">匹配到 ${res.length} 题（支持按题号、题干、选项、章节名检索）</p>` + res.map(q=>renderCard(q,true)).join("")
    : "<p>没有找到匹配题目</p>";'''),
    # ---- 解析增强：围栏代码块 → <pre>、GFM 表格 → <table>、[[img:...]] → 解析配图 ----
    # 精讲稿有 650+ 行表格和 6 段对齐的位串，直接按 pre-line 显示会错行；公式已转纯文本，
    # 用行内代码包裹保持等宽。
    (r'''function md(t){
  let h = esc(t == null ? '' : t);
  h = h.replace(/^#{1,4}\s*(.+)$/gm, '<b>$1</b>');
  h = h.replace(/\*\*(.+?)\*\*/g, '<b>$1</b>');
  h = h.replace(/`([^`]+)`/g, '<code>$1</code>');
  return h;
}''',
     r'''function md(t){
  let h = esc(t == null ? '' : t);
  h = h.replace(/```[a-zA-Z]*\n([\s\S]*?)```/g, function(m, x){
    return '<pre class="mdc">' + x.replace(/\n+$/, '') + '</pre>';
  });
  h = h.replace(/(^[ \t]*\|.*\|[ \t]*\n[ \t]*\|[ \t]*:?-{2,}:?[ \t]*(\|[ \t]*:?-{2,}:?[ \t]*)*\|[ \t]*\n(?:[ \t]*\|.*\|[ \t]*(?:\n|$))+)/gm, mdTable);
  h = h.replace(/\[\[img:([^\]]+)\]\]/g, '<img class="qimg" src="$1" alt="解析配图">');
  // 公式：构建时已把 \\( ... \\) 换成 [[img:svg]] 或 [[gm:α]]，
  // 图片带 eq 类（深色主题靠 CSS 反色），单字符走斜体文本
  h = h.replace(/\[\[gm:([^\]]+)\]\]/g, '<i class="gm">$1</i>');
  h = h.replace(/\[\[eqimg:([^\]]+)\]\]/g, '<img class="eq" alt="" src="$1">');
  h = h.replace(/\[\[tex:([^\]]+)\]\]/g, '<code class="tex">$1</code>');
  h = h.replace(/^#{1,4}\s*(.+)$/gm, '<b>$1</b>');
  h = h.replace(/\*\*(.+?)\*\*/g, '<b>$1</b>');
  h = h.replace(/`([^`]+)`/g, '<code>$1</code>');
  return h;
}
function mdTable(m){
  const rows = m.replace(/\n+$/, '').split('\n').map(function(r){
    return r.replace(/^\s*\|/, '').replace(/\|\s*$/, '').split('|').map(function(c){ return c.trim(); });
  });
  const head = rows[0], body = rows.slice(2);
  let s = '<table class="mdt"><thead><tr>' + head.map(function(c){ return '<th>' + c + '</th>'; }).join('') + '</tr></thead><tbody>';
  s += body.map(function(r){ return '<tr>' + r.map(function(c){ return '<td>' + c + '</td>'; }).join('') + '</tr>'; }).join('');
  return s + '</tbody></table>';
}'''),
    # 判断题答案只有 A / B，看不到该判对还是错，顺手把选项文字补上
    ("""function prettyAnswer(q){
  const a = String(q.right_answer || '').trim();
  if (!a) return '';""",
     """function prettyAnswer(q){
  const a = String(q.right_answer || '').trim();
  if (!a) return '';
  if (qtype(q) === '判断题' && /^[AB]$/.test(a)){
    const o = (q.options || []).find(x => optLetter(x) === a);
    if (o) return a + '. ' + optBody(o).trim();
  }"""),
    # 选项正文走 md()：公式占位 [[eqimg:...]] / [[gm:α]] 只有 md 会换成图片
    ('<div class="opt"><b>${esc(optLetter(o))}.</b> ${esc(optBody(o))}</div>',
     '<div class="opt"><b>${esc(optLetter(o))}.</b> ${md(optBody(o))}</div>'),
    ('<b>${esc(L)}.</b> ${esc(optBody(o))}</label>',
     '<b>${esc(L)}.</b> ${md(optBody(o))}</label>'),
    # 解析里的四个增强标签单独上色，扫读时一眼分出「英文 / 例子 / 辨析 / 延伸」
    ("""  h = h.replace(/^#{1,4}\\s*(.+)$/gm, '<b>$1</b>');
  h = h.replace(/\\*\\*(.+?)\\*\\*/g, '<b>$1</b>');""",
     """  h = h.replace(/^#{1,4}\\s*(.+)$/gm, '<b>$1</b>');
  h = h.replace(/\\*\\*(英文|例子|辨析|延伸|记忆点)\\*\\*/g, '<span class="xtag">$1</span>');
  h = h.replace(/\\*\\*(.+?)\\*\\*/g, '<b>$1</b>');"""),
]


# ============ 「全题与全题答案」册（只给需要通读题库的课程开） ============
# 首个标签：按题型分节列出全部题目，题干、选项、标准答案直接显示，解析默认收起。
# 单选 / 多选 / 判断的正确项在选项行上标绿对勾，省去来回对答案。
# 只依赖工具段里的 md / esc / prettyAnswer / normAnswer / optLetter / optBody / qtype，
# 自己的分节顺序另存一份 BOOK_SEC，避免与文件后半段的 SEC_ORDER 抢执行顺序。
BOOK_PATCHES = [
    # 标签按钮：原「查询答案」并入本标签（搜索范围更广，能搜答案与解析），腾出的位置放答案册
    ('<button class="tab active" data-tab="search">🔍 查询答案</button>',
     '<button class="tab active" data-tab="book" id="tabBook">📕 全题与全题答案</button>'),
    # 面板本体
    ('<!-- 目录弹窗 -->',
     '''<div class="panel active" id="panel-book">
<div class="paper-bar">
  <div class="stat" id="bookStat">共 0 题</div>
  <select id="bookType"><option value="all">全部题型</option></select>
  <input id="bookSearch" type="text" placeholder="筛选题干 / 答案 / 题号">
  <label class="ab-switch"><input type="checkbox" id="bookMask"> 遮答案自测</label>
  <button class="secondary" id="bookExpandBtn">展开解析</button>
  <button class="secondary" id="bookFoldBtn">收起解析</button>
  <button class="secondary" id="bookPrintBtn">打印</button>
</div>
<div class="info-text">题干与标准答案直接显示，解析默认收起；点分节标题可折叠整节，搜索框输入题号可直接定位，勾「遮答案自测」后点题卡揭晓。</div>
<div id="bookWrap"></div>
<button class="ab-top" id="bookTopBtn" title="回到顶部">↑</button>
</div>

<!-- 目录弹窗 -->'''),
    # 逻辑
    ('// ========== 标签页 ==========',
     r'''// ========== 全题与全题答案 ==========
const BOOK_SEC = ["单选题", "多选题", "判断题", "填空题", "计算题", "简答题", "综合论述题"];
const BOOK_CN = ["一", "二", "三", "四", "五", "六", "七", "八"];
function bookAns(q){
  // 简答题答案本身是分点长文，prettyAnswer 会把它压成一整段（点号用全角空格接续），
  // 在答案册里这样不好读；简答题保留原换行，其余题型仍走紧凑格式
  if (qtype(q) === "简答题" || qtype(q) === "综合论述题") return String(q.right_answer || "").trim();
  return prettyAnswer(q);
}
function bookItemHTML(q){
  const t = qtype(q), key = normAnswer(q);
  const opts = (q.options||[]).map(o=>{
    const L = optLetter(o);
    const ok = L && key && String(key).indexOf(L) >= 0;
    return `<div class="ab-opt${ok?" ok":""}">${L?`<b>${esc(L)}.</b> `:""}${md(optBody(o))}</div>`;
  }).join("");
  const ex = String(q.explain||"").trim();
  return `<div class="ab-item" id="ab-${esc(q.number)}">
  <div class="ab-head"><span class="ab-no">题 ${esc(q.number)}</span><span class="badge">${esc(t)}</span>${q.chapter?`<span class="orig">${esc(q.chapter)}</span>`:""}${ex?`<button class="ab-exp-btn" type="button">解析</button>`:""}</div>
  <div class="ab-q">${md(q.title)}</div>
  ${(q.imgs||[]).map(s=>`<img class="qimg" src="${s}" alt="题目配图">`).join("")}${q.math?`<div class="mathwarn">⚠ 本题原文含 Word 公式，符号可能显示不全</div>`:""}
  ${opts?`<div class="ab-opts">${opts}</div>`:""}
  <div class="ab-ans"><b>答案</b>　${md(bookAns(q))||"（题库未给答案）"}</div>
  ${(q.ans_imgs||[]).map(s=>`<img class="qimg ai" src="${s}" alt="答案配图">`).join("")}
  ${ex?`<div class="ab-explain" hidden>${md(ex)}</div>`:""}
</div>`;
}
function renderBook(){
  const wrap = document.getElementById("bookWrap"); if (!wrap) return;
  const kwEl = document.getElementById("bookSearch"), tyEl = document.getElementById("bookType");
  const kw = normText(kwEl ? kwEl.value : "");
  const isNo = /^\d+$/.test(kw);
  const ty = tyEl ? tyEl.value : "all";
  const src = (typeof bank !== "undefined" && bank) ? bank : [];
  const hit = src.filter(q=>{
    if (ty !== "all" && qtype(q) !== ty) return false;
    if (!kw) return true;
    if (isNo && String(q.number) === kw) return true;
    const blob = normText([q.title, (q.options||[]).join(" "), q.right_answer, q.explain].join(" "));
    return blob.indexOf(kw) >= 0;
  });
  const groups = [];
  // 分节顺序：默认跟随题库里题型首次出现的顺序（题号连续、读起来顺）；
  // BOOK_SEC_FIRST 打开时（多门课合成一册）强制按标准题序，避免甲课没有的题型把乙课的节挤乱
  const order = [];
  if (typeof BOOK_SEC_FIRST !== "undefined" && BOOK_SEC_FIRST) BOOK_SEC.forEach(t=>order.push(t));
  src.forEach(q=>{ const t = qtype(q); if (order.indexOf(t) < 0) order.push(t); });
  BOOK_SEC.forEach(t=>{ if (order.indexOf(t) < 0) order.push(t); });
  order.forEach(t=>{ const arr = hit.filter(q=>qtype(q)===t); if (arr.length) groups.push([t, arr]); });
  const statEl = document.getElementById("bookStat");
  if (statEl) statEl.textContent = `共 ${src.length} 题` +
    (hit.length === src.length ? "" : ` · 筛出 ${hit.length} 题`);
  if (!hit.length){ wrap.innerHTML = '<p class="ab-empty">没有匹配的题目，换个关键词或切回「全部题型」。</p>'; return; }
  wrap.innerHTML = groups.map(([t, arr], i)=>
    `<div class="ab-sec">${BOOK_CN[i]||""}、${esc(t)}<span class="ab-count">${arr.length} 题 · 点击折叠</span></div>
<div class="ab-jump">${arr.map(q=>`<span data-goto="${esc(q.number)}">${esc(q.number)}</span>`).join("")}</div>
<div class="ab-body">${arr.map(q=>bookItemHTML(q)).join("")}</div>`
  ).join("");
  bookBind(wrap);
  const raw = kwEl ? kwEl.value.trim().toLowerCase() : "";
  bookHighlight(wrap, raw);
  if (wrap.classList.contains("masked"))
    wrap.querySelectorAll(".ab-item.revealed").forEach(x=>x.classList.remove("revealed"));
}
function bookBind(wrap){
  wrap.querySelectorAll(".ab-sec").forEach(h=>{
    h.onclick = ()=>{
      const jump = h.nextElementSibling, body = jump.nextElementSibling;
      const folded = body.style.display === "none";
      body.style.display = folded ? "" : "none";
      jump.style.display = folded ? "" : "none";
      h.classList.toggle("folded", !folded);
    };
  });
  wrap.querySelectorAll("[data-goto]").forEach(el=>{
    el.onclick = (e)=>{
      e.stopPropagation();
      const it = document.getElementById("ab-" + el.dataset.goto);
      if (it) it.scrollIntoView({block:"center", behavior:"smooth"});
    };
  });
  wrap.querySelectorAll(".ab-exp-btn").forEach(btn=>{
    btn.onclick = (e)=>{
      e.stopPropagation();
      const it = btn.closest(".ab-item"), ex = it.querySelector(".ab-explain");
      if (!ex) return;
      ex.hidden = !ex.hidden;
      btn.textContent = ex.hidden ? "解析" : "收起";
      btn.classList.toggle("on", !ex.hidden);
    };
  });
  wrap.querySelectorAll(".ab-item").forEach(it=>{
    it.onclick = (e)=>{
      if (!wrap.classList.contains("masked")) return;
      if (e.target.closest("button, a, .ab-jump")) return;
      it.classList.toggle("revealed");
    };
  });
}
// 搜索命中词标黄：只在文本节点上替换，不碰已生成的标签（题干里的表格、代码块不受影响）
function bookHighlight(root, kw){
  if (!kw || kw.length < 2 || /^\d+$/.test(kw)) return;
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
    acceptNode(n){
      if (!n.nodeValue.trim()) return NodeFilter.FILTER_REJECT;
      if (n.parentElement && n.parentElement.closest("button, .ab-sec, .ab-jump")) return NodeFilter.FILTER_REJECT;
      return NodeFilter.FILTER_ACCEPT;
    }
  });
  const nodes = [];
  while (walker.nextNode()) nodes.push(walker.currentNode);
  nodes.forEach(n=>{
    const v = n.nodeValue, low = v.toLowerCase();
    if (low.indexOf(kw) < 0) return;
    let i = low.indexOf(kw), last = 0;
    const holder = document.createElement("span");
    while (i >= 0){
      holder.appendChild(document.createTextNode(v.slice(last, i)));
      const m = document.createElement("mark");
      m.textContent = v.slice(i, i + kw.length);
      holder.appendChild(m);
      last = i + kw.length;
      i = low.indexOf(kw, last);
    }
    holder.appendChild(document.createTextNode(v.slice(last)));
    n.replaceWith(...holder.childNodes);
  });
}
function bookSetExp(open){
  document.querySelectorAll("#bookWrap .ab-item").forEach(it=>{
    const ex = it.querySelector(".ab-explain"), btn = it.querySelector(".ab-exp-btn");
    if (!ex) return;
    ex.hidden = !open;
    if (btn){ btn.textContent = open ? "收起" : "解析"; btn.classList.toggle("on", open); }
  });
}
function bookSetMask(on){
  const wrap = document.getElementById("bookWrap");
  wrap.classList.toggle("masked", on);
  if (on) wrap.querySelectorAll(".ab-item.revealed").forEach(x=>x.classList.remove("revealed"));
  const mk = document.getElementById("bookMask");
  if (mk) mk.checked = on;
}
(function initBook(){
  const sel = document.getElementById("bookType"); if (!sel) return;
  const cnt = {};
  (bank||[]).forEach(q=>{ const t = qtype(q); cnt[t] = (cnt[t]||0) + 1; });
  BOOK_SEC.forEach(t=>{
    if (!cnt[t]) return;
    const o = document.createElement("option");
    o.value = t; o.textContent = t + "（" + cnt[t] + "）";
    sel.appendChild(o);
  });
  const inp = document.getElementById("bookSearch");
  if (inp){
    // 每次按键都全量重建最多 550 张卡太浪费：120ms 防抖，回车立即生效，Esc 清空
    let timer = 0;
    inp.oninput = ()=>{ clearTimeout(timer); timer = setTimeout(renderBook, 120); };
    inp.addEventListener("keydown", e=>{
      if (e.key === "Enter"){ clearTimeout(timer); renderBook(); }
      else if (e.key === "Escape" && inp.value){ e.stopPropagation(); inp.value = ""; clearTimeout(timer); renderBook(); }
    });
  }
  sel.onchange = renderBook;
  const eb = document.getElementById("bookExpandBtn");
  if (eb) eb.onclick = ()=>bookSetExp(true);
  const fb = document.getElementById("bookFoldBtn");
  if (fb) fb.onclick = ()=>bookSetExp(false);
  const mk = document.getElementById("bookMask");
  if (mk) mk.onchange = ()=>bookSetMask(mk.checked);
  const pb = document.getElementById("bookPrintBtn");
  if (pb) pb.onclick = ()=>window.print();
  const tb = document.getElementById("bookTopBtn");
  if (tb){
    const syncTop = ()=>{
      const on = document.getElementById("panel-book").classList.contains("active") && window.scrollY > 400;
      tb.style.display = on ? "block" : "none";
    };
    window.addEventListener("scroll", syncTop, {passive:true});
    document.querySelectorAll(".tab").forEach(t=>t.addEventListener("click", ()=>setTimeout(syncTop, 20)));
    tb.onclick = ()=>{ window.scrollTo({top:0, behavior:"smooth"}); };
    syncTop();
  }
  renderBook();
})();

// ========== 标签页 =========='''),
]

BOOK_CSS = """<style id="book">
/* 全题与全题答案 */
#panel-book .paper-bar{position:static}
#panel-book .paper-bar input{flex:1 1 200px;min-width:160px}
#panel-book select{background:#0d1319;color:#e3e9f0;border:1px solid #2a3441;border-radius:8px;padding:9px 10px;font-size:14px}
.ab-sec{margin:20px 0 12px;padding:8px 12px;font-size:16px;font-weight:600;color:#8fb8ff;
  background:#1b2430;border-left:3px solid #2d6cdf;border-radius:0 8px 8px 0;cursor:pointer;user-select:none}
.ab-sec .ab-count{font-size:12px;font-weight:400;color:#6c7a8c;margin-left:10px}
.ab-sec.folded{opacity:.6}
.ab-item{background:#161d26;border:1px solid #222c38;border-radius:10px;padding:14px 16px;margin-bottom:12px;scroll-margin-top:14px}
.ab-head{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:9px}
.ab-no{background:#2d6cdf;color:#fff;border-radius:6px;padding:2px 9px;font-size:13px;font-weight:600}
.ab-q{white-space:pre-wrap;overflow-x:auto;line-height:1.68;color:#e3e9f0;margin-bottom:8px}
.ab-q table.mdt,.ab-explain table.mdt{border-collapse:collapse;margin:8px 0;font-size:13px;white-space:normal;color:#cfe0f5}
.ab-q table.mdt th,.ab-q table.mdt td,.ab-explain table.mdt th,.ab-explain table.mdt td{border:1px solid #2a3441;padding:4px 9px;text-align:left;vertical-align:top}
.ab-q table.mdt thead th,.ab-explain table.mdt thead th{background:#1b2430;color:#e3e9f0;font-weight:600}
.ab-opts{margin:2px 0 4px}
.ab-opt{padding:3px 0;line-height:1.55;color:#cfd9e5}
.ab-opt.ok{color:#7ee2ac;font-weight:600}
.ab-opt.ok::after{content:"  ✔";font-size:12px}
.ab-ans{margin-top:10px;padding:9px 12px;border-radius:8px;background:#123024;color:#7ee2ac;
  white-space:pre-wrap;line-height:1.62;overflow-x:auto}
.ab-ans b{color:#a7f0c4;margin-right:2px}
.ab-exp-btn{margin-left:auto;padding:3px 11px;font-size:12px;border-radius:999px;background:#1b2430;
  color:#8fb8ff;border:1px solid #2a3441;cursor:pointer;line-height:1.5}
.ab-exp-btn:hover{background:#223042}
.ab-exp-btn.on{background:#2d6cdf;border-color:#2d6cdf;color:#fff}
.ab-explain{margin-top:10px;padding:9px 12px;border-radius:8px;background:#132436;
  color:#a9c7ef;line-height:1.66;white-space:pre-wrap;overflow-x:auto}
.ab-explain[hidden]{display:none}
.ab-jump{display:flex;flex-wrap:wrap;gap:4px;margin:0 0 12px}
.ab-jump span{min-width:27px;height:24px;line-height:24px;text-align:center;padding:0 5px;border-radius:6px;
  background:#1b2430;color:#9cc7ff;font-size:12px;cursor:pointer;user-select:none}
.ab-jump span:hover{background:#263243}
.ab-switch{display:inline-flex;align-items:center;gap:5px;padding:8px 10px;border:1px solid #2a3441;
  border-radius:8px;background:#1b2430;color:#c3cedb;font-size:14px;cursor:pointer;user-select:none;white-space:nowrap;flex:0 0 auto}
.ab-switch input{accent-color:#2d6cdf;cursor:pointer;flex:0 0 auto!important;width:15px!important;min-width:0!important;height:15px;padding:0!important;margin:0}
/* 遮答案自测：答案块与正确项变灰遮住，点题卡揭开（position:relative 给遮罩提示定位用） */
.ab-ans{position:relative}
/* 答案配图属于答案内容：遮答案自测时一并隐藏，揭晓后显示 */
#bookWrap.masked .ab-item:not(.revealed) img.ai{display:none}
#bookWrap.masked .ab-item:not(.revealed) .ab-ans{background:#1b2430;color:transparent}
#bookWrap.masked .ab-item:not(.revealed) .ab-ans b{color:transparent}
#bookWrap.masked .ab-item:not(.revealed) .ab-ans::after{content:"点击题卡揭开答案";position:absolute;
  left:12px;top:50%;transform:translateY(-50%);color:#8a97a8;font-size:14px}
#bookWrap.masked .ab-item:not(.revealed) .ab-opt.ok{color:#cfd9e5;font-weight:400}
#bookWrap.masked .ab-item:not(.revealed) .ab-opt.ok::after{content:""}
#bookWrap.masked .ab-item:not(.revealed) .ab-exp-btn{visibility:hidden}
#bookWrap.masked .ab-item{cursor:pointer}
#bookWrap.masked .ab-item.revealed{box-shadow:0 0 0 1px #2d6cdf inset}
mark{background:#f2c14e;color:#1a1a1a;border-radius:3px;padding:0 2px}
.ab-explain pre.mdc{background:#0d1319;border:1px solid #2a3441;border-radius:6px;padding:9px 10px;margin:8px 0;overflow:auto;white-space:pre;font-family:Consolas,"Courier New",monospace;font-size:12.5px;line-height:1.55;color:#cfe3ff}
.ab-empty{color:#93a1b3;padding:24px 4px}
.ab-top{position:fixed;right:26px;bottom:26px;z-index:60;width:44px;height:44px;border-radius:50%;
  border:none;background:#2d6cdf;color:#fff;font-size:20px;line-height:1;display:none;
  box-shadow:0 4px 14px #00000080;cursor:pointer}
.ab-top:hover{background:#3b7cf0}
@media print{
  body{background:#fff;color:#000;max-width:none}
  .tabs,.paper-bar,#panel-book .info-text,.modal-wrap,.scope-bar,.ab-top{display:none!important}
  .panel:not(.active){display:none!important}
  .ab-item{border:1px solid #bbb;background:#fff;color:#000;box-shadow:none;break-inside:avoid}
  .ab-q,.ab-opt,.ab-explain{color:#000}
  .xtag{color:#000}
  .ab-sec{color:#000;background:#eee;border-left-color:#666}
  .ab-ans{background:#f2f2f2;color:#000;border:1px solid #bbb}
  .ab-jump,.ab-exp-btn{display:none!important}
  .ab-explain{margin-top:8px;padding:0;background:none;border:0}
  /* 打印时强制露出答案：遮答案自测只用于屏幕 */
  #bookWrap.masked .ab-item .ab-ans{background:#f2f2f2!important;color:#000!important}
  #bookWrap.masked .ab-item .ab-ans b{color:#000!important}
  #bookWrap.masked .ab-item .ab-ans::after{content:none!important;display:none!important}
  #bookWrap.masked .ab-item .ab-opt.ok{color:#000!important;font-weight:700}
  #bookWrap.masked .ab-item .ab-opt.ok::after{content:"  ✔"!important}
  mark{background:none;color:#000;text-decoration:underline}
}
/* 窄屏：标签单行横向滑动，工具栏收起次要按钮，首屏留给题目 */
@media (max-width:600px){
  body{padding:12px}
  header{margin-bottom:12px}
  header h1{font-size:19px;margin-bottom:8px}
  #bankInfo{font-size:12px;line-height:1.5;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
  .tabs{flex-wrap:nowrap;overflow-x:auto;padding-bottom:4px;scrollbar-width:none;-webkit-overflow-scrolling:touch}
  .tabs::-webkit-scrollbar{display:none}
  .tab{flex:0 0 auto;padding:8px 12px;font-size:14px}
  #panel-book .paper-bar{gap:6px;padding:10px}
  #panel-book .paper-bar .stat{flex:0 0 auto;font-size:14px;margin-right:0}
  #panel-book .paper-bar input{flex:1 1 100%;min-width:0}
  #bookExpandBtn,#bookFoldBtn{display:none}
  #panel-book .info-text{display:none}
  /* 手机的竖向空间最金贵：范围说明整段收掉，范围按钮改为单行横滑 */
  .scope-hint{display:none}
  .scope-bar{flex-wrap:nowrap;overflow-x:auto;padding:9px 10px;margin-bottom:12px}
  .scope-title{flex:0 0 auto}
  .scope-btn{flex:0 0 auto}
  .ab-switch{flex:0 0 auto}
  /* 手机上 157 个胶囊能铺十几行，把题目挤出首屏；限两行内滚，触摸滚动足够自然 */
  .ab-jump{max-height:56px;overflow-y:auto;scrollbar-width:thin}
  .ab-jump span{min-width:24px;height:22px;line-height:22px;font-size:11px}
  .ab-q,.ab-opt,.ab-ans,.ab-explain{font-size:15px}
}
/* 宽屏：答案册放宽到 1040 并整体居中，其余面板保持 900 的聚焦宽度 */
@media (min-width:1160px){
  body{max-width:1040px}
  .panel{max-width:900px;margin-left:auto;margin-right:auto}
  #panel-book{max-width:1040px}
}
</style>"""


# ============ 界面整合（随 book 一起开）：去掉重复的「查询答案」入口、加明暗主题 ============
# 「查询答案」能做的（按题号/关键词看题与答案）答案册都能做，且搜索范围多覆盖答案与解析，
# 两个入口并存只会让人先选一次。删掉后首屏直接落在答案册。
UI_PATCHES = [
    # 查询面板整体移除
    ('''<div class="panel active" id="panel-search">
<div class="search-area">
<input id="searchInput" placeholder="输入题号或者关键词">
<button id="searchBtn">搜索</button>
</div>
<div id="searchResult"></div>
</div>

''', ''),
    # 明暗切换按钮（放在标题同行右侧）
    ('<h1>📚 离线题库</h1>',
     '<h1>📚 离线题库</h1><button class="theme-btn" id="themeBtn" type="button">☀ 浅色</button>'),
    # 主题逻辑
    ('// ========== 标签页 ==========',
     '''// ========== 明暗主题 ==========
(function initTheme(){
  const KEY = "theme_v1", btn = document.getElementById("themeBtn");
  const set = t=>{
    document.documentElement.dataset.theme = t;
    try{ localStorage.setItem(KEY, t); }catch(e){}
    if (btn) btn.textContent = t === "light" ? "🌙 暗色" : "☀ 浅色";
  };
  let cur = "dark";
  try{ cur = localStorage.getItem(KEY) || "dark"; }catch(e){}
  set(cur);
  if (btn) btn.onclick = ()=>set(document.documentElement.dataset.theme === "light" ? "dark" : "light");
})();

// ========== 标签页 =========='''),
]

# 首帧就定主题，避免浅色用户每次加载闪一下暗色
PRE_THEME = ('<script>try{if(localStorage.getItem("theme_v1")==="light")'
             'document.documentElement.dataset.theme="light";}catch(e){}</script>')

UI_CSS = """<style id="ui">
header{position:relative}
.theme-btn{position:absolute;right:0;top:2px;padding:6px 12px;font-size:13px;border-radius:8px;
  background:#1b2430;color:#c3cedb;border:1px solid #2a3441;cursor:pointer}
.theme-btn:hover{background:#223042}
.home-link{display:inline-block;margin-bottom:4px;font-size:13px;color:#93a1b3;
  text-decoration:none;border-bottom:1px solid transparent}
.home-link:hover{color:#7fb2ff;border-bottom-color:#2d6cdf}
.course-tags{display:flex;flex-wrap:wrap;gap:6px;margin:2px 0 10px}
.tag{font-size:12px;line-height:1.5;padding:2px 10px;border-radius:999px;
  background:#1c2a44;color:#a9c7ff;border:1px solid #2b4470;white-space:nowrap}
@media print{.course-tags{display:none}}
</style>"""

# 各课程页回首页的入口：从 index.html 点进来后能一跳回去换课
HOME_LINK = ('<header>\n<h1>',
             '<header>\n<a class="home-link" href="../index.html">← 全部课程</a>\n<h1>')

# ============ 功能扩展：模拟考试 / 章节薄弱统计 / 题目纠错 / PWA ============
# 题目纠错按钮跳转到这个仓库的 Issue 新建页；换仓库名改这里即可
ISSUE_REPO = 'tangfulian/offline-quiz-station'

MANIFEST_TAGS = ('<link rel="manifest" href="../manifest.webmanifest">\n'
                 '<link rel="apple-touch-icon" href="../icons/icon-192.png">\n')

FEATURE_CSS = """<style id="feat">
.weak-box{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin:10px 0 6px;padding:10px 12px;
  background:#161d26;border:1px solid #222c38;border-radius:10px}
.weak-title{font-size:13px;font-weight:600;color:#a9c7ef}
.weak-hint{font-size:12px;color:#6c7a8c}
.weak-chip{border:1px solid #2a3441;background:#1e2733;color:#c3cedb;border-radius:999px;
  padding:3px 10px;font-size:12.5px;cursor:pointer}
.weak-chip:hover{background:#263243}
.weak-chip.bad{border-color:#5a2a2a;background:#3a1a1a;color:#ffb3b3}
.weak-chip.mid{border-color:#5a4a1a;background:#3a3216;color:#f2c14e}
.weak-chip.good{border-color:#1f4d3a;background:#123024;color:#7ee2ac}
.ab-report-btn{margin-left:auto;border:1px solid #3a4655;background:transparent;color:#93a1b3;
  border-radius:6px;padding:2px 8px;font-size:12px;cursor:pointer}
.ab-report-btn:hover{color:#ffb3b3;border-color:#5a2a2a}
#panel-mock .paper-bar select,.mk-lab select{background:#0d1319;color:#e3e9f0;border:1px solid #2a3441;
  border-radius:8px;padding:7px 8px;font-size:13px}
.mk-lab{font-size:13px;color:#93a1b3;display:inline-flex;align-items:center;gap:4px}
#mockSummary{padding:14px 16px;margin:12px 0;background:#161d26;border:1px solid #222c38;border-radius:10px}
.mk-sum-head{font-size:15px;margin-bottom:10px}
.mk-sum-grid{display:flex;flex-wrap:wrap;gap:10px;margin:8px 0}
.mk-kpi{background:#1b2430;border-radius:8px;padding:8px 14px;min-width:120px}
.mk-kpi b{display:block;font-size:20px;color:#7fb2ff}
.mk-kpi span{font-size:12px;color:#93a1b3}
.mk-line{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin:8px 0}
.mk-chip{font-size:12px;padding:2px 8px;border-radius:999px;background:#1e2733;color:#c3cedb}
.mk-chip.bad{background:#3a1a1a;color:#ffb3b3}
.mk-chip.mid{background:#3a3216;color:#f2c14e}
.mk-chip.good{background:#123024;color:#7ee2ac}
#mockTimer{font-weight:600;color:#f2c14e}
#mockTimer.time-up{color:#ff9b9b}
html[data-theme="light"] .weak-box,html[data-theme="light"] #mockSummary{background:#fff;border-color:#e2e8f0}
html[data-theme="light"] .weak-title{color:#1d4ed8}
html[data-theme="light"] .weak-hint{color:#6b7280}
html[data-theme="light"] .weak-chip{background:#f3f4f6;border-color:#d1d5db;color:#374151}
html[data-theme="light"] .weak-chip.bad{background:#fee2e2;color:#b91c1c;border-color:#fca5a5}
html[data-theme="light"] .weak-chip.mid{background:#fef3c7;color:#92400e;border-color:#fcd34d}
html[data-theme="light"] .weak-chip.good{background:#dcfce7;color:#166534;border-color:#86efac}
html[data-theme="light"] .mk-kpi{background:#f3f4f6}
html[data-theme="light"] .mk-chip{background:#e8edf3;color:#374151}
html[data-theme="light"] #panel-mock select{background:#fff;color:#1f2937;border-color:#d1d5db}
@media (max-width:600px){.ab-report-btn{margin-left:0}}
</style>"""


FEATURE_JS = r'''
// ========== 功能扩展：模拟考试 / 章节薄弱统计 / 题目纠错 / PWA ==========
const ISSUE_REPO = "__ISSUE_REPO__";
const COURSE_LABEL = "__COURSE_LABEL__";

// ---------- 题目纠错（跳 GitHub Issue） ----------
function openReport(q){
  var title = "[纠错] " + COURSE_LABEL + " #" + q.number;
  var lines = [
    "课程：" + COURSE_LABEL,
    "题号：" + q.number,
    "题型：" + qtype(q),
    "题干：" + String(q.title || "").slice(0, 400),
    "标准答案：" + String(q.right_answer || "").slice(0, 160),
    "",
    "问题描述（哪里不对 / 应该怎么改）："
  ];
  var url = "https://github.com/" + ISSUE_REPO + "/issues/new?title=" +
    encodeURIComponent(title) + "&body=" + encodeURIComponent(lines.join("\n")) +
    "&labels=" + encodeURIComponent("题目纠错");
  window.open(url, "_blank", "noopener");
}

// ---------- 章节薄弱统计（基于全卷作答，存摘要给首页读） ----------
const STATS_KEY = "soilscope_stats_v1";
function statsAll(){ return (typeof ALL !== "undefined" && ALL && ALL.length) ? ALL : bank; }
function statsScopeOf(q){
  if (typeof scopeOf === "function" && q && q.set) return scopeOf(q);
  return "all";
}
function statsName(k){
  if (typeof SCOPE_CN !== "undefined" && SCOPE_CN && SCOPE_CN[k]) return SCOPE_CN[k];
  return "全部";
}
function computeStats(){
  var out = {};
  statsAll().forEach(function(q){
    if (typeof isObjective === "function" && !isObjective(q)) return;
    var v = paperAns[q.number];
    if (v === undefined || (Array.isArray(v) ? v.length === 0 : String(v).trim() === "")) return;
    var st = judgeValue(q, v).st;
    if (st !== "right" && st !== "wrong") return;
    var k = statsScopeOf(q);
    var o = out[k] || (out[k] = {r:0, w:0});
    if (st === "right") o.r++; else o.w++;
  });
  var res = {};
  Object.keys(out).forEach(function(k){
    var o = out[k];
    res[k] = {name: statsName(k), r: o.r, w: o.w, t: o.r + o.w};
  });
  return res;
}
function saveStats(){
  var res = computeStats();
  try { localStorage.setItem(STATS_KEY, JSON.stringify(res)); } catch(e){}
  renderWeak(res);
}
function renderWeak(res){
  var box = document.getElementById("weakBox");
  if (!box) return;
  res = res || computeStats();
  var split = (typeof SCOPE_KEYS !== "undefined" && SCOPE_KEYS && SCOPE_KEYS.length);
  var keys = split ? SCOPE_KEYS.slice() : ["all"];
  var items = keys.map(function(k){
    var o = res[k] || {name: statsName(k), r:0, w:0, t:0};
    var acc = o.t ? Math.round(o.r / o.t * 100) : null;
    return {k:k, name:o.name || statsName(k), r:o.r, w:o.w, t:o.t, acc:acc};
  }).filter(function(x){ return x.t > 0; });
  if (!items.length){
    box.innerHTML = '<span class="weak-title">📊 章节正确率</span><span class="weak-hint">在全卷作答里答几题后，这里会按章节算正确率，最薄弱的排在前面。</span>';
    return;
  }
  items.sort(function(a,b){ return a.acc - b.acc || b.t - a.t; });
  var chips = items.map(function(x){
    var cls = x.acc < 60 ? " bad" : (x.acc < 80 ? " mid" : " good");
    var attr = split ? ' data-scope="' + esc(x.k) + '"' : '';
    return '<button type="button" class="weak-chip' + cls + '"' + attr +
      ' title="正确 ' + x.r + ' / 已答 ' + x.t + '">' + esc(x.name) + ' ' + x.r + '/' + x.t + ' · ' + x.acc + '%</button>';
  }).join("");
  box.innerHTML = '<span class="weak-title">📊 章节正确率</span>' + chips +
    '<span class="weak-hint">按正确率从低到高，点章节可切到该范围去练</span>';
  box.querySelectorAll(".weak-chip[data-scope]").forEach(function(b){
    b.onclick = function(){
      if (typeof setScope === "function") setScope(b.dataset.scope);
      switchTab("book");
    };
  });
}

// ---------- 模拟考试（计时 + 得分报告 + 错题自动进错题本） ----------
const MOCK_KEY = "soilscope_mock_v1";
const MOCK_SEC_ORDER = ["单选题", "多选题", "判断题", "填空题", "计算题", "综合论述题", "简答题"];
const MOCK_CN = {单选题:"一", 多选题:"二", 判断题:"三", 填空题:"四", 计算题:"五", 综合论述题:"六", 简答题:"七"};
var mockList = [], mockAns = {}, mockStatus = {}, mockSubmitted = false;
var mockStartAt = 0, mockEndAt = 0, mockTimer = null;

var mockWrap = document.getElementById("mockWrap");
var mockStat = document.getElementById("mockStat");
var mockTimerEl = document.getElementById("mockTimer");
var mockSummary = document.getElementById("mockSummary");
var mockSubmitBtn = document.getElementById("mockSubmitBtn");
var mockStartBtn = document.getElementById("mockStartBtn");
var mockResetBtn = document.getElementById("mockResetBtn");
var mockScopeSel = document.getElementById("mockScope");
var mockCountSel = document.getElementById("mockCount");
var mockMinSel = document.getElementById("mockMinutes");
var mockInfo = document.getElementById("mockInfo");

function mockInitScope(){
  if (!mockScopeSel) return;
  var split = (typeof SCOPE_KEYS !== "undefined" && SCOPE_KEYS && SCOPE_KEYS.length);
  if (!split){ mockScopeSel.classList.add("hidden"); return; }
  SCOPE_KEYS.forEach(function(k){
    var o = document.createElement("option");
    o.value = k; o.textContent = SCOPE_CN[k] || k;
    mockScopeSel.appendChild(o);
  });
}
function mockPool(){
  var all = statsAll();
  if (mockScopeSel && mockScopeSel.value !== "all"){
    return all.filter(function(q){ return statsScopeOf(q) === mockScopeSel.value; });
  }
  return all.slice();
}
function mockShuffle(a){
  for (var i = a.length - 1; i > 0; i--){
    var j = Math.floor(Math.random() * (i + 1));
    var t = a[i]; a[i] = a[j]; a[j] = t;
  }
  return a;
}
function mockAnswered(){
  var n = 0;
  mockList.forEach(function(it){
    var v = mockAns[it.q.number];
    if (Array.isArray(v) ? v.length > 0 : (v !== undefined && String(v).trim() !== "")) n++;
  });
  return n;
}
function updateMockStat(){
  if (!mockList.length){ if (mockStat) mockStat.textContent = "未开始"; return; }
  if (mockSubmitted){ mockStat.textContent = "已交卷 · 共 " + mockList.length + " 题"; return; }
  mockStat.textContent = "已答 " + mockAnswered() + " / " + mockList.length;
}
function fmtTime(sec){
  var m = Math.floor(sec / 60), s = sec % 60;
  return (m < 10 ? "0" : "") + m + ":" + (s < 10 ? "0" : "") + s;
}
function mockRemain(){
  if (!mockEndAt) return 0;
  return Math.max(0, Math.round((mockEndAt - Date.now()) / 1000));
}
function mockCard(q, idx){
  var t = qtype(q);
  var v = mockAns[q.number];
  var body = "";
  if (q.options && q.options.length){
    var inputType = (t === "多选题") ? "checkbox" : "radio";
    body = optRows(q).map(function(r){
      var picked = Array.isArray(v) ? v.indexOf(r.orig) >= 0 : (v === r.orig);
      return '<label class="opt-line' + (picked ? " picked" : "") + '">' +
        '<input type="' + inputType + '" name="m' + idx + '" value="' + esc(r.orig) + '" data-idx="' + idx + '" data-num="' + esc(q.number) + '"' + (picked ? " checked" : "") + '>' +
        '<b>' + esc(r.L) + '.</b> ' + esc(r.body) + '</label>';
    }).join("");
  } else {
    var isShort = (t === "简答题" || t === "综合论述题");
    var val = Array.isArray(v) ? v.join("") : (v || "");
    body = '<textarea class="' + (isShort ? "short-input" : "blank-input") + '" data-idx="' + idx + '" data-num="' + esc(q.number) + '" placeholder="' + (isShort ? "在此作答（交卷后对照参考答案自评）" : "填写答案，多个空用分号隔开") + '">' + esc(val) + '</textarea>';
  }
  return '<div class="card q-card" id="mq-' + idx + '" data-idx="' + idx + '">' +
    '<div class="q-num"><span>' + (idx + 1) + '</span><span class="badge">' + esc(t) + '</span>' +
    '<span class="badge js-mbadge" data-idx="' + idx + '"></span>' +
    '<span class="orig">题库原题 ' + esc(q.number) + '</span></div>' +
    '<div class="q-title">' + esc(q.title) + '</div>' +
    (q.imgs || []).map(function(s){ return '<img class="qimg" src="' + s + '" alt="题目配图">'; }).join("") +
    '<div class="opts">' + body + '</div>' +
    '<div class="after hidden" data-idx="' + idx + '"></div>' +
  '</div>';
}
function renderMock(){
  if (!mockList.length){ if (mockWrap) mockWrap.innerHTML = ""; return; }
  var grouped = {};
  mockList.forEach(function(it, idx){
    var t = qtype(it.q);
    (grouped[t] = grouped[t] || []).push(idx);
  });
  var order = MOCK_SEC_ORDER.filter(function(t){ return grouped[t] && grouped[t].length; });
  Object.keys(grouped).forEach(function(t){ if (order.indexOf(t) < 0) order.push(t); });
  var parts = [];
  order.forEach(function(t){
    parts.push('<div class="sec-title">' + esc((MOCK_CN[t] || "") + "、" + t) + '　共 ' + grouped[t].length + ' 题</div>');
    grouped[t].forEach(function(idx){ parts.push(mockCard(mockList[idx].q, idx)); });
  });
  mockWrap.innerHTML = parts.join("");
}
function mockAfter(q, idx, st){
  var card = document.getElementById("mq-" + idx);
  if (!card) return;
  var after = card.querySelector(".after");
  var badge = card.querySelector(".js-mbadge");
  var mineRaw = Array.isArray(mockAns[q.number]) ? mockAns[q.number].join("") : (mockAns[q.number] || "");
  var label = {right:"✅ 正确", wrong:"❌ 错误", manual:"🟡 对照参考", blank:"⬜ 未作答"}[st] || "";
  if (badge){ badge.textContent = label; badge.className = "badge js-mbadge " + (st === "blank" ? "" : st); }
  if (after){
    after.classList.remove("hidden");
    after.innerHTML =
      '<div class="result-line">你的作答：<span class="mine">' + (esc(showMine(q, mineRaw)) || "未作答") + '</span></div>' +
      '<div class="ans">✅ 标准答案：' + (esc(shownAnswer(q)) || "（无参考）") + '</div>' +
      '<div class="explain">📖 解析：\n' + md(remapExplain(q, q.explain || "暂无解析")) + '</div>';
  }
}
function saveMock(){
  try{
    localStorage.setItem(MOCK_KEY, JSON.stringify({
      n: mockList.map(function(it){ return it.q.number; }),
      a: mockAns, s: mockSubmitted, start: mockStartAt, end: mockEndAt,
      scope: mockScopeSel ? mockScopeSel.value : "all",
      count: mockCountSel ? mockCountSel.value : "",
      minutes: mockMinSel ? mockMinSel.value : "",
      h: mockSummary ? mockSummary.innerHTML : "",
      stat: mockStat ? mockStat.textContent : ""
    }));
  }catch(e){}
}
function tickMock(){
  if (!mockList.length || mockSubmitted){
    if (mockTimer){ clearInterval(mockTimer); mockTimer = null; }
    return;
  }
  var rem = mockRemain();
  if (mockTimerEl){
    mockTimerEl.textContent = "⏱ 剩余时间 " + fmtTime(rem);
    mockTimerEl.classList.toggle("time-up", rem <= 60);
  }
  if (rem <= 0){
    if (mockTimer){ clearInterval(mockTimer); mockTimer = null; }
    gradeMock(true);
  }
}
function startMockTimer(){
  if (mockTimer) clearInterval(mockTimer);
  if (mockTimerEl) mockTimerEl.classList.remove("hidden");
  tickMock();
  if (!mockSubmitted && mockList.length) mockTimer = setInterval(tickMock, 1000);
}
function startMock(){
  if (mockList.length && !mockSubmitted && !confirm("当前模拟考试还没交卷，重新开始会丢掉作答，确定吗？")) return;
  var pool = mockPool();
  if (!pool.length){ alert("当前范围没有题目"); return; }
  var want = Math.max(1, parseInt(mockCountSel.value, 10) || 30);
  var picked = mockShuffle(pool.slice()).slice(0, Math.min(want, pool.length));
  var order = {};
  MOCK_SEC_ORDER.forEach(function(t, i){ order[t] = i; });
  picked.sort(function(a, b){ return (order[qtype(a)] != null ? order[qtype(a)] : 99) - (order[qtype(b)] != null ? order[qtype(b)] : 99); });
  mockList = picked.map(function(q){ return {q: q}; });
  mockAns = {}; mockStatus = {}; mockSubmitted = false;
  mockStartAt = Date.now();
  mockEndAt = mockStartAt + (parseInt(mockMinSel.value, 10) || 30) * 60000;
  renderMock(); updateMockStat();
  if (mockSummary){ mockSummary.classList.add("hidden"); mockSummary.innerHTML = ""; }
  if (mockInfo) mockInfo.textContent = "本场 " + mockList.length + " 题 / " + (mockMinSel.value || 30) + " 分钟；倒计时结束自动交卷。";
  mockSubmitBtn.disabled = false; mockSubmitBtn.textContent = "交卷"; mockSubmitBtn.classList.remove("secondary");
  startMockTimer(); saveMock();
  if (want > pool.length) alert("题量不足，已按当前范围上限抽取 " + pool.length + " 题。");
  mockWrap.scrollIntoView({behavior: "smooth", block: "start"});
}
function gradeMock(auto){
  if (!mockList.length || mockSubmitted) return;
  if (!auto){
    var missing = mockList.length - mockAnswered();
    if (missing > 0 && !confirm("还有 " + missing + " 题没作答，确定交卷吗？")) return;
  }
  mockSubmitted = true;
  if (mockTimer){ clearInterval(mockTimer); mockTimer = null; }
  var right = 0, wrong = 0, manual = 0, blank = 0, objBlank = 0;
  var byType = {}, byScope = {};
  mockList.forEach(function(it, idx){
    var q = it.q;
    var r = judgeValue(q, mockAns[q.number]);
    mockStatus[idx] = r.st;
    mockAfter(q, idx, r.st);
    var card = document.getElementById("mq-" + idx);
    if (card) card.querySelectorAll("input,textarea").forEach(function(x){ x.disabled = true; });
    if (r.st === "wrong") wrongBook[String(q.number)] = String(Array.isArray(mockAns[q.number]) ? mockAns[q.number].join("") : (mockAns[q.number] || ""));
    else if (r.st === "right") delete wrongBook[String(q.number)];
    var t = qtype(q);
    if (isObjective(q)){
      var a = byType[t] || (byType[t] = {r:0, w:0});
      if (r.st === "right"){ a.r++; right++; }
      else { a.w++; if (r.st === "wrong") wrong++; else { blank++; objBlank++; } }
      var sk = statsScopeOf(q);
      var s = byScope[sk] || (byScope[sk] = {r:0, w:0});
      if (r.st === "right") s.r++; else s.w++;
    } else {
      if (r.st === "manual") manual++; else if (r.st === "blank") blank++;
    }
  });
  saveWrongBook(); updateWrongBadge(); renderWrongList();
  var used = Math.max(0, Math.round((Date.now() - mockStartAt) / 1000));
  var objTotal = right + wrong + objBlank;
  var acc = objTotal ? Math.round(right / objTotal * 100) : 0;
  function chipsOf(obj, nameFn){
    return Object.keys(obj).map(function(k){
      var o = obj[k], tt = o.r + o.w;
      var p = tt ? Math.round(o.r / tt * 100) : 0;
      return '<span class="mk-chip' + (p < 60 ? " bad" : (p < 80 ? " mid" : " good")) + '">' + esc(nameFn(k)) + ' ' + o.r + '/' + tt + ' · ' + p + '%</span>';
    }).join("");
  }
  var scopeNames = function(k){ return (typeof SCOPE_CN !== "undefined" && SCOPE_CN && SCOPE_CN[k]) || "全部"; };
  var typeNames = function(k){ return k; };
  mockSummary.classList.remove("hidden");
  mockSummary.innerHTML =
    '<div class="mk-sum-head"><b>' + (auto ? "⏰ 时间到，已自动交卷" : "交卷完成") + '</b>　用时 ' + fmtTime(used) + ' · 共 ' + mockList.length + ' 题</div>' +
    '<div class="mk-sum-grid">' +
      '<div class="mk-kpi"><b>' + right + ' / ' + objTotal + '</b><span>客观题正确 · ' + acc + '%</span></div>' +
      '<div class="mk-kpi"><b>' + (wrong + objBlank) + '</b><span>错题 / 未答</span></div>' +
      '<div class="mk-kpi"><b>' + (manual + (blank - objBlank)) + '</b><span>主观题待自评</span></div>' +
    '</div>' +
    '<div class="mk-line"><span class="mk-lab">题型</span>' + (chipsOf(byType, typeNames) || '<span class="legend">无客观题</span>') + '</div>' +
    (Object.keys(byScope).length ? '<div class="mk-line"><span class="mk-lab">章节</span>' + chipsOf(byScope, scopeNames) + '</div>' : '') +
    '<div class="legend">客观题（单选/多选/判断）自动判分；填空、简答、计算请对照参考答案自评。错题已自动收进错题本。</div>';
  mockStat.textContent = "已交卷 · 得分 " + right + "/" + objTotal + "（" + acc + "%）";
  mockSubmitBtn.disabled = true; mockSubmitBtn.textContent = "已交卷"; mockSubmitBtn.classList.add("secondary");
  if (mockTimerEl) mockTimerEl.classList.add("hidden");
  saveMock();
  if (!auto) window.scrollTo({top: 0, behavior: "smooth"});
}
function resetMock(){
  if (mockList.length && !mockSubmitted && !confirm("放弃本次模拟考试？作答不会保存到错题本。")) return;
  mockList = []; mockAns = {}; mockStatus = {}; mockSubmitted = false; mockStartAt = 0; mockEndAt = 0;
  if (mockTimer){ clearInterval(mockTimer); mockTimer = null; }
  try { localStorage.removeItem(MOCK_KEY); } catch(e){}
  if (mockWrap) mockWrap.innerHTML = "";
  if (mockSummary){ mockSummary.classList.add("hidden"); mockSummary.innerHTML = ""; }
  if (mockTimerEl){ mockTimerEl.classList.add("hidden"); mockTimerEl.textContent = ""; }
  if (mockStat) mockStat.textContent = "未开始";
  if (mockInfo) mockInfo.textContent = "按当前范围随机组卷，倒计时结束自动交卷；交卷后给出题型 / 章节正确率，错题自动收进错题本。";
  mockSubmitBtn.disabled = true; mockSubmitBtn.textContent = "交卷"; mockSubmitBtn.classList.remove("secondary");
}
function loadMock(){
  var d = null;
  try { d = JSON.parse(localStorage.getItem(MOCK_KEY) || "null"); } catch(e){ d = null; }
  if (!d || !Array.isArray(d.n) || !d.n.length) return;
  var pool = statsAll();
  var map = new Map(pool.map(function(q){ return [String(q.number), q]; }));
  var list = d.n.map(function(n){ return map.get(String(n)); }).filter(Boolean);
  if (!list.length) return;
  mockList = list.map(function(q){ return {q: q}; });
  mockAns = d.a || {}; mockSubmitted = !!d.s;
  mockStartAt = d.start || Date.now();
  mockEndAt = d.end || (mockStartAt + 30 * 60000);
  if (mockScopeSel && d.scope) mockScopeSel.value = d.scope;
  if (mockCountSel && d.count) mockCountSel.value = d.count;
  if (mockMinSel && d.minutes) mockMinSel.value = d.minutes;
  renderMock();
  if (mockSubmitted){
    mockList.forEach(function(it, idx){
      mockStatus[idx] = judgeValue(it.q, mockAns[it.q.number]).st;
      mockAfter(it.q, idx, mockStatus[idx]);
      var card = document.getElementById("mq-" + idx);
      if (card) card.querySelectorAll("input,textarea").forEach(function(x){ x.disabled = true; });
    });
    if (mockSummary && d.h){ mockSummary.innerHTML = d.h; mockSummary.classList.remove("hidden"); }
    if (mockStat && d.stat) mockStat.textContent = d.stat;
    mockSubmitBtn.disabled = true; mockSubmitBtn.textContent = "已交卷"; mockSubmitBtn.classList.add("secondary");
    if (mockTimerEl) mockTimerEl.classList.add("hidden");
  } else {
    mockSubmitBtn.disabled = false; mockSubmitBtn.textContent = "交卷"; mockSubmitBtn.classList.remove("secondary");
    updateMockStat();
    startMockTimer();
  }
}

// ---------- 初始化 ----------
(function initFeatures(){
  document.addEventListener("click", function(e){
    var b = e.target && e.target.closest ? e.target.closest(".ab-report-btn") : null;
    if (!b) return;
    e.preventDefault(); e.stopPropagation();
    var all = statsAll();
    var q = all.find(function(x){ return String(x.number) === String(b.dataset.report); });
    if (q) openReport(q);
  });
  if (mockWrap){
    mockWrap.addEventListener("change", function(e){
      var el = e.target;
      if (mockSubmitted) return;
      if (el.type === "checkbox"){
        var idx = el.dataset.idx;
        mockAns[el.dataset.num] = Array.prototype.slice.call(mockWrap.querySelectorAll('input[type=checkbox][data-idx="' + idx + '"]:checked')).map(function(x){ return x.value; }).sort();
        el.closest(".opt-line").classList.toggle("picked", el.checked);
      } else if (el.type === "radio"){
        mockAns[el.dataset.num] = el.value;
        mockWrap.querySelectorAll('input[type=radio][data-idx="' + el.dataset.idx + '"]').forEach(function(x){ x.closest(".opt-line").classList.toggle("picked", x.checked); });
      } else {
        mockAns[el.dataset.num] = el.value;
      }
      saveMock(); updateMockStat();
    });
    mockWrap.addEventListener("input", function(e){
      var el = e.target;
      if (mockSubmitted) return;
      if (el.tagName === "TEXTAREA"){ mockAns[el.dataset.num] = el.value; saveMock(); updateMockStat(); }
    });
  }
  if (mockStartBtn) mockStartBtn.onclick = startMock;
  if (mockSubmitBtn) mockSubmitBtn.onclick = function(){ gradeMock(false); };
  if (mockResetBtn) mockResetBtn.onclick = resetMock;
  mockInitScope();
  loadMock();
  try { saveStats(); } catch(e){}
  if ("serviceWorker" in navigator && /^https?:$/.test(location.protocol)){
    try { navigator.serviceWorker.register("../sw.js").catch(function(){}); } catch(e){}
  }
})();
'''


FEATURE_PATCHES = [
    # 1) 模拟考试标签与面板
    ('<button class="tab" data-tab="exam">🎲 随机抽卷</button>',
     '<button class="tab" data-tab="exam">🎲 随机抽卷</button>\n'
     '<button class="tab" data-tab="mock" id="tabMock">⏱ 模拟考试</button>'),
    ('<div class="panel" id="panel-wrong">',
     '''<div class="panel" id="panel-mock">
<div class="paper-bar">
  <div class="stat" id="mockStat">未开始</div>
  <select id="mockScope" title="考试范围"><option value="all">全部范围</option></select>
  <label class="mk-lab">题量 <select id="mockCount"><option value="20">20</option><option value="30" selected>30</option><option value="50">50</option><option value="100">100</option></select></label>
  <label class="mk-lab">时长 <select id="mockMinutes"><option value="10">10</option><option value="20">20</option><option value="30" selected>30</option><option value="45">45</option><option value="60">60</option></select> 分钟</label>
  <button id="mockStartBtn">开始模拟考</button>
  <button id="mockSubmitBtn" class="secondary" disabled>交卷</button>
  <button id="mockResetBtn" class="secondary">放弃</button>
</div>
<div class="info-text" id="mockInfo">按当前范围随机组卷，倒计时结束自动交卷；交卷后给出题型 / 章节正确率，错题自动收进错题本。</div>
<div class="info-text hidden" id="mockTimer"></div>
<div id="mockSummary" class="hidden"></div>
<div id="mockWrap"></div>
</div>

<div class="panel" id="panel-wrong">'''),
    # 2) 答案册：错题反馈按钮 + 章节薄弱统计条
    ('${ex?`<button class="ab-exp-btn" type="button">解析</button>`:""}</div>',
     '${ex?`<button class="ab-exp-btn" type="button">解析</button>`:""}'
     '<button class="ab-report-btn" type="button" data-report="${esc(q.number)}" title="题目或答案有误？点这里到 GitHub 反馈">报错</button></div>'),
    ('<div id="bookWrap"></div>',
     '<div class="weak-box" id="weakBox"></div>\n<div id="bookWrap"></div>'),
    # 3) 全卷作答保存时同步统计
    ('function save(){ try{ localStorage.setItem(STORE_KEY, JSON.stringify(paperAns)); }catch(e){} }',
     'function save(){ try{ localStorage.setItem(STORE_KEY, JSON.stringify(paperAns)); }catch(e){} '
     'if (typeof saveStats === "function") saveStats(); }'),
    # 4) 功能扩展 JS（插在 </script> 前）
    ('</script>\n</body>', FEATURE_JS + '\n</script>\n</body>'),
]

LIGHT_CSS = """<style id="light">
html[data-theme="light"]{color-scheme:light}
html[data-theme="light"] .xtag{color:#a3611a}
html[data-theme="light"] .tag{background:#eef4ff;color:#1d4ed8;border-color:#bfd4fb}
html[data-theme="light"] body{background:#f4f6f8;color:#1f2937}
html[data-theme="light"] header h1{color:#111827}
html[data-theme="light"] .info-text,html[data-theme="light"] .legend{color:#4b5563}
html[data-theme="light"] .tab{background:#e8edf3;color:#374151}
html[data-theme="light"] .tab:hover{background:#dde5ef}
html[data-theme="light"] .tab.active{background:#2563eb;color:#fff}
html[data-theme="light"] .theme-btn{background:#fff;color:#374151;border-color:#d1d5db}
html[data-theme="light"] .theme-btn:hover{background:#f3f4f6}
html[data-theme="light"] .card,html[data-theme="light"] .ab-item{background:#fff;border-color:#e2e8f0;box-shadow:0 2px 8px #00000012}
html[data-theme="light"] .q-num,html[data-theme="light"] .paper-bar .stat{color:#2563eb}
html[data-theme="light"] .q-title,html[data-theme="light"] .ab-q{color:#1f2937}
html[data-theme="light"] .q-title table.mdt,html[data-theme="light"] .ab-q table.mdt,html[data-theme="light"] .ab-explain table.mdt{color:#1f2937}
html[data-theme="light"] .q-title table.mdt th,html[data-theme="light"] .q-title table.mdt td,
html[data-theme="light"] .ab-q table.mdt th,html[data-theme="light"] .ab-q table.mdt td,
html[data-theme="light"] .ab-explain table.mdt th,html[data-theme="light"] .ab-explain table.mdt td{border-color:#d1d5db}
html[data-theme="light"] table.mdt thead th{background:#f3f4f6;color:#111827}
html[data-theme="light"] table.mdt tbody tr:nth-child(even){background:#f9fafb}
html[data-theme="light"] .opt,html[data-theme="light"] .ab-opt{color:#374151}
html[data-theme="light"] .ans,html[data-theme="light"] .ab-ans{background:#ecfdf5;color:#047857}
html[data-theme="light"] .ab-ans b{color:#065f46}
html[data-theme="light"] .explain,html[data-theme="light"] .ab-explain{background:#eff6ff;color:#1e40af}
html[data-theme="light"] .ab-explain pre.mdc,html[data-theme="light"] .explain pre.mdc{background:#fff;border-color:#dbeafe;color:#1e3a8a}
html[data-theme="light"] .ab-opt.ok{color:#047857}
html[data-theme="light"] .home-link{color:#6b7280}
html[data-theme="light"] .home-link:hover{color:#2563eb;border-bottom-color:#2563eb}
html[data-theme="light"] .ab-sec{background:#e8edf3;color:#1d4ed8;border-left-color:#2563eb}
html[data-theme="light"] .ab-sec .ab-count{color:#6b7280}
html[data-theme="light"] .ab-jump span{background:#eef2f7;color:#1d4ed8}
html[data-theme="light"] .ab-jump span:hover{background:#e0e7f5}
html[data-theme="light"] .ab-exp-btn{background:#eef2f7;color:#1d4ed8;border-color:#d1d5db}
html[data-theme="light"] .ab-exp-btn:hover{background:#e0e7f5}
html[data-theme="light"] .ab-exp-btn.on{background:#2563eb;border-color:#2563eb;color:#fff}
html[data-theme="light"] .ab-switch{background:#fff;color:#374151;border-color:#d1d5db}
html[data-theme="light"] #panel-book select,html[data-theme="light"] input,html[data-theme="light"] textarea{background:#fff;color:#1f2937;border-color:#d1d5db}
html[data-theme="light"] input::placeholder,html[data-theme="light"] textarea::placeholder{color:#9ca3af}
html[data-theme="light"] .paper-bar,html[data-theme="light"] .paper-nav{background:#fff;border-color:#e2e8f0}
html[data-theme="light"] .paper-nav span{background:#eef2f7;color:#4b5563}
html[data-theme="light"] .badge{background:#e5e7eb;color:#374151}
html[data-theme="light"] .badge.right,html[data-theme="light"] .paper-nav span.right{background:#bbf7d0;color:#047857}
html[data-theme="light"] .badge.wrong,html[data-theme="light"] .paper-nav span.wrong{background:#fecaca;color:#b91c1c}
html[data-theme="light"] .badge.manual,html[data-theme="light"] .paper-nav span.manual{background:#fde68a;color:#92400e}
html[data-theme="light"] .chip{background:#eef2f7;color:#374151}
html[data-theme="light"] .chip.on{border-color:#2563eb;background:#e6f0ff;color:#1d4ed8}
html[data-theme="light"] button.secondary{background:#6b7280;color:#fff}
html[data-theme="light"] .orig{color:#9ca3af}
html[data-theme="light"] .ab-top{background:#2563eb}
html[data-theme="light"] .item-link{background:#eef2f7;color:#374151}
html[data-theme="light"] .modal{background:#fff}
html[data-theme="light"] .modal-head{border-bottom-color:#e5e7eb}
html[data-theme="light"] .result-line{color:#4b5563}
html[data-theme="light"] .mine{color:#b91c1c}
html[data-theme="light"] mark{background:#fde68a;color:#111827}
html[data-theme="light"] .ab-empty{color:#6b7280}
#bookWrap.masked .ab-item:not(.revealed) .ab-ans{background:#1b2430}
html[data-theme="light"] #bookWrap.masked .ab-item:not(.revealed) .ab-ans{background:#e5e7eb}
html[data-theme="light"] #bookWrap.masked .ab-item:not(.revealed) .ab-ans::after{color:#6b7280}
html[data-theme="light"] #bookWrap.masked .ab-item:not(.revealed) .ab-opt.ok{color:#374151}
html[data-theme="light"] .scope-bar{background:#fff;border-color:#e2e8f0}
html[data-theme="light"] .scope-title{color:#6b7280}
html[data-theme="light"] .scope-btn{background:#f3f4f6;border-color:#d1d5db;color:#374151}
html[data-theme="light"] .scope-btn:hover{background:#e5e7eb}
html[data-theme="light"] .scope-btn.active{background:#2563eb;border-color:#2563eb;color:#fff}
html[data-theme="light"] .scope-hint{color:#6b7280}
</style>"""


# ============ 刷题范围切换（题库带 set 字段时才启用） ============
# 各课程的分区不一样：计算机网络按来源切成 6 套，数据挖掘与机器学习按课程切成 2 套，
# 所以范围条与范围逻辑都不写死，由 build() 的 scopes 参数生成。五个标签共用同一个范围；
# 作答记录按题号存，切范围不丢；错题本始终覆盖全部。
SCOPE_BAR_TPL = '''<div class="scope-bar" id="scopeBar">
<span class="scope-title">刷题范围</span>
__SCOPE_BTNS__
<span class="scope-hint">__SCOPE_HINT__</span>
</div>
<div class="tabs">'''

SCOPE_JS = '''
// ========== 刷题范围（同一页面分多套题） ==========
const SCOPE_KEY = "__SCOPE_KEY__";
const SCOPE_KEYS = __SCOPE_KEYS__;
const SCOPE_CN = __SCOPE_CN__;
let SET_NOW = "all";
try { const s0 = localStorage.getItem(SCOPE_KEY); if (["all"].concat(SCOPE_KEYS).indexOf(s0) >= 0) SET_NOW = s0; } catch(e){}
function scopeOf(q){ const s = q && q.set; return SCOPE_KEYS.indexOf(s) >= 0 ? s : SCOPE_KEYS[0]; }
// 抽卷配额：记住用户期望值，切范围时只做「不超过本范围题量」的钳制，切回来能恢复
const QUOTA_IDS = {单选题:"qSingle", 多选题:"qMulti", 判断题:"qJudge", 填空题:"qBlank", 简答题:"qShort", 计算题:"qCalc"};
const QUOTA_WANT = {};
Object.keys(QUOTA_IDS).forEach(t=>{
  const el = document.getElementById(QUOTA_IDS[t]); if (!el) return;
  QUOTA_WANT[t] = parseInt(el.value, 10) || 0;
  el.addEventListener("change", ()=>{ QUOTA_WANT[t] = parseInt(el.value, 10) || 0; });
});
function scopeCounts(){ const c = {all: ALL.length}; SCOPE_KEYS.forEach(k=>c[k]=0); ALL.forEach(q=>{ c[scopeOf(q)]++; }); return c; }
function explainOutOfScope(raw){
  const hit = ALL.find(q=>String(q.number) === String(raw));
  if (!hit) return "";
  return `题号 ${hit.number} 属于「${SCOPE_CN[scopeOf(hit)]}」，当前刷题范围是「${SCOPE_CN[SET_NOW]}」。\\n先切换范围再跳转。`;
}
function refreshScopeBar(){
  const c = scopeCounts();
  document.querySelectorAll("#scopeBar .scope-btn").forEach(b=>{
    b.classList.toggle("active", b.dataset.scope === SET_NOW);
    const n = b.querySelector("b"); if (n) n.textContent = c[b.dataset.scope];
  });
}
function applyScope(){
  bank = SET_NOW === "all" ? ALL.slice() : ALL.filter(q => scopeOf(q) === SET_NOW);
  // 全卷作答：记录按题号存，切范围不丢，只清掉判分状态并重铺卡片
  paperSubmitted = false; paperStatus = {}; curFilter = "all";
  document.getElementById("paperSummary").classList.add("hidden");
  document.getElementById("paperFilter").classList.add("hidden");
  const sb = document.getElementById("paperSubmitBtn");
  sb.disabled = false; sb.textContent = "交卷"; sb.classList.remove("secondary");
  // 顺序刷题：回到本范围第一题（若上次在该范围停过某题，按题号恢复）
  practiceIdx = 0; practiceShow = false;
  if (typeof restorePracticePos === "function") restorePracticePos();
  // 随机抽卷：原卷可能横跨多个范围，直接作废
  examList = []; examAns = {}; examSubmitted = false; examStatus = {}; examFilterKind = "all";
  examWrap.innerHTML = ""; examStat.textContent = "未抽卷";
  document.getElementById("examSummary").classList.add("hidden");
  examFilter.classList.add("hidden");
  document.getElementById("quotaRow").classList.remove("hidden");
  examSubmitBtn.disabled = true; examSubmitBtn.textContent = "交卷"; examSubmitBtn.classList.remove("secondary");
  // 抽卷配额不能超过本范围的实际题量，否则每次抽卷都会弹「题量不够」
  (function clampQuota(){
    const have = {};
    bank.forEach(q=>{ const t = qtype(q); have[t] = (have[t]||0) + 1; });
    Object.keys(QUOTA_IDS).forEach(t=>{
      const el = document.getElementById(QUOTA_IDS[t]);
      if (!el) return;
      el.value = Math.min(QUOTA_WANT[t] || 0, have[t] || 0);
    });
  })();

  buildPaper(); buildNav(); updateStat(); renderPractice(); renderWrongList(); updateWrongBadge();
  if (typeof renderBook === "function") renderBook();   // 答案册跟着范围走，否则切课程后仍显示全册
  refreshScopeBar();
  const c = scopeCounts();
  document.getElementById("bankInfo").innerText = `✅ 题库载入成功，共 ${bank.length} 题` +
    (SET_NOW === "all"
      ? `（${SCOPE_KEYS.map(k => SCOPE_CN[k] + " " + c[k]).join(" + ")}）`
      : `（${SCOPE_CN[SET_NOW]}）`);
}
function setScope(k){
  if (k === SET_NOW) return;
  if (examList.length && !examSubmitted && !confirm("切换范围会作废当前抽的卷子（已作答记录仍保留），继续？")) return;
  SET_NOW = k;
  try{ localStorage.setItem(SCOPE_KEY, k); }catch(e){}
  applyScope();
}
document.querySelectorAll("#scopeBar .scope-btn").forEach(b=>{ b.onclick = ()=> setScope(b.dataset.scope); });

// ========== 启动 =========='''

# 只在启用范围切换时生效的补丁：错题本与跳转提示统一以 ALL 为全集
SPLIT_PATCHES = [
    ('    .filter(n => bank.some(q => String(q.number) === n))',
     '    .filter(n => ALL.some(q => String(q.number) === n))'),
    ('const byNum = new Map(bank.map(q => [String(q.number), q]));',
     'const byNum = new Map(ALL.map(q => [String(q.number), q]));'),
    ('const map = new Map(bank.map(q=>[String(q.number), q]));',
     'const map = new Map(ALL.map(q=>[String(q.number), q]));'),
    ('else alert("找不到该题目");',
     'else alert(explainOutOfScope(raw) || "找不到该题目");'),
    ('''      <div class="q-num"><span>原题 ${esc(q.number)}</span>
        <span class="badge">${esc(qtype(q))}</span>''',
     '''      <div class="q-num"><span>原题 ${esc(q.number)}</span>
        <span class="badge">${esc(qtype(q))}</span>${q.chapter?`<span class="orig">${esc(q.chapter)}</span>`:""}'''),
    # 启动顺序：先按范围铺页面，再恢复上次抽的卷子
    ('''renderPractice();
buildPaper();
buildNav();
updateStat();
renderWrongList();
updateWrongBadge();
loadExam();''',
     '''applyScope();
loadExam();
restoreTab();'''),
]


DARK_CSS = '''<style id="dark">
:root{color-scheme:dark}
.xtag{color:#f2c66d;font-weight:700;letter-spacing:.4px}
body{background:#0f1419;color:#e3e9f0}
header h1{color:#e3e9f0}
.info-text,.legend{color:#93a1b3}
.tab{background:#1b2430;color:#c3cedb}
.tab:hover{background:#223042}
.tab.active{background:#2d6cdf;color:#fff}
.card{background:#161d26;border:1px solid #222c38;box-shadow:0 2px 10px #00000066}
.q-num{color:#7fb2ff}
.q-title{color:#e3e9f0;white-space:pre-wrap;overflow-x:auto}
.q-title table.mdt{border-collapse:collapse;margin:8px 0;font-size:13px;white-space:normal;color:#cfe0f5}
.q-title table.mdt th,.q-title table.mdt td{border:1px solid #2a3441;padding:4px 9px;text-align:left;white-space:normal}
.q-title table.mdt thead th{background:#1b2430;color:#e3e9f0;font-weight:600}
.q-title table.mdt tbody tr:nth-child(even){background:#0f1a26}
.opt{color:#cfd9e5}
.ans{background:#123024;color:#7ee2ac}
.explain{background:#132436;color:#a9c7ef;overflow-x:auto;line-height:1.66;white-space:pre-wrap}
input,textarea{background:#0d1319;color:#e3e9f0;border-color:#2a3441}
input::placeholder,textarea::placeholder{color:#6b7889}
.paper-bar{background:#161d26;border:1px solid #222c38;box-shadow:0 2px 10px #00000066}
.paper-bar .stat{color:#7fb2ff}
.paper-nav{background:#161d26;border:1px solid #222c38}
.paper-nav span{background:#1e2733;color:#a9b6c6}
.paper-nav span.done{background:#1d3a63;color:#9cc7ff}
.paper-nav span.right{background:#12352a;color:#6fe0a8}
.paper-nav span.wrong{background:#3a1a1a;color:#ff9b9b}
.paper-nav span.manual{background:#3a3216;color:#f2c14e}
.badge{background:#243040;color:#b9c6d6}
.badge.right{background:#12352a;color:#6fe0a8}
.badge.wrong{background:#3a1a1a;color:#ff9b9b}
.badge.manual{background:#3a3216;color:#f2c14e}
.opt-line:hover{background:#1b2430}
.opt-line.picked{background:#1d2c42}
.blank-input,.short-input{background:#0d1319;color:#e3e9f0}
.chip{background:#1e2733;color:#b9c6d6}
.chip:hover{background:#263243}
.chip.on{border-color:#2d6cdf;background:#1d2c42;color:#9cc7ff}
.sec-title{color:#7fb2ff;border-left-color:#2d6cdf}
.orig{color:#6c7a8c}
.mini{background:#2a1618;color:#ff9b9b;border-color:#4a2326}
.mini:hover{background:#3a1d20}
.modal{background:#161d26}
.modal-head{border-bottom-color:#222c38}
.item-link{background:#1e2733;color:#c3cedb}
.item-link:hover{background:#263243}
.item-link.wrong{background:#3a1a1a;color:#ff9b9b}
.result-line{color:#a9b6c6}
.mine{color:#ff9b9b}
button.secondary{background:#3a4655}
button.danger{background:#b33a3a}
th{background:#1b2430;color:#b9c6d6;border-bottom-color:#2a3441}
td{border-bottom-color:#222c38}
.q-card.disabled-look{opacity:1}
.mathwarn{color:#f2c14e;font-size:12px;margin:6px 0 2px}
code.tex{font-family:Consolas,"Courier New",monospace;font-size:.9em;background:rgba(125,140,160,.18);border:1px solid rgba(125,140,160,.35);border-radius:4px;padding:1px 5px;white-space:normal;word-break:break-all}
.qimg{display:block;max-width:100%;margin:8px 0;border-radius:6px;background:#fff;padding:4px}
/* 交卷后才写入结果的状态徽章，空的时候不占位（否则题号后会出现一条小横杠） */
.badge.js-badge:empty,.badge.js-ebadge:empty{display:none}
/* 刷题范围切换条 */
.scope-bar{display:flex;gap:6px;align-items:center;flex-wrap:wrap;margin:0 0 16px;padding:10px 12px;background:#161d26;border:1px solid #222c38;border-radius:10px}
.scope-bar .scope-title{font-size:13px;color:#93a1b3;margin-right:2px}
.scope-btn{padding:7px 8px;border:1px solid #2a3441;background:#1b2430;color:#c3cedb;border-radius:8px;cursor:pointer;font-size:14px;white-space:nowrap}
.scope-btn:hover{background:#223042}
.scope-btn.active{background:#2d6cdf;border-color:#2d6cdf;color:#fff}
.scope-btn b{font-weight:600;margin-left:3px;opacity:.85}
.scope-btn.active b{opacity:1}
.scope-hint{flex:1 1 100%;font-size:12px;color:#6c7a8c;line-height:1.6}
/* 解析里的表格与代码块（精讲稿大量使用） */
.explain table.mdt{border-collapse:collapse;margin:8px 0;font-size:13px;white-space:normal;color:#cfe0f5}
.explain table.mdt th,.explain table.mdt td{border:1px solid #2a3441;padding:4px 9px;text-align:left;vertical-align:top}
.explain table.mdt thead th{background:#1b2430;color:#e3e9f0;font-weight:600}
.explain table.mdt tbody tr:nth-child(even){background:#0f1a26}
.explain pre.mdc{background:#0d1319;border:1px solid #2a3441;border-radius:6px;padding:9px 10px;margin:8px 0;overflow:auto;white-space:pre;font-family:Consolas,"Courier New",monospace;font-size:12.5px;line-height:1.55;color:#cfe3ff}
.explain pre.mdc:empty{display:none}
/* 行内公式：matplotlib 渲染的 SVG，黑字透明底，深色主题反色 */
img.eq{vertical-align:middle;margin:0 2px;max-height:2.8em;filter:invert(1)}
html[data-theme="light"] img.eq{filter:none}
@media print{img.eq{filter:none}}
i.gm{font-family:"Cambria Math","Times New Roman",serif;font-style:italic;padding:0 1px}
/* 键盘可达性与动效偏好 */
button:focus-visible,a:focus-visible,input:focus-visible,select:focus-visible,textarea:focus-visible,
.tab:focus-visible,.scope-btn:focus-visible,.opt-line:focus-within{outline:2px solid #7fb2ff;outline-offset:2px}
html[data-theme="light"] button:focus-visible,html[data-theme="light"] a:focus-visible,
html[data-theme="light"] input:focus-visible,html[data-theme="light"] select:focus-visible,
html[data-theme="light"] textarea:focus-visible,html[data-theme="light"] .tab:focus-visible,
html[data-theme="light"] .scope-btn:focus-visible,html[data-theme="light"] .opt-line:focus-within{outline-color:#2563eb}
#markWrongBtn.on{background:#7a4a12;color:#ffd48a}
.kbd-hint{font-size:12px;color:#6c7a8c;margin:2px 0 10px}
@media (prefers-reduced-motion:reduce){
  *,*::before,*::after{transition:none!important;animation:none!important}
}
@media (max-width:600px){
  .kbd-hint{display:none}
}
</style>'''


_MATH = None


def math_table():
    """预渲染的公式表：{greek: {...}, svg: {tex: dataURI}}。缺失时返回空表。"""
    global _MATH
    if _MATH is None:
        p = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'math_svg.json')
        if os.path.exists(p):
            _MATH = json.load(open(p, encoding='utf-8'))
        else:
            print('!! 缺少 math_svg.json，公式将原样显示（先跑 gen_math_svg.py）')
            _MATH = {'greek': {}, 'svg': {}}
    return _MATH


EQ_RE = re.compile(r'\\\((.+?)\\\)')


def prep_math(text):
    r"""把 \\( ... \\) 换成占位标记：单字符 → [[gm:α]]，其余 → [[eqimg:dataURI]]。

    题库保持可读的 LaTeX，只在生成的 HTML 里换成图片，这样数据和呈现分开，
    以后换渲染方式（KaTeX / 手写排版）不用改题库。
    """
    if not text or '\\(' not in text:
        return text
    m = math_table()

    def rep(mo):
        tex = mo.group(1)
        if tex in m['greek']:
            return '[[gm:%s]]' % m['greek'][tex]
        uri = m['svg'].get(tex)
        if uri:
            return '[[eqimg:%s]]' % uri
        # 单个字母（如 \(M\)）直接走斜体文本，不必为它生成 SVG
        if len(tex) == 1 and tex.isalpha():
            return '[[gm:%s]]' % tex
        # 渲染不了的（如矩阵环境）原样显示 .tex 源码，交给页面 md() 换 <code class="tex">
        return '[[tex:%s]]' % tex

    return EQ_RE.sub(rep, text)


def build(course, json_path, out_name, sub=None, book=False, scopes=None, hint='', book_sec_first=False, label=None,
          pick=None, renumber=False, strip_fields=()):
    """生成一门课的刷题页。

    scopes：多套题合在一页时的范围定义，[(set 值, 范围名), ...]，第一项为缺省归属；
            题库里有 set 字段就必须给，否则范围条无从生成。
    hint：范围条下方的说明文字。
    存储键按 course 加后缀，避免同一浏览器里各课程共用一份作答记录、互相覆盖。
    label：页面显示名（h1 / title / 载入提示），默认同 course；改显示名又想保住
           已有作答记录时，course 用旧键名、label 给新显示名。
    pick / renumber / strip_fields：把一份合并题库拆成多页时筛选子集（pick(q) 为真保留）、
           按页面从 1 重新连续编号、去掉只服务于合并页范围条的 set / chapter 字段。
    """
    label = label or course
    qs = json.load(open(json_path, encoding='utf-8'))
    if pick is not None:
        qs = [q for q in qs if pick(q)]
        if renumber:
            for idx, q in enumerate(qs, 1):
                old = q.get('number')
                if 'orig_no' not in q and old not in (None, ''):
                    q['orig_no'] = old
                q['number'] = str(idx)
        for field in strip_fields:
            for q in qs:
                q.pop(field, None)
    # 公式占位替换要在序列化进页面之前做：题库仍是 LaTeX，页面里是渲染好的 SVG
    for q in qs:
        if q.get('title'):
            q['title'] = prep_math(q['title'])
        if q.get('options'):
            q['options'] = [prep_math(str(o)) for o in q['options']]
        # right_answer 故意不替换：填空题拿它做字符串比对，换成 data URI 就判不对了
        if q.get('explain'):
            q['explain'] = prep_math(q['explain'])
    tpl = open(TPL, encoding='utf-8').read()
    i = tpl.index('const bank')
    start = tpl.index('[', i)
    depth, in_str, esc = 0, False, False
    end = None
    for j in range(start, len(tpl)):
        c = tpl[j]
        if in_str:
            if esc:
                esc = False
            elif c == '\\':
                esc = True
            elif c == '"':
                in_str = False
            continue
        if c == '"':
            in_str = True
        elif c == '[':
            depth += 1
        elif c == ']':
            depth -= 1
            if depth == 0:
                end = j + 1
                break

    # 题库数组紧凑序列化：页面直接内嵌 JSON，去掉换行缩进可省 3%—8% 体积，raw_decode 不受影响
    bank_json = json.dumps(qs, ensure_ascii=False, separators=(',', ':'))
    out = tpl[:start] + bank_json + tpl[end:]

    # 题库带 set 字段（多套题合在一页）时：bank 变成 ALL 的当前范围切片，并插入范围切换条
    has_split = any(q.get('set') for q in qs)
    if has_split:
        out = out.replace('const bank =', 'const ALL =', 1)
        cut = start + len(bank_json)          # 这一步必须在跑 PATCHES 之前算，之后下标会变
        out = out[:cut] + '\nlet bank = ALL.slice()' + out[cut:]

    for old, new in PATCHES:
        if old not in out:
            print('!! 补丁未命中:', old[:40])
        out = out.replace(old, new)
    if book:
        for old, new in BOOK_PATCHES + UI_PATCHES:
            if old not in out:
                print('!! 答案册/界面补丁未命中:', old[:40])
            out = out.replace(old, new, 1)
        for old, new in FEATURE_PATCHES:
            if old not in out:
                print('!! 功能扩展补丁未命中:', old[:40])
            out = out.replace(old, new, 1)
        # 回首页入口（放在 h1 上方一行）
        if HOME_LINK[0] not in out:
            print('!! 回首页链接补丁未命中')
        out = out.replace(HOME_LINK[0], HOME_LINK[1], 1)
        # 查询逻辑整段删掉（题号与关键词检索已并入答案册，留着会对不存在元素绑定事件报错）
        out, n = re.subn(r'// ========== 查询 ==========\n.*?searchInput\.addEventListener\([^\n]*\n+',
                         '', out, flags=re.S)
        if n != 1:
            print('!! 查询逻辑删除命中次数异常:', n)
        if book_sec_first:
            out = out.replace('const BOOK_SEC = ', 'const BOOK_SEC_FIRST = true;\nconst BOOK_SEC = ', 1)
    if has_split:
        if not scopes:
            raise SystemExit('%s 的题库带 set 字段，build() 必须传 scopes' % course)
        for old, new in SPLIT_PATCHES:
            if old not in out:
                print('!! 范围补丁未命中:', old[:40])
            out = out.replace(old, new)
        keys = [k for k, _ in scopes]
        btns = '<button class="scope-btn active" data-scope="all">全部 <b>0</b></button>\n' + \
               '\n'.join('<button class="scope-btn" data-scope="%s">%s <b>0</b></button>' % (k, cn)
                         for k, cn in scopes)
        bar = SCOPE_BAR_TPL.replace('__SCOPE_BTNS__', btns).replace('__SCOPE_HINT__', hint or '')
        out = out.replace('<div class="tabs">', bar, 1)
        scope_key = 'bank_scope_v1_%08x' % zlib.crc32(course.encode('utf-8'))
        cn_map = dict(scopes)
        cn_map['all'] = '全部题目'
        js = (SCOPE_JS.replace('__SCOPE_KEY__', scope_key)
                      .replace('__SCOPE_KEYS__', json.dumps(keys, ensure_ascii=False))
                      .replace('__SCOPE_CN__', json.dumps(cn_map, ensure_ascii=False)))
        out = out.replace('// ========== 启动 ==========', js, 1)
    head_extra = DARK_CSS + ((BOOK_CSS + UI_CSS + LIGHT_CSS + FEATURE_CSS) if book else '')
    if book:
        head_extra += MANIFEST_TAGS
    out = out.replace('</head>', (PRE_THEME if book else '') + head_extra + '\n</head>', 1)

    # 抽卷配额按题库实际题量给默认值（不超过一个合理的单卷规模），避免默认值超过题量或一次抽满几百题
    DEFAULT = {'单选题': 20, '多选题': 10, '判断题': 15, '填空题': 10, '简答题': 3, '计算题': 2}
    counts = {}
    for q in qs:
        # 题型有两种写法：模板源是「(单选题, 1 分)」，合并题库是裸的「单选题」，
        # 只按括号取会漏掉后者，导致配额全被算成 0、抽卷时提示「数量为 0」
        raw = str(q.get('type', '')).strip()
        m = re.match(r'^[（(]([^,，)）]+)', raw)
        t = m.group(1).strip() if m else re.split(r'[,，]', raw)[0].strip('()（） ')
        if t:
            counts[t] = counts.get(t, 0) + 1
    for qid, t in [('qSingle', '单选题'), ('qMulti', '多选题'), ('qJudge', '判断题'),
                   ('qBlank', '填空题'), ('qShort', '简答题'), ('qCalc', '计算题')]:
        val = min(counts.get(t, 0), DEFAULT[t])
        out = re.sub(r'(id="%s" type="number" value=")\d+(")' % qid,
                     lambda m: m.group(1) + str(val) + m.group(2), out, count=1)
    out = out.replace('<title>超星离线题库 · 全卷作答版</title>',
                      '<title>%s · 大数据专业复习资料 · 大三上复习科目</title>\n'
                      '<meta name="keywords" content="大数据专业复习资料,大三上复习科目,%s,离线刷题,刷题网站">\n'
                      '<meta name="description" content="%s｜大数据专业复习资料 · 大三上复习科目｜%d 道题在线刷题：答案册、选项乱序、顺序刷题、全卷作答、随机抽卷、模拟考试、错题本，单文件离线可用。">'
                      % (label, label, label, len(qs)))
    # 作答 / 错题 / 抽卷的存储键按课程分家：file:// 下所有本地页面共用一个 localStorage，
    # 沿用同一个键会让 A 课第 5 题的作答显示在 B 课第 5 题上
    ns = '%08x' % zlib.crc32(course.encode('utf-8'))
    for k in ('soilscope_paper_answers_v2', 'soilscope_wrongbook_v1', 'soilscope_exam_v1',
              'soilscope_practice_v1', 'soilscope_tab_v1', 'soilscope_mock_v1', 'soilscope_stats_v1'):
        out = out.replace('"%s"' % k, '"%s_%s"' % (k, ns))
    out = out.replace('__ISSUE_REPO__', ISSUE_REPO).replace('__COURSE_LABEL__', label)
    out = out.replace('<h1>📚 离线题库</h1>', '<h1>📚 %s</h1>' % label)
    loaded = ('✅ %s 载入成功' % label) if label.endswith('题库') else ('✅ %s 题库载入成功' % label)
    out = out.replace('✅ 题库载入成功', loaded)

    # 选择题选项乱序（题面、作答、判分展示、错题本、解析字母联动）
    from option_shuffle import apply_option_shuffle
    out, shuf_miss = apply_option_shuffle(out)
    if shuf_miss:
        print('!! 选项乱序补丁未命中:', course, shuf_miss)

    out_dir = os.path.join(OUT_DIR, sub) if sub else OUT_DIR
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, out_name)
    open(path, 'w', encoding='utf-8').write(out)
    print('%s -> %s  %d 题  %.0f KB' % (course, path, len(qs), os.path.getsize(path) / 1024))


NET_SCOPES = [('exam', '试卷真题'), ('exam_a', '计算机专业考试卷'), ('recite', '背诵册'),
              ('calc', '计算册'), ('copy', '真题复制'), ('txt408', '408 题库')]
NET_HINT = ('试卷真题＝原试卷照片 OCR 的 15 道（那次期末的零散真题）；'
            '计算机专业考试卷＝《17-试卷A整理与解答》整套期末卷 34 道（2024—2025 学年第一学期 2022 级，'
            '填空 11 + 判断 10 + 选择 10 + 简答 3；简答原卷第 3、4 题照片缺失未收录）；'
            '背诵册＝《14-背诵册》里 29 道名词解释 / 三要素 / 原理叙述题；'
            '计算册＝《15-计算册》里 35 道计算与综合题（原 36 道，教材 4-65 题面前缀 225.2.17 属 D 类组播地址、'
            '无法作单播子网，已删；背诵册＋计算册＝原《七章重点题精讲》65 道中的 64 道，题干为教材原题、解析含完整推导）；'
            '真题复制＝照 15 道真题的出法，给计算册每题配一道同考点、换数据的新题（36 道，含原 4-65 对应的 K-29；'
            '先用计算册练通解法，再用这套换数据自测）；408 题库＝计算机网络题库.txt 导入的 401 道'
            '（原 397 道，2026-12-16 核对源文件补回漏收的 4 道：3-1、4-4、5-10、6-39，题号 548—551 接在末尾）。'
            '切换范围不影响已作答记录（按题号保存），错题本始终覆盖全部题目。')

DMML_SCOPES = [('dm', '数据挖掘'), ('ml', '机器学习'), ('paper', '随堂真题')]
DMML_HINT = ('数据挖掘＝数据挖掘习题、试题一、单选三份 doc 共 146 题（单选 77 + 判断 1 + 填空 38 + 简答 30；'
             '《数据挖掘习题题.doc》第一至六章灰底词句按原卷改回 38 道填空题（保留多空），'
             '第一章第 10 条原文未标灰、保留为判断题 1 道；简答 30 道＝习题题 20 + 试题一 10）；'
             '机器学习＝期末测试练习题 1—4 与新增题库两份共 225 题（单选 81 + 多选 63 + 判断 71 + 填空 2 + 简答 4 + 综合论述 4，'
             '按源卷分节区分：简答题 4 道、讨论题（综合论述）4 道，两类不是同一题型）；'
             '随堂真题＝《机器学习随堂考试试卷（两套汇编含答案）》原卷 20 题（试卷一 单选 4 + 判断 5 + 填空 2 + 简答 1，'
             '试卷二 单选 5 + 简答 3；题干、选项、答案照原件，一份答案册里可当考前最后一遍）；'
             '三门在同一页里用上方范围切换，题号全局连续（数据挖掘 1—138 与 384—391，机器学习 139—363，随堂真题 364—383）；'
             '384—388 是 2026-12-16 核对源文件补回的《数据挖掘试题一》5 道（辨析 1、4，综述 2、3，讨论 3）；'
             '389—391 是同日二次核对补入的 3 道：389 源卷单选 51「Gini 公式」（源卷选项公式未保存，按教材补全选项）、'
             '390「分类器设计阶段 3 个过程」、391「ID3 缺点」（后两题原先被串在第 122、123 题答案里，已拆成独立题）；'
             '全部追加在末尾以免移动旧题号；作答记录按题号保存，切范围不丢。')

BIGDATA_THEORY_SCOPES = [('ch01', '第1章 概述'), ('ch02', '第2章 Hadoop'), ('ch03', '第3章 HDFS'),
                          ('ch04', '第4章 HBase'), ('ch05', '第5章 NoSQL'), ('ch06', '第6章 云数据库'),
                          ('ch07', '第7章 MapReduce'), ('ch09', '第9章 Hive'), ('ch10', '第10章 Spark'),
                          ('ch11', '第11章 流计算'), ('ch12', '第12章 Flink')]
BIGDATA_THEORY_HINT = ('大数据原理理论考试 345 题（单选 133 + 多选 123 + 判断 8 + 填空 56 + 简答 25）；'
                       '按教材章节分 11 个范围（原卷没有第 8 章），题号与 大数据原理/dashuju.html 一致；'
                       '每题解析为答案 + 解析 + 记忆点 / 英文 / 例子 / 延伸四块，题型统一判分，切换范围不丢已作答记录。'
                       '实验原理 78 题已拆到独立页面《大数据原理实验原理题库》。')

if __name__ == '__main__':
    banks = os.path.join(HERE, 'banks')
    build('数据挖掘与机器学习', os.path.join(banks, 'data-mining-ml.json'),
          'data-mining-ml.html', book=True,
          scopes=DMML_SCOPES, hint=DMML_HINT, book_sec_first=True)
    build('大数据原理理论考试题库', os.path.join(banks, 'bigdata.json'),
          'bigdata-theory.html', book=True,
          scopes=BIGDATA_THEORY_SCOPES, hint=BIGDATA_THEORY_HINT,
          label='大数据原理理论考试题库',
          pick=lambda q: q.get('set') != 'lab')
    build('大数据原理实验原理题库', os.path.join(banks, 'bigdata.json'),
          'bigdata-lab.html', book=True,
          label='大数据原理实验原理题库',
          pick=lambda q: q.get('set') == 'lab', renumber=True,
          strip_fields=('set', 'chapter'))
    build('计算机网络', os.path.join(banks, 'computer-network.json'),
          'computer-network.html', book=True,
          scopes=NET_SCOPES, hint=NET_HINT)
    build('数据采集与预处理', os.path.join(banks, 'data-collection.json'),
          'data-collection.html', book=True)

    # 最后重建首页：扫描各课程页，自动收录成卡片（新加课程不用手改首页）
    import build_index
    build_index.build()
