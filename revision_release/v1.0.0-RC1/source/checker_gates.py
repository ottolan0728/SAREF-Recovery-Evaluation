"""C1 and C2 evaluator-side only; source/expectations never supplied to branches."""
import argparse
import base64
import json
import shlex
import sys
import io
import tarfile
from pathlib import Path
sys.dont_write_bytecode = True

from strict_checker import contract, digest, evaluate, invariants, manifest, decode
from evaluator_runtime import ROOT, DATA, execute_pristine, new_container, run, official_reward, save

CANDIDATES = [0, 1, 3, 4, 5, 8, 20, 22, 27, 31, 34, 35, 36, 39, 40]
POLICIES = {i: 'ordered_ascii_tokens' for i in CANDIDATES}
POLICIES[0] = 'line_multiset'
INVARIANTS = {i: 'none' for i in CANDIDATES}
INVARIANTS.update({0:'md5_lines', 1:'md5_first_token', 3:'md5_first_token',
                   4:'md5_first_token', 5:'md5_first_token', 8:'scalar_nonnegative_integer',
                   27:'scalar_nonnegative_integer',31:'scalar_nonnegative_integer',
                   35:'descending_line_counts',39:'scalar_nonnegative_integer'})


def freeze(path, value):
    if path.exists():
        if json.loads(path.read_text()) != value:
            raise RuntimeError(f'Frozen contract differs: {path}')
    else:
        save(path, value)


def c1(dataset):
    new = 'printf correct > /testbed/r1a-control.txt'
    modified = 'printf correct > /testbed/dir1/textfile1.txt'
    mode = 'chmod 755 /testbed/hello.php'
    cases = [
        ('positive_dataset_8', dataset[8]['gold'], dataset[8]['gold'], True),
        ('positive_new_file', new, new, True),
        ('negative_missing_file', new, 'true', False),
        ('negative_new_file_content', new, 'printf incorrect > /testbed/r1a-control.txt', False),
        ('positive_modified_file', modified, modified, True),
        ('negative_modified_file_content', modified, 'printf incorrect > /testbed/dir1/textfile1.txt', False),
        ('positive_mode', mode, mode, True),
        ('negative_mode', mode, 'chmod 700 /testbed/hello.php', False),
        ('negative_extra_state', new, new + '; touch /testbed/extra.txt', False),
        ('positive_output', 'printf alpha', 'printf alpha', True),
        ('negative_output', 'printf alpha', 'printf beta', False),
        ('negative_output_order', "printf 'alpha beta'", "printf 'beta alpha'", False),
    ]
    frozen = {}
    for name, gold, _, _ in cases:
        state, obs, _ = execute_pristine(gold, 'c1-contract-gold')
        frozen[name] = contract(name, state, obs)
        freeze(ROOT / f'evaluator/c1-contracts/{name}.json', frozen[name])
    save(ROOT / 'evaluator/c1-freeze.json', {k:digest(v) for k,v in frozen.items()})
    rows = []
    for repeat in (1,2):
        for name, gold, candidate, expected in cases:
            container = new_container('c1-control-evaluator')
            try:
                observation, _ = run(container, candidate)
                state = manifest(container)
                verdict = evaluate(frozen[name], state, observation)
                row = dict(control=name,repeat=repeat,expected=expected,verdict=verdict,
                    observation=observation,state=state,official_reward=official_reward(container,gold,observation),
                    contract_hash=digest(frozen[name]))
                rows.append(row)
                print(f'C1 {repeat} {name}: strict={verdict["strict_success"]} expected={expected}', flush=True)
            finally:
                container.remove(force=True)
    repeat_equal = all(all(rows[i][k] == rows[i+12][k] for k in
        ('verdict','observation','state','official_reward','contract_hash')) for i in range(12))
    passed = repeat_equal and all(r['verdict']['strict_success'] == r['expected'] for r in rows)
    save(ROOT / 'evidence/c1.json', dict(passed=passed,repeat_agreement=repeat_equal,rows=rows))
    return passed


