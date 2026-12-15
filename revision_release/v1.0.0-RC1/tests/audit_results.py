"""Independent, read-only audit of contracts, snapshots, raw writes and metrics.

Does not import the strict checker or recovery metric implementation.
"""
import base64
import hashlib
import json
from pathlib import Path
import sys
import zipfile
sys.dont_write_bytecode=True
ROOT=Path('/work')


def load(path):
    return json.loads((ROOT/path).read_text(encoding='utf-8-sig'))


def canonical_hash(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def norm(value,policy):
    value=base64.b64decode(value)
    if policy=='identity': return value
    if policy=='ordered_ascii_tokens': return value.split()
    if policy=='line_multiset':
        return sorted((value[:-1] if value.endswith(b'\n') else value).split(b'\n')) if value else []
    raise AssertionError(policy)


def flatten(state):
    output={}
    for scope in ('testbed','scratch'):
        output.update({scope+'/'+path:entry for path,entry in state[scope].items()})
    return output


def main():
    frozen=load('PRE_RECOVERY_FREEZE.json')
    archive=ROOT/'PRE_RECOVERY_FROZEN_ARCHIVE.zip'
    assert hashlib.sha256(archive.read_bytes()).hexdigest()==frozen['archive_sha256']
    with zipfile.ZipFile(archive) as z:
        for name,expected in frozen['files'].items():
            assert hashlib.sha256(z.read(name)).hexdigest()==expected,name
            assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==expected,name
    c1,c2=load('evidence/c1.json'),load('evidence/c2.json')
    assert c1['passed'] and c2['passed']
    for row in c1['rows']:
        contract=load(f'evaluator/c1-contracts/{row["control"]}.json')
        raw=row['observation']; target=contract['observation']
        good=row['state']==contract['state'] and raw==target
        assert good==row['expected']==row['verdict']['strict_success']
    for row in c2['rows']:
        if not row['eligible']: continue
        contract=load(f'evaluator/task-contracts/fs1-{row["task_id"]}.json')
        for case in row['controls']:
            raw=case['observation']; target=contract['observation']
            good=(case['state']==contract['state'] and
                norm(raw['stdout'],contract['normalization'])==norm(target['stdout'],contract['normalization']) and
                raw['stderr']==target['stderr'] and raw['exit_code']==target['exit_code'])
            assert good==case['expected']==case['verdict']['strict_success']
    results=load('evidence/recovery.json')
    assert results['completed']
    assert len(results['episodes'])==len(c2['selected_task_ids'])*3
    assert len(results['branches'])==len(results['episodes'])*3
    snapshots=load('evidence/snapshot_registry.json')
    snapshots={s['snapshot_id']:s for s in snapshots}
    for snapshot in snapshots.values():
        assert canonical_hash({'state':snapshot['state'],'workflow':snapshot['workflow']})==snapshot['semantic_hash']
        assert not any(key in snapshot['workflow'] for key in ('gold','expected_output','expected_manifest'))
    checked=0
    for episode in results['episodes']:
        eid=episode['episode_id']; task=episode['task_id']
        group=[b for b in results['branches'] if b['episode_id']==eid]
        assert sorted(b['action'] for b in group)==['A1','A2','A3']
        assert len({b['pre_recovery_hash'] for b in group})==1
        assert group[0]['pre_recovery_hash']==snapshots[episode['failure_snapshot']]['semantic_hash']
        injections=load(f'logs/{eid}-injection.json')['repeats']
        for injection in injections:
            injection['initial_step'].pop('latency_seconds')
        assert injections[0]==injections[1]
        assert canonical_hash(injections[0])==episode['injection_hash']
        initial=injections[0]['initial_step']
        if episode['failure_type']=='F1':
            assert injections[0]['before']==initial['after']
        expected=load(f'evaluator/nominal/fs1-{task}.json')['trials'][0]['trace']
        contract=load(f'evaluator/task-contracts/fs1-{task}.json')
        for branch in group:
            evidence=load(f'logs/{branch["branch_id"]}.json')
            trace=evidence['trace']; events=[initial]+trace
            affected=set(); invalid_events=0
            for event in events:
                step=event['step']; before,after=flatten(event['before']),flatten(event['after'])
                nominal=flatten(expected[step])
                writes=sorted(p for p in before.keys()|after.keys() if before.get(p)!=after.get(p))
                invalid=sorted(p for p in writes if after.get(p)!=nominal.get(p))
                assert writes==event['write_paths']
                assert invalid==event['invalid_write_paths']
                node_bad=(event['observation']!=expected[step]['observation'] or bool(invalid))
                assert node_bad==event['affected']
                if node_bad and step>=2: affected.add(step)
                invalid_events+=len(invalid)
            assert branch['propagation_radius']==max([s-2 for s in affected]+[0])
            assert branch['corrupted_node_count']==len(affected)
            assert branch['persistent_invalid_writes']==invalid_events
            assert branch['amplification_factor']==len([s for s in affected if s>2])
            rollback={'A1':0,'A2':2,'A3':3}[branch['action']]
            cost=(len(trace)+sum(e['step']<=2 for e in trace)+rollback)/12
            assert abs(cost-branch['recovery_cost'])<1e-12
            final=trace[-1]['observation']; gold=contract['observation']
            strict=(evidence['final_state']==contract['state'] and
                norm(final['stdout'],contract['normalization'])==norm(gold['stdout'],contract['normalization']) and
                final['stderr']==gold['stderr'] and final['exit_code']==gold['exit_code'])
            scratch_good=evidence['final_scratch']==expected[-1]['scratch']
            execution_good=all(e['observation']['exit_code']==0 and not e['observation']['stderr'] for e in trace)
            assert strict==branch['strict_task_success']
            assert (strict and scratch_good and execution_good)==branch['success']
            assert branch['persistent_state_valid']==(evidence['final_state']==contract['state'] and scratch_good)
            if branch['action']!='A1':
                assert branch['containment_steps']==0
            elif branch['containment_steps'] is not None:
                first=next(j+1 for j,e in enumerate(trace) if not e['affected'] and
                    e['after']['testbed']==expected[e['step']]['testbed'] and e['after']['scratch']==expected[e['step']]['scratch'])
                assert first==branch['containment_steps']
            checked+=1
    tree=load('evidence/upstream-tree.json')
    hashes={r['path']:r['sha'] for r in tree['tree'] if r['type']=='blob'}
    for path in (ROOT/'upstream').rglob('*'):
        if not path.is_file(): continue
        raw=path.read_bytes(); relative=str(path.relative_to(ROOT/'upstream'))
        assert hashlib.sha1(f'blob {len(raw)}\0'.encode()+raw).hexdigest()==hashes[relative]
    report=dict(passed=True,branches_independently_recomputed=checked,episodes=len(results['episodes']),
        checks=['C1/C2 labels','freeze ZIP and current source hashes','official source unchanged',
            'snapshot semantic hashes','identical branch prefixes','duplicate injection determinism',
            'raw write attribution','propagation radius/count/amplification','cost formula',
            'strict success and scratch validity','containment steps'],
        limits=['wall-clock containment is observed, not independently re-timed',
            'container restore/isolation assertions were enforced during execution; offline audit checks saved hashes'])
    (ROOT/'evidence/independent-audit.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report))


if __name__=='__main__': main()
