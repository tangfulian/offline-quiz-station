# -*- coding: utf-8 -*-
"""选择题选项乱序：给生成的刷题页打补丁。

设计要点
--------
1. 打乱单选题、多选题的选项，六个位置全覆盖：答案册（全题与全题答案）、
   顺序刷题、全卷作答、随机抽卷、错题重做、错题本；判断题（对/错）、
   填空题、简答题的选项不参与。答案册的打印会临时还原原序（印出来对源卷）。
   题面本身拿 A—D 当对象名的个别题（CDMA 站点、主机 A/B、A 班/B 班）由
   OPT_LOCK_RES 锁定，不参与乱序，解析也不换算。
2. 内部一律以「原卷字母」为准：作答记录 paperAns / examAns、错题本 wrongBook
   存的还是原卷字母，判分逻辑（normAnswer）不动；只在渲染时把原卷字母映射成
   当前展示字母。这样刷新、切开关、切换范围都不会丢或错判已存作答。
3. 解析里大量按字母引用选项（“为什么是 A”“B 错在……”），乱序后必须同步换字母，
   否则答案与解析对不上。remapExplain() 在原始 markdown 上把独立的 A—F 换成
   展示字母（映射里没有的字母原样保留，故 4 选项题的 E/F 不受影响），并处理
   「答案 ABCE」这类连续字母答案；但解析里还有「参数 C」「B 字节」「A 类地址」
   「C(4,3)」「血型 A/B/O」等并非选项的字母，用 OPT_KEEP_RES 逐类保护，并用
   OPT_PLAIN_RE 跳过整题字母全是变量的几道题（详见 remapExplain）。
4. 每道题的乱序结果按题号+选项文本缓存在当前页面内存里（OPT_PERM），
   一次打开内不会重排；刷新页面才换一种排列。开关状态存在 localStorage（键 opt_shuffle_v2，
   2026-12-16 从 v1 改名，避免此前试开关留下的「关」被一直沿用），切换后刷新页面生效。
"""
import re

