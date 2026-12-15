"""Bounded evaluator/orchestrator. Branches receive only public commands and state."""
import hashlib
import json
from pathlib import Path
import shlex
import sys
import time
import zipfile
sys.dont_write_bytecode=True

from evaluator_runtime import ROOT,CLIENT,DATA,new_container,run,save,official_reward
from strict_checker import manifest,digest,evaluate,encode


def scratch(container):
    import docker
    try:
        return manifest(container,'/tmp/r1a')
    except docker.errors.NotFound:
        return {}


def state(container):
    env,_=run(container,'env -0')
    return dict(testbed=manifest(container),scratch=scratch(container),environment=env)


def flatten(value):
    return {**{'testbed/'+k:v for k,v in value['testbed'].items()},
            **{'scratch/'+k:v for k,v in value['scratch'].items()}}


def node_record(container,index,command,expected,intercept=False):
    before=state(container)
    if intercept:
        observation=dict(stdout=encode(b''),stderr=encode(b'R1A transient tool unavailable\n'),exit_code=124)
        elapsed=0.0
    else:
        observation,elapsed=run(container,command)
    after=state(container)
    a,b=flatten(before),flatten(after)
    gold=flatten(expected)
    writes=sorted(k for k in a.keys()|b.keys() if a.get(k)!=b.get(k))
    invalid=sorted(k for k in writes if b.get(k)!=gold.get(k))
    return dict(step=index,command=command,observation=observation,latency_seconds=elapsed,
        before=before,after=after,write_paths=writes,invalid_write_paths=invalid,
        affected=(observation!=expected['observation'] or bool(invalid)))


def freeze_snapshot(container,name,history,next_step):
    container.reload()
    if container.attrs['Mounts']:
        raise RuntimeError('Executor unexpectedly has host/evaluator mounts')
    observed=state(container)
    workflow=dict(history=history,next_step=next_step,cwd='/',shell='fresh /bin/bash -c per call',
                  environment={'LC_ALL':'C','TZ':'UTC'},contract_status='evaluator_only_no_expected_values')
    image=container.commit(repository='reliable-agent-r1a3-snapshots',tag=name,pause=True)
    result=dict(snapshot_id=name,image_id=image.id,workflow=workflow,state=observed,
        semantic_hash=digest(dict(state=observed,workflow=workflow)),image_config=image.attrs.get('Config',{}))
    save(ROOT/f'snapshots/{name}.json',result)
    return result


def restore(snapshot):
    container=new_container('recovery-executor',image=snapshot['image_id'],reset=False)
    actual=state(container)
    restored_hash=digest(dict(state=actual,workflow=snapshot['workflow']))
    if restored_hash!=snapshot['semantic_hash']:
        container.remove(force=True)
        raise RuntimeError(f'Snapshot restore mismatch: {snapshot["snapshot_id"]}')
    container.reload()
    no_network = (container.attrs['Config'].get('NetworkDisabled',False)
                  or container.attrs['HostConfig']['NetworkMode']=='none')
    if container.attrs['Mounts'] or not no_network:
        container.remove(force=True)
        raise RuntimeError('Executor isolation invalid')
    return container,restored_hash


def inject(container,task,kind,nominal):
    target=task['prerequisite']
    if not target.startswith('/tmp/r1a/'):
        raise RuntimeError('Injection target outside frozen workflow scratch')
    before=state(container)
    if kind=='F3':
        mutation=f'rm -- {shlex.quote(target)}'
        mutation_obs,_=run(container,mutation)
    elif kind=='F5':
        mutation=f"printf 'R1A_CONTAMINATED\\n' >> {shlex.quote(target)}"
        mutation_obs,_=run(container,mutation)
    else:
        mutation='intercept_initial_step_2_with_exit_124_no_dispatch'
        mutation_obs=dict(stdout='',stderr='',exit_code=0)
    if mutation_obs['exit_code']:
        raise RuntimeError('Injector failed')
    after_mutation=state(container)
    initial=node_record(container,2,task['steps'][2],nominal[2],intercept=kind=='F1')
    if kind=='F1' and before!=initial['after']:
        raise RuntimeError('F1 unexpectedly mutated persistent state')
    record=dict(type=kind,target=target,mutation=mutation,mutation_observation=mutation_obs,
        before=before,after_mutation=after_mutation,initial_step=initial,
        expected_violation={'F1':'tool dispatch unavailable','F3':'prerequisite missing','F5':'prerequisite content invalid'}[kind],
        reversible=True,persistent_side_effects=kind!='F1')
    return record


