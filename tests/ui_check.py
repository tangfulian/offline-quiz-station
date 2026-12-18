# -*- coding: utf-8 -*-
"""界面回归检查（可选，需要 Playwright + Chromium）。

用法：
    pip install playwright && playwright install chromium
    python tests/ui_check.py

覆盖冒烟检查覆盖不到的行为：标签切换与记忆、顺序刷题快捷键 / 位置恢复、
错题本联动、答案册搜索防抖与高亮、遮答案自测、选项乱序不破坏增强解析、
首页筛选、移动端无横向溢出、控制台零报错。
"""
import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
COURSES = [
    ('data-mining-ml.html', 391),
    ('bigdata-theory.html', 345),
    ('bigdata-lab.html', 78),
    ('data-collection.html', 315),
    ('computer-network.html', 550),
]
LABELS = ('**记忆点**', '**英文**', '**例子**', '**延伸**')
# computer-network 只有个别题带增强解析；其余三门应每题都有四块
ALL_ENRICHED = {'data-mining-ml.html', 'bigdata-theory.html', 'bigdata-lab.html', 'data-collection.html'}


def main():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print('未安装 playwright，跳过界面检查。')
        print('  pip install playwright && playwright install chromium')
        return 0

    fails = []

    def check(cond, msg):
        if not cond:
            fails.append(msg)
            print('  FAIL', msg)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        # 1) 五个课程页：加载无报错、题量一致、增强解析四块各出现一次且不被乱序改写
        for fname, expect_n in COURSES:
            ctx = browser.new_context(viewport={'width': 1280, 'height': 900})
            pg = ctx.new_page()
            errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
            pg.goto((ROOT / 'courses' / fname).resolve().as_uri())
            pg.wait_for_timeout(350)
            r = pg.evaluate('''([labs, strict]) => {
              const B = (typeof bank !== 'undefined' && bank.length) ? bank : ALL;
              let badLabels = 0, remapped = 0, labelBroken = 0;
              for (const q of B) {
                const e = q.explain || '';
                for (const l of labs) {
                  const c = e.split(l).length - 1;
                  if (c > 1 || (strict && c !== 1)) badLabels++;
                }
                if (typeof isChoiceQ === 'function' && isChoiceQ(q) && typeof remapExplain === 'function') {
                  const rr = remapExplain(q, e);
                  for (const l of labs) if (e.includes(l) !== rr.includes(l)) labelBroken++;
                  for (const ln of e.split('\\n')) if (labs.some(l => ln.startsWith(l)) && !rr.includes(ln)) remapped++;
                }
              }
              return {n: B.length, badLabels, remapped, labelBroken};
            }''', [list(LABELS), fname in ALL_ENRICHED])
            check(r['n'] == expect_n, '%s 题量 %s != %s' % (fname, r['n'], expect_n))
            check(r['badLabels'] == 0, '%s 有 %s 处增强标签数量异常' % (fname, r['badLabels']))
            check(r['labelBroken'] == 0, '%s 乱序换算丢失了增强标签' % fname)
            # 大数据原理的增强解析刻意不写独立选项字母：乱序后应整行保持不变
            if fname in ('bigdata-theory.html', 'bigdata-lab.html'):
                check(r['remapped'] == 0, '%s 有 %s 行增强解析被乱序改写' % (fname, r['remapped']))
            check(not errs, '%s 控制台报错：%s' % (fname, errs[:2]))
            ctx.close()

        # 2) 交互：快捷键、位置记忆、错题联动、搜索防抖、遮答案、主题
        ctx = browser.new_context(viewport={'width': 1280, 'height': 900})
        pg = ctx.new_page()
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        pg.goto((ROOT / 'courses' / 'computer-network.html').resolve().as_uri())
        pg.wait_for_timeout(350)

        pg.locator('.tab[data-tab="practice"]').click()
        pg.fill('#jumpInput', '156')
        pg.keyboard.press('Enter')
        pg.wait_for_timeout(150)
        check('题号 156' in pg.locator('#practiceInfo').inner_text(), '跳转 156 失败：' + pg.locator('#practiceInfo').inner_text())
        pg.keyboard.press('s')
        pg.wait_for_timeout(120)
        check(pg.locator('#practiceCard .explain').count() == 1, 'S 快捷键未展开解析')
        check(len(pg.locator('#practiceCard .explain').inner_text()) > 10, '解析未渲染')
        check(pg.locator('#toggleAnsBtn').inner_text() == '隐藏答案 & 解析', '答案按钮文案未切换')
        pg.keyboard.press('ArrowRight')
        pg.wait_for_timeout(120)
        check('题号 157' in pg.locator('#practiceInfo').inner_text(), '→ 未切到下一题')
        pg.keyboard.press('w')
        pg.wait_for_timeout(150)
        check('(1)' in pg.locator('#tabWrong').inner_text(), 'W 标记错题未写入错题本')
        check(pg.locator('#markWrongBtn').inner_text() == '取消错题标记', '错题按钮状态未更新')

        # 刷新：恢复到「顺序刷题」标签与第 157 题
        pg.reload()
        pg.wait_for_timeout(450)
        check('顺序刷题' in pg.locator('.tab.active').inner_text(), '刷新后未恢复上次标签')
        check('题号 157' in pg.locator('#practiceInfo').inner_text(), '刷新后未恢复刷题位置')

        # 答案册搜索：防抖后筛出 TCP 且高亮，Esc 清空
        pg.locator('.tab[data-tab="book"]').click()
        pg.wait_for_timeout(120)
        pg.keyboard.press('/')
        check(pg.evaluate('document.activeElement.id') == 'bookSearch', '/ 未聚焦答案册搜索框')
        pg.keyboard.type('TCP')
        pg.wait_for_timeout(260)
        stat = pg.locator('#bookStat').inner_text()
        check('筛出' in stat and pg.locator('#bookWrap .ab-item').count() > 0, '答案册搜索无结果：' + stat)
        check(pg.locator('#bookWrap mark').count() > 0, '答案册搜索未标黄')
        pg.keyboard.press('Escape')
        pg.wait_for_timeout(180)
        check(pg.locator('#bookSearch').input_value() == '', 'Esc 未清空搜索框')
        # 遮答案自测
        pg.locator('#bookMask').check()
        check(pg.evaluate("document.getElementById('bookWrap').classList.contains('masked')"), '遮答案自测未生效')
        pg.locator('#bookMask').uncheck()

        # 主题切换 + 持久化
        pg.click('#themeBtn')
        pg.wait_for_timeout(100)
        check(pg.evaluate('document.documentElement.dataset.theme') == 'light', '主题未切到浅色')
        pg.reload()
        pg.wait_for_timeout(350)
        check(pg.evaluate('document.documentElement.dataset.theme') == 'light', '浅色主题未持久化')
        check(not errs, '交互过程控制台报错：%s' % errs[:2])
        ctx.close()

        # 2b) 新功能：模拟考试、题目纠错、章节薄弱统计
        ctx = browser.new_context(viewport={'width': 1280, 'height': 900})
        pg = ctx.new_page()
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        pg.on('dialog', lambda d: d.accept())
        pg.goto((ROOT / 'courses' / 'computer-network.html').resolve().as_uri())
        pg.wait_for_timeout(350)
        pg.locator('.tab[data-tab="mock"]').click()
        pg.locator('#mockStartBtn').click()
        pg.wait_for_timeout(250)
        check(pg.locator('#mockWrap .card').count() == 30, '模拟考试默认应有 30 题')
        check(pg.locator('#mockTimer').is_visible() and '剩余时间' in pg.locator('#mockTimer').inner_text(), '模拟考试倒计时未显示')
        pg.locator('#mockSubmitBtn').click()
        pg.wait_for_timeout(300)
        check('客观题正确' in pg.locator('#mockSummary').inner_text(), '模拟考试交卷后无得分报告')
        pg.locator('.tab[data-tab="book"]').click()
        pg.wait_for_timeout(150)
        pg.evaluate("window.__opened=''; window.open=function(u){window.__opened=u; return null;};")
        pg.locator('.ab-report-btn').first.click()
        pg.wait_for_timeout(120)
        u = pg.evaluate('window.__opened')
        check('github.com' in u and 'issues/new' in u, '题目纠错未打开预填 Issue')
        pg.evaluate('''() => {
          paperAns = {}; paperSubmitted = false; paperStatus = {};
          var all = (typeof ALL !== 'undefined') ? ALL : bank, n = 0;
          all.forEach(function(q){
            if (n >= 6 || !isObjective(q)) return;
            var t = qtype(q);
            if (t !== '单选题' && t !== '判断题') return;
            var key = normAnswer(q);
            paperAns[q.number] = (key === 'A') ? 'B' : 'A';
            n++;
          });
          save();
        }''')
        pg.wait_for_timeout(150)
        check('章节正确率' in pg.locator('#weakBox').inner_text() and pg.locator('#weakBox .weak-chip').count() > 0,
              '章节薄弱统计未显示')
        check(not errs, '新功能过程控制台报错：%s' % errs[:2])
        ctx.close()

        # 3) 首页：4 张卡片、/ 过滤、Esc 还原、链接可进入
        ctx = browser.new_context(viewport={'width': 1280, 'height': 900})
        pg = ctx.new_page()
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto((ROOT / 'index.html').resolve().as_uri())
        pg.wait_for_timeout(300)
        check(pg.locator('a.course').count() == 5, '首页题库卡片数量不为 5')
        pg.keyboard.press('/')
        check(pg.evaluate('document.activeElement.id') == 'q', '/ 未聚焦首页搜索框')
        pg.keyboard.type('网络')
        pg.wait_for_timeout(120)
        check(pg.locator('a.course:visible').count() == 1, '首页筛选「网络」应只剩 1 门')
        pg.keyboard.press('Escape')
        pg.wait_for_timeout(120)
        check(pg.locator('a.course:visible').count() == 5, 'Esc 后首页筛选未还原')
        check(not errs, '首页控制台报错：%s' % errs[:2])
        ctx.close()

        # 4) 移动端 390px：五个课程页无页面级横向溢出
        for fname, _ in COURSES:
            ctx = browser.new_context(viewport={'width': 390, 'height': 844})
            pg = ctx.new_page()
            pg.goto((ROOT / 'courses' / fname).resolve().as_uri())
            pg.wait_for_timeout(350)
            r = pg.evaluate('() => ({sw: document.documentElement.scrollWidth, iw: window.innerWidth})')
            check(r['sw'] <= r['iw'] + 1, '%s 390px 出现横向滚动：%s > %s' % (fname, r['sw'], r['iw']))
            ctx.close()

        browser.close()

    if fails:
        print('\n界面检查失败 %d 项' % len(fails))
        return 1
    print('\n界面检查全部通过：五个课程页 + 首页 + 移动端 390px。')
    return 0


if __name__ == '__main__':
    sys.exit(main())
