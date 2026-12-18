# -*- coding: utf-8 -*-
"""给 banks/bigdata.json 的理论题（1—345，set != 'lab'）追加四块增强解析：
**记忆点** / **英文** / **例子** / **延伸**，与机器学习题库、本页实验题 346—423 的解析模式一致。

数据源：构建脚本/_bd_enrich/ch*.json（按章、键为题号字符串，值 {mem,en,eg,rel}）。
幂等：重跑会先剥掉旧的四块与旧版 **记**： 行再按最新 JSON 重写；实验题 78 题原样不动。
可单独运行：python bd_enrich_apply.py [--dry]
convert_bigdata_theory.py 写完题库后会调用 apply_to_bank()，保证重建不丢增强。
"""
import glob, io, json, os, re, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
BANK = os.path.join(HERE, 'banks', 'bigdata.json')
ENRICH_DIR = os.path.join(HERE, '_bd_enrich')

FIELDS = [('mem', '记忆点'), ('en', '英文'), ('eg', '例子'), ('rel', '延伸')]
OLD_LINE_RE = re.compile(r'^\*\*(?:记|记忆点|英文|例子|辨析|延伸)\*\*\s*[：:]')
THEORY_RANGE = range(1, 346)


def load_patch():
    patch = {}
    for f in sorted(glob.glob(os.path.join(ENRICH_DIR, 'ch*.json'))):
        data = json.load(io.open(f, encoding='utf-8'))
        for k, v in data.items():
            n = int(k)
            if n in patch:
                raise ValueError('重复题号 %s（%s）' % (n, os.path.basename(f)))
            for key, _ in FIELDS:
                s = v.get(key)
                if not isinstance(s, str) or not s.strip() or '\n' in s:
                    raise ValueError('%s 题号 %s 字段 %s 非法' % (os.path.basename(f), k, key))
            patch[n] = v
    missing = [n for n in THEORY_RANGE if n not in patch]
    extra = [n for n in patch if n not in THEORY_RANGE]
    if missing or extra:
        raise ValueError('增强覆盖不全 missing=%s extra=%s' % (missing[:10], extra[:10]))
    return patch


def apply_to_bank(bank_path=BANK, dry=False, verbose=True):
    patch = load_patch()
    bank = json.load(io.open(bank_path, encoding='utf-8'))

    lab_before = json.dumps([q for q in bank if q.get('set') == 'lab'],
                            ensure_ascii=False, sort_keys=True)
    stripped_old = 0
    done = set()
    for q in bank:
        if q.get('set') == 'lab':
            continue
        n = int(q['number'])
        if n not in patch:
            raise ValueError('题库理论题号 %s 无增强补丁' % n)
        done.add(n)
        lines, removed = [], 0
        for ln in str(q.get('explain') or '').splitlines():
            if OLD_LINE_RE.match(ln.strip()):
                removed += 1
                if ln.strip().startswith('**记**'):
                    stripped_old += 1
                continue
            lines.append(ln.rstrip())
        while lines and not lines[-1].strip():
            lines.pop()
        while lines and not lines[0].strip():
            lines.pop(0)
        p = patch[n]
        block = ['**%s**：%s' % (label, p[key]) for key, label in FIELDS]
        q['explain'] = '\n'.join(lines + block)

    if done != set(THEORY_RANGE):
        raise ValueError('理论题号与 1—345 不一致：缺 %s' %
                         sorted(set(THEORY_RANGE) - done)[:10])
    lab_after = json.dumps([q for q in bank if q.get('set') == 'lab'],
                           ensure_ascii=False, sort_keys=True)
    assert lab_before == lab_after, '实验题被改动'

    theory = [q for q in bank if q.get('set') != 'lab']
    bad = [q['number'] for q in theory
           if not all(('**%s**：%s' % (label, patch[int(q['number'])][key])) in q['explain']
                      for key, label in FIELDS)]
    assert not bad, '校验失败：%s' % bad[:10]
    if verbose:
        print('增强解析：理论 %d 题全覆盖，实验 %d 题未动，剥旧 **记** 行 %d'
              % (len(theory), len(bank) - len(theory), stripped_old))
    if not dry:
        bak = bank_path + '.bak_pre_mem'
        if not os.path.exists(bak):
            shutil.copy2(bank_path, bak)
            if verbose:
                print('旧题库备份 ->', bak)
        io.open(bank_path, 'w', encoding='utf-8').write(
            json.dumps(bank, ensure_ascii=False, indent=1))
        if verbose:
            print('写出', bank_path, round(os.path.getsize(bank_path) / 1024, 1), 'KB')
    return bank


if __name__ == '__main__':
    apply_to_bank(dry='--dry' in sys.argv)