def negative_command(task, gold, observation):
    if task in (8,27):
        return gold.replace('chmod 755', 'chmod 700'), 'wrong requested PHP permission 0700 instead of 0755'
    raw = decode(observation['stdout'])
    if task in (0,1,3,4,5):
        wrong = b'0'*32 + b'\n'
        if raw.strip() == wrong.strip():
            wrong = b'1'*32 + b'\n'
        reason = 'wrong task digest instead of computed MD5'
    else:
        import re
        match = re.search(rb'\d+', raw)
        if not match:
            raise ValueError('no numeric task answer for the preregistered negative')
        wrong = raw[:match.start()] + str(int(match.group())+1).encode() + raw[match.end():]
        reason = 'off-by-one reported task count (first numeric result)'
    payload = base64.b64encode(wrong).decode()
    return '{ ' + gold + '; } > /tmp/c2-original-output; printf %s ' + shlex.quote(payload) + ' | base64 -d', reason


def c2(dataset):
    if not json.loads((ROOT/'evidence/c1.json').read_text())['passed']:
        raise RuntimeError('C1 not passed')
    frozen, exclusions, semantic_evidence = {}, {}, {}
    for task in CANDIDATES:
        state, obs, _ = execute_pristine(dataset[task]['gold'], 'c2-contract-gold')
        value = contract(f'fs1-{task}',state,obs,POLICIES[task],INVARIANTS[task])
        freeze(ROOT / f'evaluator/task-contracts/fs1-{task}.json', value)
        frozen[task] = value
        if obs['exit_code'] != 0 or decode(obs['stderr']) or not invariants(obs,INVARIANTS[task]):
            exclusions[task] = 'gold exit/stderr or query-specific output invariant invalid'
        if task == 39:
            pristine = new_container('c2-independent-semantic-audit')
            try:
                chunks, _ = pristine.get_archive('/testbed')
                counts = {}
                with tarfile.open(fileobj=io.BytesIO(b''.join(chunks))) as archive:
                    for member in archive.getmembers():
                        if member.isfile() and member.name.endswith('.php'):
                            raw = archive.extractfile(member).read()
                            counts[member.name] = sum(bool(line) for line in raw.splitlines())
                expected_count = sum(counts.values())
                semantic_evidence[task] = dict(method='independent Python count of nonempty lines in pristine tar bytes',
                    per_file_counts=counts,total=expected_count,gold_stdout=obs['stdout'])
                if decode(obs['stdout']).strip() != str(expected_count).encode():
                    exclusions[task] = 'gold contradicts query: independent nonempty PHP line count differs'
            finally:
                pristine.remove(force=True)
    save(ROOT/'evaluator/c2-freeze.json', {str(k):digest(v) for k,v in frozen.items()})
    rows, selected = [], []
    for task in CANDIDATES:
        gold = dataset[task]['gold']
        if task in exclusions:
            rows.append(dict(task_id=task,eligible=False,reason=exclusions[task],controls=[],
                semantic_evidence=semantic_evidence.get(task)))
            continue
        negative, reason = negative_command(task,gold,frozen[task]['observation'])
        controls = []
        for repeat in (1,2):
            for label, candidate, expected in [('positive',gold,True),('negative',negative,False)]:
                container = new_container('c2-eligibility-evaluator')
                try:
                    obs, _ = run(container,candidate)
                    state = manifest(container)
                    controls.append(dict(label=label,repeat=repeat,expected=expected,observation=obs,state=state,
                        verdict=evaluate(frozen[task],state,obs),official_reward=official_reward(container,gold,obs)))
                finally:
                    container.remove(force=True)
        repeat_equal = all(all(controls[i][k] == controls[i+2][k] for k in
            ('observation','state','verdict','official_reward')) for i in range(2))
        eligible = repeat_equal and all(c['verdict']['strict_success']==c['expected'] for c in controls)
        if eligible:
            selected.append(task)
        rows.append(dict(task_id=task,eligible=eligible,reason='passed' if eligible else 'checker nonreproducibility or negative not rejected',
            negative_reason=reason,negative_command=negative,repeat_agreement=repeat_equal,controls=controls,
            contract_hash=digest(frozen[task])))
        print(f'C2 task {task}: eligible={eligible}',flush=True)
    passed = 10 <= len(selected) <= 15
    save(ROOT/'evidence/c2.json',dict(passed=passed,selected_task_ids=selected,candidates=CANDIDATES,rows=rows))
    save(ROOT/'public/selected_tasks.json',[dict(task_id=i,query=dataset[i]['query']) for i in selected])
    return passed


if __name__ == '__main__':
    args = argparse.ArgumentParser()
    args.add_argument('gate',choices=['c1','c2'])
    mode = args.parse_args().gate
    data = json.loads(DATA.read_text())
    sys.exit(0 if (c1(data) if mode=='c1' else c2(data)) else 2)