HELPERS = r'''// ========== 选择题选项乱序 ==========
// 内部作答记录一律存原卷字母，只在展示层映射；解析里的选项字母引用同步换算。
const SHUF_PREF_KEY = "opt_shuffle_v2";
let OPT_SHUFFLE = true;
try { OPT_SHUFFLE = localStorage.getItem(SHUF_PREF_KEY) !== "0"; } catch(e){}
const OPT_PERM = new Map();
// 题面本身拿 A/B/C/D 当对象名（CDMA 站点、主机 A/主机 B、A 班/B 班）的题：
// 这些题的选项与解析里字母天然有歧义，不参与乱序、解析也不换算。
const OPT_LOCK_RES = [
  /站点A、B、C通过CDMA共享链路/,
  /主机 A 的 IP 地址为 192\.168\.1\.1/,
  /若 A 的 ARP 缓存中没有 B 的映射/,
  /主机 A 向主机 B 连续发送两个 TCP 报文段/,
  /ARP 协议的作用是/,
  /B的成绩更为优秀/
];
const OPT_LOCK_CACHE = new Map();
function optLocked(q){
  const k = String(q.number) + "|" + (q.options || []).join("|");
  let v = OPT_LOCK_CACHE.get(k);
  if (v === undefined){
    const sig = k + "|" + String(q.title || "");
    v = OPT_LOCK_RES.some(re => re.test(sig));
    OPT_LOCK_CACHE.set(k, v);
  }
  return v;
}
function isChoiceQ(q){ const t = qtype(q); return (t === "单选题" || t === "多选题") && !optLocked(q); }
function optPerm(q){
  const n = ((q && q.options) || []).length;
  if (n < 2) return null;
  const key = String(q.number) + "|" + q.options.join("\u0001");
  let p = OPT_PERM.get(key);
  if (!p){
    const id = Array.from({length:n}, (_, i) => i);
    let tries = 0;
    do {
      p = id.slice();
      for (let i = n - 1; i > 0; i--){
        const j = Math.floor(Math.random() * (i + 1));
        [p[i], p[j]] = [p[j], p[i]];
      }
      tries++;
    } while (tries < 20 && p.every((x, i) => x === i));
    OPT_PERM.set(key, p);
  }
  return p;
}
function optRows(q){
  const opts = (q && q.options) || [];
  const perm = (isChoiceQ(q) && OPT_SHUFFLE) ? optPerm(q) : null;
  const order = perm || opts.map((_, i) => i);
  return order.map((oi, k) => {
    const o = opts[oi];
    return { L: String.fromCharCode(65 + k), orig: optLetter(o), body: optBody(o) };
  });
}
function origToShow(q){
  if (!(isChoiceQ(q) && OPT_SHUFFLE)) return null;
  const m = {};
  optRows(q).forEach(r => { if (r.orig) m[r.orig] = r.L; });
  return Object.keys(m).length ? m : null;
}
function showMine(q, v){
  const s = Array.isArray(v) ? v.join("") : (v || "");
  if (!isChoiceQ(q) || !OPT_SHUFFLE) return s;
  const m = origToShow(q);
  return m ? String(s).split("").map(c => m[c] || c).join("") : s;
}
function shownAnswer(q){
  if (!isChoiceQ(q) || !OPT_SHUFFLE) return prettyAnswer(q);
  const m = origToShow(q);
  if (!m) return prettyAnswer(q);
  const a = String(q.right_answer || "").trim().replace(/\s+/g, "").toUpperCase();
  return a.split("").map(c => m[c] || c).join("");
}
// 答案册的答案行：简答题保留原换行，其余走 shownAnswer（判断题仍是「A. 对」）
function bookAnsShown(q){
  const t = qtype(q);
  if (t === "简答题" || t === "综合论述题") return String(q.right_answer || "").trim();
  return shownAnswer(q);
}
// 解析中 A—D 非选项含义的题（整题跳过换算）：Gram 矩阵通道数 C、YOLO 框数 B、
// SVM 惩罚参数 C、MDP 动作 A、约束法事件 A/B、HMM 参数 A/B 等
const OPT_PLAIN_RE = /^(?:Gram 矩阵为|YOLO 输出 7×7|SVM 性能取决于|C 权衡分类|MDP 由状态|基于约束的方法通过|HMM 三个基本问题是)/;
const OPT_KEEP_RES = [
  /\[\[[^\]]+\]\]/g,                       // 公式占位 / data URI
  /```[\s\S]*?```/g,                       // 代码块
  /`[^`\n]*`/g,                            // 行内代码
  /「A, B, C, D, （A）」/g,                 // 389 题源卷原件说明
  /'[A-D]'/g,                              // SQL 字面量 'A'
  /\d+(?:\.\d+)?\s*B(?![A-Za-z])/g,        // 字节单位 58 B、500B
  /C\+\+/g,
  /C#/g,
  /(?<![A-Za-z0-9_])[A-D]\s*类(?:地址|首位|前)/g,  // A 类地址 / B 类前 2 位
  /（A\s*记录）/g,                          // DNS A 记录
  /(?<![A-Za-z0-9_])[A-D]\s*库/g,           // A 库 / B 库（数据源）
  /(?<![A-Za-z0-9_])C\s*库/g,               // C 库（C 语言库）
  /(?<![A-Za-z0-9_])[A-D]\s*扩展/g,         // 基于 C 扩展（C 语言）
  /血型\s*[A-D]\/[A-D]\/O/g,
  /模糊\s*C\s*均值/g,
  /C\s*\(\s*(?:\d+|[nNkK])\s*,/g,          // 组合数 C(4,3)、C(n,3)
  /C\s*×/g,                                // C×C
  /B\s*个框/g,
  /C\s*指/g,
  /比\s*C\s*(?:慢|快)/g,                      // 数据采集 #62「比 C 慢一个量级」（C 语言）
  /(?<![A-Za-z0-9_])C\s*语言/g,               // C 语言（不是选项 C）
  /proximity\s*\(Ci,\s*C\)/g,
  /C\s*的邻近/g,
  /A\s*→\s*B/g,                            // 关联规则 lift=A→B
  /买\s*[A-D](?![A-Za-z])/g,
  /[A-D]\s*的支持度/g,
  /(?<![A-Za-z0-9_])C\s*=/g,               // 奈氏准则 C = 2W·log2(V)
  /[A-D]\s*→\s*R\d/g,
  /R\d\s*→\s*[A-D](?![A-Za-z])/g,
  /A\s*与\s*B\s*是否独立/g,
  /\(\s*S,\s*A,\s*P,\s*R,\s*γ\s*\)/g,
  /A\s*动作/g,
  /A、B、π/g
];
function remapExplain(q, text){
  let t = String(text == null ? "" : text);
  if (!(isChoiceQ(q) && OPT_SHUFFLE)) return t;
  if (OPT_PLAIN_RE.test(t)) return t;
  const m = origToShow(q);
  if (!m) return t;
  const keep = [];
  const tok = s => { keep.push(s); return "\u0000" + (keep.length - 1) + "\u0001"; };
  for (const re of OPT_KEEP_RES) t = t.replace(re, tok);
  // 连续字母答案（如「答案 ABCE」）：仅当每个字母都是该题原卷选项字母时才整体换算，
  // 避免误改 CSMA/CD、EM 等含字母的缩写（其中有不属于映射的字母就不动）
  t = t.replace(/((?:正确答案|答案|选)\s*[：:]?\s*)([A-F]{2,8})(?![A-Za-z0-9_])/g, (all, pre, run) => {
    const cs = run.split("");
    return cs.every(c => m[c]) ? pre + cs.map(c => m[c]).join("") : all;
  });
  t = t.replace(/(?<![A-Za-z0-9_])[A-F](?![A-Za-z0-9_])/g, c => m[c] || c);
  return t.replace(/\u0000(\d+)\u0001/g, (_, i) => keep[+i]);
}
(function initOptShuffle(){
  const el = document.getElementById("shuffleOpt");
  if (!el) return;
  el.checked = OPT_SHUFFLE;
  el.addEventListener("change", ()=>{
    OPT_SHUFFLE = el.checked;
    try { localStorage.setItem(SHUF_PREF_KEY, OPT_SHUFFLE ? "1" : "0"); } catch(e){}
    location.reload();
  });
})();

'''

