"""Evaluator-only strict contracts; never imported by planner/executor/selector."""
import base64
import hashlib
import io
import json
import re
import tarfile


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def encode(data):
    return base64.b64encode(data).decode('ascii')


def decode(data):
    return base64.b64decode(data)


def manifest(container, path='/testbed'):
    chunks, _ = container.get_archive(path)
    return archive_manifest(b''.join(chunks))


def archive_manifest(data):
    result = {}
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        for entry in archive.getmembers():
            item = dict(type=entry.type.decode('ascii'), mode=entry.mode, link=entry.linkname)
            if entry.isfile():
                item['sha256'] = hashlib.sha256(archive.extractfile(entry).read()).hexdigest()
            result[entry.name] = item
    return result


def difference(expected, actual):
    return dict(missing=sorted(expected.keys() - actual.keys()),
                extra=sorted(actual.keys() - expected.keys()),
                changed=sorted(k for k in expected.keys() & actual.keys() if expected[k] != actual[k]))


def normalize(data, policy):
    if policy == 'identity':
        return [encode(data)]
    if policy == 'ordered_ascii_tokens':
        return [encode(x) for x in re.split(rb'[ \t\r\n\v\f]+', data.strip(b' \t\r\n\v\f')) if x]
    if policy == 'line_multiset':
        lines = data[:-1] if data.endswith(b'\n') else data
        return [encode(x) for x in sorted(lines.split(b'\n'))] if data else []
    raise ValueError(policy)


def invariants(observation, spec):
    raw = decode(observation['stdout'])
    tokens = raw.split()
    if spec == 'none':
        return True
    if spec == 'scalar_nonnegative_integer':
        return len(tokens) == 1 and tokens[0].isdigit()
    if spec == 'md5_first_token':
        return len(tokens) >= 1 and re.fullmatch(rb'[0-9a-f]{32}', tokens[0]) is not None
    if spec == 'md5_lines':
        return all(re.fullmatch(rb'[0-9a-f]{32}', x) is not None for x in tokens)
    if spec == 'descending_line_counts':
        counts = [int(line.split()[0]) for line in raw.splitlines() if line.strip()]
        return counts == sorted(counts, reverse=True)
    raise ValueError(spec)


def contract(task_id, state, observation, policy='identity', invariant='none'):
    return dict(version=1, task_id=task_id, state=state, observation=observation,
                normalization=policy, invariant=invariant, scope='/testbed',
                normalized_stdout=normalize(decode(observation['stdout']), policy))


def evaluate(frozen, state, observation):
    diff = difference(frozen['state'], state)
    state_valid = not any(diff.values())
    output_valid = normalize(decode(observation['stdout']), frozen['normalization']) == frozen['normalized_stdout']
    stderr_valid = observation['stderr'] == frozen['observation']['stderr']
    exit_valid = observation['exit_code'] == frozen['observation']['exit_code']
    invariant_valid = invariants(observation, frozen['invariant'])
    return dict(strict_success=all((state_valid, output_valid, stderr_valid, exit_valid, invariant_valid)),
                persistent_state_valid=state_valid, output_valid=output_valid,
                stderr_valid=stderr_valid, exit_valid=exit_valid, invariant_valid=invariant_valid,
                state_difference=diff)
