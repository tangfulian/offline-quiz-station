# -*- coding: utf-8 -*-
"""离线刷题站产物冒烟检查（仅用标准库，无需安装依赖）。

用法：python tests/smoke_check.py
校验：课程页存在 / 题量与预期一致 / 题目字段完整 / 页面自包含 / 关键功能入口 /
      首页索引与课程页互相链接 / 解析增强标签数量。
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COURSES = os.path.join(ROOT, 'courses')

EXPECTED = {
    'data-mining-ml.html': (391, '数据挖掘与机器学习'),
    'bigdata-theory.html': (345, '大数据原理理论考试题库'),
    'bigdata-lab.html': (78, '大数据原理实验原理题库'),
    'data-collection.html': (315, '数据采集与预处理'),
    'computer-network.html': (550, '计算机网络'),
}
ENRICH_MIN = {
    'data-mining-ml.html': 391,
    'bigdata-theory.html': 345,
    'bigdata-lab.html': 78,
    'data-collection.html': 315,
    'computer-network.html': 4,
}
LABELS = ('**记忆点**', '**英文**', '**例子**', '**延伸**')


def grab_json_array(src, names=('ALL', 'bank')):
    dec = json.JSONDecoder()
    for name in names:
        m = re.search(r'const %s = \[' % name, src)
        if not m:
            continue
        idx = src.index('[', m.end() - 1)
        data, _ = dec.raw_decode(src[idx:])
        if isinstance(data, list):
            return data
    raise AssertionError('页面内找不到题库数组')


def check_course(fname, expect_n, expect_title, fails):
    path = os.path.join(COURSES, fname)
    if not os.path.isfile(path):
        fails.append('缺少课程页 %s' % fname)
        return
    src = open(path, encoding='utf-8').read()
    try:
        qs = grab_json_array(src)
    except Exception as e:
        fails.append('%s 解析题库数组失败：%s' % (fname, e))
        return

    if len(qs) != expect_n:
        fails.append('%s 题量 %d ≠ 预期 %d' % (fname, len(qs), expect_n))
    if expect_title not in src:
        fails.append('%s 标题缺少「%s」' % (fname, expect_title))
    for q in qs:
        num = q.get('number', '?')
        for key in ('title', 'right_answer', 'explain'):
            if not str(q.get(key) or '').strip():
                fails.append('%s #%s 缺字段 %s' % (fname, num, key))
                break

    # 单文件自包含：不引外部脚本 / 样式 / 图片资源
    ext = re.findall(r'<(?:script|link|img)[^>]+(?:src|href)="(https?://|//)', src)
    if ext:
        fails.append('%s 存在外部资源引用 %d 处' % (fname, len(ext)))
    # 关键能力入口
    for token in ('data-tab="book"', 'data-tab="practice"', 'data-tab="paper"',
                  'data-tab="exam"', 'data-tab="wrong"', 'id="shuffleOpt"',
                  'href="../index.html"', 'id="bookSearch"', 'id="bookMask"',
                  'class="info-text kbd-hint"', 'meta name="description"',
                  'meta name="keywords"', '大数据专业复习资料', '大三上复习科目',
                  'role="dialog"', 'data-tab="mock"', 'id="mockWrap"',
                  'class="ab-report-btn"', 'id="weakBox"', 'rel="manifest"',
                  'const STATS_KEY', 'const MOCK_KEY'):
        if token not in src:
            fails.append('%s 缺少功能标记 %s' % (fname, token))
    if 'const ALL = [' not in src and 'const bank = [' not in src:
        fails.append('%s 找不到内嵌题库数组' % fname)

    enriched = sum(1 for q in qs if all(l in str(q.get('explain') or '') for l in LABELS))
    if enriched < ENRICH_MIN[fname]:
        fails.append('%s 四段增强解析仅 %d 题，低于预期 %d' % (fname, enriched, ENRICH_MIN[fname]))
    print('  %-24s %4d 题  四段解析 %3d 题  %s' % (fname, len(qs), enriched, 'OK' if not fails else ''))


def check_index(fails):
    path = os.path.join(ROOT, 'index.html')
    if not os.path.isfile(path):
        fails.append('缺少 index.html')
        return
    src = open(path, encoding='utf-8').read()
    total = sum(n for n, _ in EXPECTED.values())
    for fname, (n, title) in EXPECTED.items():
        if 'courses/%s' % fname not in src:
            fails.append('首页缺少课程链接 courses/%s' % fname)
        if title not in src:
            fails.append('首页缺少课程名「%s」' % title)
    if str(total) not in src.replace(',', ''):
        fails.append('首页未显示总题量 %d' % total)
    for tag in ('大数据专业复习资料', '大三上复习科目'):
        if tag not in src:
            fails.append('首页缺少内容标签「%s」' % tag)
    if 'meta name="keywords"' not in src:
        fails.append('首页缺少 keywords 元信息')


def check_pwa(fails):
    for rel in ('manifest.webmanifest', 'sw.js', 'icons/icon-192.png', 'icons/icon-512.png'):
        if not os.path.isfile(os.path.join(ROOT, rel)):
            fails.append('缺少 PWA 文件 %s' % rel)
    mf = os.path.join(ROOT, 'manifest.webmanifest')
    if os.path.isfile(mf):
        try:
            m = json.load(open(mf, encoding='utf-8'))
            if m.get('start_url') != './index.html':
                fails.append('manifest start_url 不对：%s' % m.get('start_url'))
            if len(m.get('icons') or []) < 2:
                fails.append('manifest 图标不足 2 个')
        except Exception as e:
            fails.append('manifest 解析失败：%s' % e)
    idx = os.path.join(ROOT, 'index.html')
    if os.path.isfile(idx):
        s = open(idx, encoding='utf-8').read()
        for tok in ('manifest.webmanifest', "./sw.js", 'data-stats-key'):
            if tok not in s:
                fails.append('首页缺少 PWA/薄弱点标记 %s' % tok)


def main():
    fails = []
    print('离线刷题站冒烟检查：')
    print('  index.html               ', 'OK' if os.path.isfile(os.path.join(ROOT, 'index.html')) else 'MISSING')
    for fname, (n, title) in EXPECTED.items():
        check_course(fname, n, title, fails)
    check_index(fails)
    check_pwa(fails)
    if fails:
        print('\n失败 %d 项：' % len(fails))
        for f in fails[:30]:
            print('  -', f)
        return 1
    print('\n全部通过：%d 个题库 / %d 题，页面自包含，关键入口齐全。' % (len(EXPECTED), sum(n for n, _ in EXPECTED.values())))
    return 0


if __name__ == '__main__':
    sys.exit(main())