BAR_HTML = '''<div class="opt-bar" id="optBar">
<label class="opt-sw" for="shuffleOpt"><input type="checkbox" id="shuffleOpt" checked> 🔀 选择题选项乱序</label>
<span class="opt-tip">开启后：单选题 / 多选题的选项在每次打开页面时随机重排，答案册、刷题、全卷、抽卷、错题本里的作答记录、标准答案与解析字母同步换算（答案册打印时临时还原原序）；判断题、填空题、简答题保持原序。题面本身拿 A/B/C/D 当对象名的个别题（如 CDMA 站点、主机 A/主机 B、A 班/B 班）不参与乱序，避免字母歧义。</span>
</div>
'''

CSS = '''<style id="optshuf">
.opt-bar{display:flex;align-items:center;flex-wrap:wrap;gap:8px;margin:0 0 12px}
.opt-sw{display:inline-flex;align-items:center;gap:6px;padding:7px 10px;border:1px solid #2a3441;border-radius:8px;background:#161d26;color:#c3cedb;font-size:14px;cursor:pointer;user-select:none;white-space:nowrap}
.opt-sw input{accent-color:#2d6cdf;width:15px;height:15px;margin:0;padding:0;flex:0 0 auto}
.opt-tip{font-size:12px;color:#6c7a8c;line-height:1.5;flex:1 1 220px}
html[data-theme="light"] .opt-sw{background:#fff;border-color:#d1d5db;color:#374151}
html[data-theme="light"] .opt-tip{color:#6b7280}
@media (max-width:600px){.opt-bar{margin-bottom:10px}.opt-tip{display:none}.opt-sw{padding:6px 9px;font-size:13px}}
</style>
'''