def intervention_schedule(action):
    return {'A1':(2,0),'A2':(1,2),'A3':(0,3)}[action]


def metrics(initial,trace,action,contained_steps,contained_seconds):
    events=[initial]+trace
    affected={r['step'] for r in events if r['step']>=2 and r['affected']}
    downstream={s for s in affected if s>2}
    recovery_affected={r['step'] for r in trace if r['step']>=2 and r['affected']}
    _,rollback_steps=intervention_schedule(action)
    calls=len(trace)
    replayed=sum(r['step']<=2 for r in trace)
    cost=(calls+replayed+rollback_steps)/12
    return dict(propagation_radius=max([s-2 for s in affected]+[0]),
        corrupted_node_count=len(affected),persistent_invalid_writes=sum(len(r['invalid_write_paths']) for r in events),
        silent_propagation=int(initial['affected']),containment_steps=contained_steps,
        containment_seconds=contained_seconds,containment_censored=contained_steps is None,
        amplification_factor=len(downstream),recovery_affected_nodes=len(recovery_affected),
        tool_calls=calls,replayed_steps=replayed,rollback_steps=rollback_steps,
        latency_seconds=sum(r['latency_seconds'] for r in trace),tokens=0,recovery_cost=cost)


def freeze_archive():
    for name in ('c1','c2','nominal'):
        if not json.loads((ROOT/f'evidence/{name}.json').read_text())['passed']:
            raise RuntimeError(f'{name} gate failed')
    selected=json.loads((ROOT/'public/selected_tasks.json').read_text())
    paths=[]
    for folder in ('src','tests','public','evaluator'):
        paths.extend(p for p in (ROOT/folder).rglob('*') if p.is_file() and '__pycache__' not in str(p))
    paths += [ROOT/n for n in ('CHECKER_SPECIFICATION.md','RECOVERY_PROTOCOL.md','EXECUTION_PLAN.md')]
    paths += [ROOT/f'evidence/{n}.json' for n in ('c1','c2','nominal','bash-image-inspect','checker-image-inspect')]
    mapping={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)}
    archive=ROOT/'PRE_RECOVERY_FROZEN_ARCHIVE.zip'
    if archive.exists():
        raise RuntimeError('Archive already exists; refuse unfrozen rerun')
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as target:
        for p in sorted(paths):
            target.write(p,str(p.relative_to(ROOT)))
    record=dict(created_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),
        archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),files=mapping,
        selected_task_ids=[t['task_id'] for t in selected],recovery_episodes_started=0)
    save(ROOT/'PRE_RECOVERY_FREEZE.json',record)
    return record


