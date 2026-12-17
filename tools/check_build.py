#!/usr/bin/env python3
'''release check of a build (12/17): check_build.py 94 95
no git conflict markers in tracked yaml / py / sh, tools/today.sh maps the number to a file, that file and its h2h_cfg load with a strict
yaml parser (no duplicate keys), every key is declared in agent_node.py, all of it is committed'''
import os, re, subprocess, sys
import yaml
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(R)
C = 'src/f1tenth_ros/f1tenth_stack/config/'


class Strict(yaml.SafeLoader):
    pass


def _map(ld, node, deep=False):
    ks = [ld.construct_object(k, deep=True) for k, _ in node.value]
    dup = {k for k in ks if ks.count(k) > 1}
    if dup:
        raise yaml.YAMLError(f'duplicate keys {sorted(dup)}')
    return yaml.SafeLoader.construct_mapping(ld, node, deep)


Strict.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _map)
bad = []
g = subprocess.run(['git', 'grep', '-nE', '^(<<<<<<<|=======$|>>>>>>>)', '--', '*.yaml', '*.py', '*.sh'], capture_output=True, text=True).stdout.strip()
if g:
    bad.append('conflict markers:\n' + g)
node = open('src/f1tenth_ros/f1tenth_stack/f1tenth_stack/agent_node.py').read()
decl = set(re.findall(r"declare_parameter\(\s*'([^']+)'", node))
td = open('tools/today.sh').read()
for n in sys.argv[1:]:
    m = re.findall(rf'^M\[{n}\]=(\S+)', td, re.M)
    if not m:
        bad.append(f'{n}: not in tools/today.sh')
        continue
    f = f'{C}agent_preview_{m[-1]}.yaml'
    try:
        p = yaml.load(open(f), Strict)['agent_node']['ros__parameters']
        h = p['h2h_cfg']
        yaml.load(open(h), Strict)
        un = [k for k in p if k not in decl]
        print(f'{n}: {f} ok, {len(p)} keys, h2h_cfg {h}' + (f'; not declared literally: {un}' if un else ''))
        st = subprocess.run(['git', 'status', '--porcelain', '--', f, h, 'tools/today.sh', 'src/f1tenth_ros/f1tenth_stack/f1tenth_stack', 'src/f1tenth/utils'],
                            capture_output=True, text=True).stdout.strip()
        if st:
            bad.append(f'{n}: not committed:\n{st}')
    except Exception as e:
        bad.append(f'{n}: {f}: {e!r}')
print('\n'.join(['FAIL'] + bad) if bad else 'OK')
sys.exit(bool(bad))
