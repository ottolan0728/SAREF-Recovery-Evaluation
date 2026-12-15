"""Evaluator boundary: official source and gold never enter executor containers."""
import importlib
import json
import logging
from pathlib import Path
import sys
import time
import types

sys.dont_write_bytecode = True
import docker
from strict_checker import encode, manifest

ROOT = Path('/work')
CLIENT = docker.from_env()
IMAGE = json.loads((ROOT / 'evidence/bash-image-inspect.json').read_text(encoding='utf-8-sig'))[0]['Id']
DATA = ROOT / 'upstream/data/nl2bash/nl2bash_fs_1.json'


def official_module():
    for name, path in [('intercode', ROOT / 'upstream/intercode'),
                       ('intercode.envs', ROOT / 'upstream/intercode/envs')]:
        package = types.ModuleType(name)
        package.__path__ = [str(path)]
        sys.modules[name] = package
    return importlib.import_module('intercode.envs.bash.bash_env')


OFFICIAL = official_module()


def run(container, command):
    start = time.perf_counter()
    result = container.exec_run(['/bin/bash', '-c', command], workdir='/', demux=True,
                                environment={'LC_ALL': 'C', 'TZ': 'UTC'})
    stdout, stderr = result.output
    return dict(stdout=encode(stdout or b''), stderr=encode(stderr or b''),
                exit_code=result.exit_code), time.perf_counter() - start


def new_container(purpose, image=IMAGE, reset=True):
    container = CLIENT.containers.run(image, command='/bin/bash', detach=True,
        tty=True, hostname='r1a-bash', network_disabled=True, labels={'project': 'reliable-agent',
        'attempt': '3', 'purpose': purpose})
    if reset:
        observation, _ = run(container, 'git reset --hard && git clean -fd')
        if observation['exit_code']:
            container.remove(force=True)
            raise RuntimeError('Official reset failed')
    return container


def official_reward(agent, gold, observation):
    evaluator = new_container('official-reward-evaluator')
    try:
        env = OFFICIAL.BashEnv.__new__(OFFICIAL.BashEnv)
        env.container = agent
        env.container_eval = evaluator
        env.container_name = agent.name
        env.ctr_name_eval = evaluator.name
        env.image_name = 'intercode-nl2bash'
        env.workdir = '/'
        env.logger = logging.getLogger('evaluator')
        env.info = {}
        from strict_checker import decode
        env.observation = (decode(observation['stdout']) + decode(observation['stderr'])).decode('utf-8', errors='replace')
        env.gold = gold
        reward, info = env.get_reward()
        return dict(value=float(reward), info=info)
    finally:
        evaluator.remove(force=True)


def execute_pristine(command, purpose):
    container = new_container(purpose)
    try:
        observation, latency = run(container, command)
        return manifest(container), observation, latency
    finally:
        container.remove(force=True)


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True))