def apply_option_shuffle(out):
    """在最终 HTML 上打乱序补丁；返回 (新HTML, 失败列表)。"""
    misses = []

    def rep(old, new, count=1):
        nonlocal out
        n = out.count(old)
        if n < count:
            misses.append((old[:70].replace('\n', ' '), n))
            return
        out = out.replace(old, new, count)

    # 1) 工具函数 + 开关初始化
    rep('function prettyAnswer(q){', HELPERS + 'function prettyAnswer(q){')

    # 2) 开关条与样式
    rep('<div class="tabs">', BAR_HTML + '<div class="tabs">')
    rep('</head>', CSS + '</head>')

    # 3) 顺序刷题（含错题本卡片共用 renderCard）
    rep('''  if (item.options && item.options.length){
    optHtml = item.options.map(o=>`<div class="opt"><b>${esc(optLetter(o))}.</b> ${md(optBody(o))}</div>`).join("");
  }''',
        '''  if (item.options && item.options.length){
    optHtml = optRows(item).map(r=>`<div class="opt"><b>${esc(r.L)}.</b> ${md(r.body)}</div>`).join("");
  }''')
    rep('''    ${showAnswer ? `<div class="ans">✅ 标准答案：${esc(prettyAnswer(item))||"（无）"}</div>
      <div class="explain">📖 解析：
${md(item.explain||"暂无解析")}</div>` : ""}''',
        '''    ${showAnswer ? `<div class="ans">✅ 标准答案：${esc(shownAnswer(item))||"（无）"}</div>
      <div class="explain">📖 解析：
${md(remapExplain(item, item.explain||"暂无解析"))}</div>` : ""}''')

    # 4) 全卷作答
    rep('''      body = q.options.map(o=>{
        const L = optLetter(o);
        const picked = Array.isArray(v) ? v.includes(L) : (v === L);
        return `<label class="opt-line${picked?" picked":""}">
          <input type="${inputType}" name="q${idx}" value="${L}" data-idx="${idx}" data-num="${esc(num)}" ${picked?"checked":""}>
          <b>${esc(L)}.</b> ${md(optBody(o))}</label>`;
      }).join("");''',
        '''      body = optRows(q).map(r=>{
        const picked = Array.isArray(v) ? v.includes(r.orig) : (v === r.orig);
        return `<label class="opt-line${picked?" picked":""}">
          <input type="${inputType}" name="q${idx}" value="${esc(r.orig)}" data-idx="${idx}" data-num="${esc(num)}" ${picked?"checked":""}>
          <b>${esc(r.L)}.</b> ${md(r.body)}</label>`;
      }).join("");''')
    rep('''    const mine = Array.isArray(paperAns[q.number]) ? paperAns[q.number].join("") : (paperAns[q.number]||"");
    const label = {right:"✅ 正确", wrong:"❌ 错误", manual:"🟡 对照参考", blank:"⬜ 未作答"}[r.st];''',
        '''    const mine = Array.isArray(paperAns[q.number]) ? paperAns[q.number].join("") : (paperAns[q.number]||"");
    const mineShow = showMine(q, mine);
    const label = {right:"✅ 正确", wrong:"❌ 错误", manual:"🟡 对照参考", blank:"⬜ 未作答"}[r.st];''')
    rep('''    after.innerHTML = `
      <div class="result-line">你的作答：<span class="mine">${esc(mine)||"未作答"}</span></div>
      <div class="ans">✅ 标准答案：${esc(prettyAnswer(q))||"（题库未给答案）"}</div>
      <div class="explain">📖 解析：
${md(q.explain||"暂无解析")}</div>`;''',
        '''    after.innerHTML = `
      <div class="result-line">你的作答：<span class="mine">${esc(mineShow)||"未作答"}</span></div>
      <div class="ans">✅ 标准答案：${esc(shownAnswer(q))||"（题库未给答案）"}</div>
      <div class="explain">📖 解析：
${md(remapExplain(q, q.explain||"暂无解析"))}</div>`;''')

    # 5) 随机抽卷
    rep('''    body = q.options.map(o=>{
      const L = optLetter(o);
      const picked = Array.isArray(v) ? v.includes(L) : (v === L);
      return `<label class="opt-line${picked?" picked":""}">
        <input type="${inputType}" name="e${idx}" value="${L}" data-idx="${idx}" data-num="${esc(q.number)}" ${picked?"checked":""}>
        <b>${esc(L)}.</b> ${md(optBody(o))}</label>`;
    }).join("");''',
        '''    body = optRows(q).map(r=>{
      const picked = Array.isArray(v) ? v.includes(r.orig) : (v === r.orig);
      return `<label class="opt-line${picked?" picked":""}">
        <input type="${inputType}" name="e${idx}" value="${esc(r.orig)}" data-idx="${idx}" data-num="${esc(q.number)}" ${picked?"checked":""}>
        <b>${esc(r.L)}.</b> ${md(r.body)}</label>`;
    }).join("");''')
    rep('''    const mine = Array.isArray(examAns[q.number]) ? examAns[q.number].join("") : (examAns[q.number] || "");
''',
        '''    const mine = Array.isArray(examAns[q.number]) ? examAns[q.number].join("") : (examAns[q.number] || "");
    const mineShow = showMine(q, mine);
''')
    rep('''      after.innerHTML = `
        <div class="result-line">你的作答：<span class="mine">${esc(mine)||"未作答"}</span></div>
        <div class="ans">✅ 标准答案：${esc(prettyAnswer(q))||"（题库未给答案）"}</div>
        <div class="explain">📖 解析：
${md(q.explain||"暂无解析")}</div>`;''',
        '''      after.innerHTML = `
        <div class="result-line">你的作答：<span class="mine">${esc(mineShow)||"未作答"}</span></div>
        <div class="ans">✅ 标准答案：${esc(shownAnswer(q))||"（题库未给答案）"}</div>
        <div class="explain">📖 解析：
${md(remapExplain(q, q.explain||"暂无解析"))}</div>`;''')

    # 6) 错题本
    rep('''    const opts = (q.options || []).map(o =>
      `<div class="opt"><b>${esc(optLetter(o))}.</b> ${md(optBody(o))}</div>`).join("");''',
        '''    const opts = optRows(q).map(r =>
      `<div class="opt"><b>${esc(r.L)}.</b> ${md(r.body)}</div>`).join("");''')
    rep('''      <div class="result-line">你的作答：<span class="mine">${esc(mine) || "未作答"}</span></div>
      <div class="ans">✅ 标准答案：${esc(prettyAnswer(q))}</div>
      <div class="explain">📖 解析：
${md(q.explain || "暂无解析")}</div>''',
        '''      <div class="result-line">你的作答：<span class="mine">${esc(showMine(q, mine)) || "未作答"}</span></div>
      <div class="ans">✅ 标准答案：${esc(shownAnswer(q))}</div>
      <div class="explain">📖 解析：
${md(remapExplain(q, q.explain || "暂无解析"))}</div>''')

    # 7) 答案册（全题与全题答案）：选项、标绿、答案行、解析同步乱序；打印时临时还原原序
    rep('''  const opts = (q.options||[]).map(o=>{
    const L = optLetter(o);
    const ok = L && key && String(key).indexOf(L) >= 0;
    return `<div class="ab-opt${ok?" ok":""}">${L?`<b>${esc(L)}.</b> `:""}${md(optBody(o))}</div>`;
  }).join("");''',
        '''  const opts = optRows(q).map(r=>{
    const ok = r.orig && key && String(key).indexOf(r.orig) >= 0;
    return `<div class="ab-opt${ok?" ok":""}">${r.orig?`<b>${esc(r.L)}.</b> `:""}${md(r.body)}</div>`;
  }).join("");''')
    rep('<div class="ab-ans"><b>答案</b>　${md(bookAns(q))||"（题库未给答案）"}</div>',
        '<div class="ab-ans"><b>答案</b>　${md(bookAnsShown(q))||"（题库未给答案）"}</div>')
    rep('${ex?`<div class="ab-explain" hidden>${md(ex)}</div>`:""}',
        '${ex?`<div class="ab-explain" hidden>${md(remapExplain(q, ex))}</div>`:""}')
    rep('  if (pb) pb.onclick = ()=>window.print();',
        '''  if (pb) pb.onclick = ()=>{
    if (!OPT_SHUFFLE){ window.print(); return; }
    OPT_SHUFFLE = false; renderBook(); window.print(); OPT_SHUFFLE = true; renderBook();
  };''')

    return out, misses


if __name__ == '__main__':
    import io
    import sys
    for p in sys.argv[1:]:
        s = io.open(p, encoding='utf-8').read()
        n, miss = apply_option_shuffle(s)
        print(p, 'misses:', miss)