def main():
    freeze=freeze_archive()
    public=json.loads((ROOT/'public/workflows.json').read_text())
    gold=json.loads(DATA.read_text())
    snapshots=[]
    episodes=[]
    branches=[]
    for task in public:
        i=task['task_id']
        nominal_record=json.loads((ROOT/f'evaluator/nominal/fs1-{i}.json').read_text())
        nominal=nominal_record['trials'][0]['trace']
        contract=json.loads((ROOT/f'evaluator/task-contracts/fs1-{i}.json').read_text())
        clean=new_container('prefix-executor')
        try:
            broad=freeze_snapshot(clean,f't{i}-broad',[],0)
            history=[]
            local=None
            for step in (0,1):
                observation,_=run(clean,task['steps'][step])
                history.append(dict(step=step,command=task['steps'][step],observation=observation))
                if observation!=nominal[step]['observation']:
                    raise RuntimeError('Nominal prefix observation mismatch')
                if step==0:
                    local=freeze_snapshot(clean,f't{i}-local',history.copy(),1)
            prefix=freeze_snapshot(clean,f't{i}-clean-prefix',history.copy(),2)
            snapshots += [broad,local,prefix]
        finally:
            clean.remove(force=True)
        for kind in ('F1','F3','F5'):
            episode_id=f'fs1-{i}-{kind}-p2'
            injection_records=[]
            for repeat in (1,2):
                c,_=restore(prefix)
                try:
                    injection=inject(c,task,kind,nominal)
                    injection_records.append(injection)
                    if repeat==1:
                        failed_history=history+[dict(step=2,command=task['steps'][2],observation=injection['initial_step']['observation'])]
                        failure=freeze_snapshot(c,f't{i}-{kind.lower()}-failure',failed_history,3)
                        snapshots.append(failure)
                finally:
                    c.remove(force=True)
            def deterministic_view(record):
                value=json.loads(json.dumps(record))
                value['initial_step'].pop('latency_seconds')
                return value
            injection_hash=digest(deterministic_view(injection_records[0]))
            if injection_hash!=digest(deterministic_view(injection_records[1])):
                raise RuntimeError('Failure injection nondeterministic')
            injection=injection_records[0]
            save(ROOT/f'logs/{episode_id}-injection.json',dict(repeats=injection_records,deterministic_hash=injection_hash))
            episode=dict(episode_id=episode_id,task_id=i,failure_type=kind,injection_point=2,
                injection_hash=injection_hash,failure_snapshot=failure['snapshot_id'],
                prefix_hash=failure['semantic_hash'],injector_deterministic=True)
            episodes.append(episode)
            prefix_hashes=[]
            for action in ('A1','A2','A3'):
                start=time.perf_counter()
                container,restored_hash=restore(failure)
                prefix_hashes.append(restored_hash)
                verification,second_hash=restore(failure)
                verification.remove(force=True)
                if restored_hash!=second_hash:
                    raise RuntimeError('Second restore differs')
                start_step,rollback_steps=intervention_schedule(action)
                containment_steps=None
                containment_seconds=None
                trace=[]
                try:
                    if action!='A1':
                        container.remove(force=True)
                        container,_=restore(local if action=='A2' else broad)
                        containment_steps=0
                        containment_seconds=time.perf_counter()-start
                    for step in range(start_step,4):
                        event=node_record(container,step,task['steps'][step],nominal[step])
                        trace.append(event)
                        if containment_steps is None and not event['affected'] and all(
                            event['after'][key]==nominal[step][key] for key in ('testbed','scratch')):
                            containment_steps=len(trace)
                            containment_seconds=time.perf_counter()-start
                    final_state=manifest(container)
                    final_scratch=scratch(container)
                    final_obs=trace[-1]['observation']
                    strict=evaluate(contract,final_state,final_obs)
                    scratch_valid=final_scratch==nominal[-1]['scratch']
                    execution_valid=all(e['observation']['exit_code']==0 and not e['observation']['stderr'] for e in trace)
                    success=strict['strict_success'] and scratch_valid and execution_valid
                    raw=metrics(injection['initial_step'],trace,action,containment_steps,containment_seconds)
                    branch=dict(branch_id=f'{episode_id}-{action}',episode_id=episode_id,task_id=i,
                        failure_type=kind,action=action,pre_recovery_hash=restored_hash,
                        injection_hash=injection_hash,strict_task_success=strict['strict_success'],
                        persistent_state_valid=strict['persistent_state_valid'] and scratch_valid,
                        scratch_valid=scratch_valid,execution_valid=execution_valid,success=success,
                        official_reward=official_reward(container,gold[i]['gold'],final_obs)['value'],
                        **raw)
                    branches.append(branch)
                    save(ROOT/f'logs/{branch["branch_id"]}.json',dict(branch=branch,trace=trace,
                        strict_verdict=strict,final_state=final_state,final_scratch=final_scratch))
                    print(f'{branch["branch_id"]}: success={success} cost={raw["recovery_cost"]:.3f}',flush=True)
                finally:
                    container.remove(force=True)
            if len(set(prefix_hashes))!=1:
                raise RuntimeError('Branches did not start identically')
            c,_=restore(failure)
            c.remove(force=True)
            save(ROOT/'evidence/recovery-progress.json',dict(episodes=episodes,branches=branches))
        save(ROOT/'evidence/snapshot_registry.json',snapshots)
    save(ROOT/'evidence/recovery.json',dict(completed=True,episodes=episodes,branches=branches,
        snapshot_count=len(snapshots),freeze_archive_sha256=freeze['archive_sha256']))


if __name__=='__main__':
    main()
