"""Creates the project board from the tables in planning/. Needs the GitHub program gh with the scopes repo and project.

python tools/board.py --dry-run     shows what is missing and changes nothing
python tools/board.py               creates missing labels, milestones, issues and board items

It never deletes, closes or overwrites anything. An issue is recognised by the hidden line <!-- board:F01 --> in its text.
"""

import argparse
import csv
import json
import pathlib
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
OWNER, REPO, TITLE = 'rekursion-co', 'assembler', 'Assembler'
BLOB = f'https://github.com/{OWNER}/{REPO}/blob/main/'
PACE = 1.3  # seconds between two writes. GitHub slows down programs that write faster

LABELS = {
    'type: machine': ('1f6feb', 'One of the 56 machines, from drawing to proof'),
    'type: system': ('1f6feb', 'Something all machines share'),
    'type: finding': ('d1242f', 'A fault in the design'),
    'type: trial': ('8250df', 'A small test on a bench'),
    'type: self-build': ('1a7f37', 'Long list until the factory can make itself'),
    'type: attempt': ('8250df', 'Report of a real test'),
    'type: decision': ('9a6700', 'A choice that changes a limit, a main part or a rule'),
    'severity: danger': ('b60205', 'Somebody could get hurt'),
    'severity: stops build': ('d93f0b', 'Cannot be bought, made, wired or assembled'),
    'severity: stops work': ('e99695', 'Can be built but will not do its job'),
    'severity: degrades': ('fbca04', 'Works worse, later or dearer'),
    'to confirm': ('c5def5', 'Reported by a reviewer, somebody still has to check it in the files'),
}
AREAS = ['mechanical', 'making', 'electrical', 'control', 'vision', 'process', 'safety', 'parts']
MILESTONES = {
    '1 Sound on paper': 'A stranger can order, make and wire it from the files. All findings marked danger and stops build are closed.',
    '2 Bench trials': 'The parts and processes we doubt have been tested. Failed trials have led to a change.',
    '3 First three machines': 'N07, N11 and H-Polymer each run 100 cycles, reported by two people.',
    '4 First line': 'One real product goes through the whole line, 48 hours without a safety stop.',
    '5 Factory 2': 'The first line makes parts for the second. The self-build numbers are measured.',
}
FIELDS = {
    'Kind': [
        ('Machine', 'BLUE'),
        ('System', 'BLUE'),
        ('Finding', 'RED'),
        ('Trial', 'PURPLE'),
        ('Self-build', 'GREEN'),
        ('First task', 'YELLOW'),
    ],
    'Area': [
        (a.capitalize(), 'GRAY')
        for a in AREAS + ['assembly', 'electronics', 'logistics', 'line', 'quality', 'software', 'material']
    ],
    'Severity': [('Danger', 'RED'), ('Stops build', 'ORANGE'), ('Stops work', 'YELLOW'), ('Degrades', 'GRAY')],
    'Evidence': [
        ('E0 Proposed', 'GRAY'),
        ('E1 Simulated', 'BLUE'),
        ('E2 Reviewed', 'YELLOW'),
        ('E3 Tried', 'ORANGE'),
        ('E4 Measured', 'GREEN'),
        ('E5 Repeated', 'PURPLE'),
    ],
    'Priority': [('Now', 'RED'), ('Next', 'ORANGE'), ('Later', 'GRAY')],
    'Needs': [
        ('Nothing', 'GREEN'),
        ('Computer', 'BLUE'),
        ('Bench', 'PURPLE'),
        ('Workshop', 'ORANGE'),
        ('Specialist', 'RED'),
        ('Owner decision', 'YELLOW'),
    ],
}
STATUS = [
    ('Open', 'GRAY', 'Nobody works on it'),
    ('Ready', 'GREEN', 'Clear enough to start'),
    ('In progress', 'YELLOW', 'Somebody works on it'),
    ('In review', 'BLUE', 'Waits for a second pair of eyes'),
    ('Waiting for proof', 'ORANGE', 'Done on paper, needs a test'),
    ('Done', 'PURPLE', 'The sentence under Done when is true'),
]
FAMILY = {
    'A': 'Assembly',
    'C': 'Electronics',
    'E': 'Electrical',
    'H': 'Making',
    'L': 'Logistics',
    'N': 'Line',
    'S': 'Quality',
}
FIRST = ('N07', 'N11', 'H-Polymer')
EASY = {'F12', 'F22', 'F29', 'F31', 'F49', 'F53', 'T15', 'T16', 'P08'}
WANTED = {'F26', 'F28', 'F54', 'F55', 'F56', 'F01', 'F05', 'F34', 'B01', 'B06'}


def gh(*args, data=None):
    """One call to GitHub. Waits and tries again when GitHub asks for a pause."""
    for turn in range(6):
        p = subprocess.run(
            ['gh', *args],
            input=None if data is None else json.dumps(data),
            capture_output=True,
            text=True,
            encoding='utf-8',
        )
        if p.returncode == 0 and '"errors":[' not in p.stdout[:400]:
            return json.loads(p.stdout) if p.stdout.strip().startswith(('{', '[')) else p.stdout
        text = p.stderr + p.stdout[:600]
        if (
            'rate limit' in text.lower()
            or 'secondary' in text.lower()
            or 'submitted too quickly' in text.lower()
            or 'HTTP 5' in text
        ):
            print('  GitHub asks for a pause, waiting', 30 * (turn + 1), 's', flush=True)
            time.sleep(30 * (turn + 1))
            continue
        raise RuntimeError(text.strip()[:600])
    raise RuntimeError('GitHub kept refusing, run the tool again later. It goes on where it stopped')


def graph(query, **variables):
    return gh('api', 'graphql', '--input', '-', data=dict(query=query, variables=variables))['data']


def write(*args, data=None):
    time.sleep(PACE)
    return gh(*args, data=data)


def read(path):
    with open(ROOT / path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def link(path, text=None):
    return f'[{text or path}]({BLOB}{path})'


def cards():
    """Every issue the board should have: key, title, body, labels, milestone, fields. Findings and trials come first, machines point to them."""
    findings, out = read('planning/findings.csv'), []
    results = {r['id']: r for f in ('verify/results.csv', 'physics/results.csv') for r in read(f)}
    for f in findings:
        checks = '\n'.join(
            (
                f"- `{c}`: {results[c]['question']}. Now **{results[c]['value'] or 'no data'} {results[c]['unit']}**, status {results[c]['status']}"
                if c in results
                else f"- `{c}`: design check, run `cargo run --release -- run --only {c}`"
            )
            for c in f['check'].split()
        )
        body = (
            f"## Problem\n\n{f['problem']}\n\n## Proposed fix\n\n{f['fix']}\n\n## Done when\n\n- [ ] {f['done_when']}\n"
        )
        body += f"\n## Models that watch it\n\n{checks}\n" if checks else ''
        body += (
            f"\n## Machines\n\n{', '.join(link('design/Machines/' + m, m) for m in f['machines'].split())}\n"
            if f['machines']
            else ''
        )
        body += (
            '\nA reviewer reported this. **First step: confirm it in the files** and write down where you saw it.\n'
            if f['confirmed'] == 'reported'
            else '\nConfirmed in the files.\n'
        )
        body += f"\nSource: {link('planning/findings.csv')}, line {f['id']}\n"
        specialist = f['area'] == 'safety' or f['id'] in ('F25', 'F26', 'F27')
        out.append(
            dict(
                key=f['id'],
                fixed=f['state'] == 'fixed',
                proof=f['state'] == 'proof',
                title=f"[{f['id']}] {f['title']}",
                body=body,
                labels=['type: finding', f"severity: {f['severity']}", f"area: {f['area']}"]
                + (['to confirm'] if f['confirmed'] == 'reported' else []),
                milestone='2 Bench trials' if f['severity'] == 'degrades' else '1 Sound on paper',
                fields=dict(
                    Kind='Finding',
                    Area=f['area'].capitalize(),
                    Severity=f['severity'].capitalize(),
                    Priority='Now' if f['severity'] == 'danger' else 'Later' if f['severity'] == 'degrades' else 'Next',
                    Needs='Owner decision' if f['kind'] == 'decision' else 'Specialist' if specialist else 'Computer',
                ),
            )
        )
    trials = [
        dict(
            id=f"T{int(t['no'][1:]):02d}",
            title=t['what'],
            machine='',
            pieces=t['pieces'],
            how=t['how'],
            passes_if=t['passes_if'],
            if_it_fails=t['if_it_fails'],
            what_can_hurt=t['what_can_hurt'],
            who=t['who'],
            before_you_start=t['before_you_start'],
            src='design/Papers/trials.csv',
        )
        for t in read('design/Papers/trials.csv')
    ] + [dict(t, src='planning/trials.csv') for t in read('planning/trials.csv')]
    for t in trials:
        body = f"## Before you start\n\n- **What can hurt:** {t['what_can_hurt']}\n- **Who:** {t['who']}\n- **First:** {t['before_you_start']}\n\nThis list is not complete. You take part {link('DISCLAIMER.md', 'at your own risk')}. If you are not sure, do not do it, and tell us what is unclear.\n\n"
        body += f"## What to do\n\n{t['how']}\n\nPieces: {t['pieces']}\n\n## Passed when\n\n- [ ] {t['passes_if']}\n\n## If it fails\n\n{t['if_it_fails']}\n"
        body += (
            f"\n## Machine\n\n{', '.join(link('design/Machines/' + m, m) for m in t['machine'].split())}\n"
            if t['machine']
            else ''
        )
        body += f"\n## Report\n\nWrite down what you expect before you start. Add a folder in {link('attempts/README.md', 'attempts')}, also when it failed. Do not test alone.\n\nSource: {link(t['src'])}, line {t['id']}\n"
        out.append(
            dict(
                key=t['id'],
                title=f"[{t['id']}] {t['title']}",
                body=body,
                labels=['type: trial'],
                milestone='2 Bench trials',
                fields=dict(
                    Kind='Trial',
                    Area='Process' if t['id'][0] == 'P' else 'Parts',
                    Priority='Next' if t['id'] in ('T01', 'T07', 'T15', 'T18', 'P01') else 'Later',
                    Needs='Bench',
                ),
            )
        )
    size = {r['module']: r for r in read('design/data/machines.csv')}
    level = {r['machine']: r['level'] for r in read('evals/evidence.csv')}
    names = dict(
        E0='E0 Proposed', E1='E1 Simulated', E2='E2 Reviewed', E3='E3 Tried', E4='E4 Measured', E5='E5 Repeated'
    )
    hazards = {}
    for h in read('design/Papers/hazards.csv'):
        hazards.setdefault(h['where'], []).append(h['hazard'])
    for m in read('planning/machines.csv'):
        i, s = m['id'], size[m['id']]
        mine = [f['id'] for f in findings if i in f['machines'].split() and f['state'] != 'fixed']
        tests = [t['id'] for t in trials if i in t['machine'].split()]
        body = f"{m['does']}\n\n| | |\n|---|---|\n| Files | {link('design/Machines/' + i, 'design/Machines/' + i)} |\n| Items | {s['items']}, of which {s['make']} made and {s['buy']} bought |\n| Axes | {s['axes']} |\n"
        body += f"| Known hazards | {', '.join(dict.fromkeys(hazards.get(i, []))) or 'none listed'} |\n\n## First proof\n\n{m['first_proof']}\n\n"
        body += '## Open findings\n\n' + (
            ''.join(f'- {{{x}}}\n' for x in mine)
            or 'None that name this machine alone. Many findings concern all machines.\n'
        )
        body += '\n## Trials\n\n' + ''.join(f'- {{{x}}}\n' for x in tests) if tests else ''
        body += (
            '\n## Way to proof\n\n'
            '- [ ] A person from the field has read the files. Serious findings are closed (E2)\n'
            '- [ ] Parts ordered or made from the files alone, without asking the author\n'
            '- [ ] Built from the assembly list, every deviation written down\n'
            '- [ ] Wired. Stop, brakes and limits tested before anything else\n'
            '- [ ] First attempt reported, whatever its result (E3)\n'
            '- [ ] First proof reached and measured (E4)\n'
            '- [ ] Repeated by somebody else (E5)\n\n'
            f"The level counts only when it stands in {link('evals/evidence.csv', 'the evidence ledger')}. This issue needs a **keeper**. Write a comment if you would like to look after it.\n"
        )
        out.append(
            dict(
                key=i,
                title=f"[{i}] {m['name']}: from drawing to proof",
                body=body,
                labels=['type: machine'],
                milestone='3 First three machines' if i in FIRST else '4 First line',
                fields=dict(
                    Kind='Machine',
                    Area=FAMILY[i[0]],
                    Evidence=names[level[i]],
                    Priority='Next' if i in FIRST else 'Later',
                    Needs='Workshop',
                ),
            )
        )
    for y in read('planning/systems.csv'):
        mine = [f['id'] for f in findings if f['area'] == y['area'] and not f['machines'] and f['state'] != 'fixed']
        body = (
            f"{y['what']}\n\nFiles: {link(y['folder'])}\n\n## First proof\n\n- [ ] {y['first_proof']}\n\n## Open findings in this field\n\n"
            + ''.join(f'- {{{x}}}\n' for x in mine)
        )
        body += '\n## Way to proof\n\n- [ ] Read by a person from the field, serious findings closed (E2)\n- [ ] First attempt reported (E3)\n- [ ] First proof reached and measured (E4)\n- [ ] Repeated by somebody else (E5)\n'
        early = y['id'] in ('SYS3', 'SYS4', 'SYS6', 'SYS7')
        out.append(
            dict(
                key=y['id'],
                title=f"[{y['id']}] {y['title']}: from drawing to proof",
                body=body,
                labels=['type: system', f"area: {y['area']}"],
                milestone='3 First three machines' if early else '4 First line',
                fields=dict(
                    Kind='System',
                    Area=y['area'].capitalize(),
                    Evidence='E1 Simulated',
                    Priority='Next',
                    Needs='Specialist' if y['area'] in ('safety', 'electrical') else 'Workshop',
                ),
            )
        )
    kind = {
        'made parts': 'Making',
        'frame': 'Mechanical',
        'assembly': 'Assembly',
        'electronics': 'Electronics',
        'bought parts': 'Parts',
        'quality': 'Quality',
        'software': 'Software',
        'material': 'Material',
        'safety': 'Safety',
    }
    for b in read('planning/self_build.csv'):
        body = f"## Today\n\n{b['today']}\n\n## Goal\n\n- [ ] {b['goal']}\n\n## First small step\n\n- [ ] {b['first_step']}\n\nHorizon: {b['horizon']}. Background: {link('docs/self-build.md', 'making itself')}\n"
        out.append(
            dict(
                key=b['id'],
                title=f"[{b['id']}] {b['title']}",
                body=body,
                labels=['type: self-build'],
                milestone='4 First line' if b['horizon'] == 'Factory 1' else '5 Factory 2',
                fields=dict(
                    Kind='Self-build',
                    Area=kind[b['blocks']],
                    Priority='Next' if b['horizon'] == 'Factory 1' else 'Later',
                    Needs='Computer',
                ),
            )
        )
    for c in out:
        c['labels'] += ['good first issue'] if c['key'] in EASY else ['help wanted'] if c['key'] in WANTED else []
    return out


def issues():
    """Existing issues of the repository by board key, and all by number."""
    keys, every = {}, {}
    for page in range(1, 40):
        got = gh('api', f'repos/{OWNER}/{REPO}/issues?state=all&per_page=100&page={page}')
        for i in got:
            if 'pull_request' in i:
                continue
            every[i['number']] = i
            if '<!-- board:' in (i['body'] or ''):
                keys[i['body'].split('<!-- board:')[1].split(' ')[0]] = i
        if len(got) < 100:
            return keys, every


def project():
    q = 'query($o:String!){repositoryOwner(login:$o){id ... on ProjectV2Owner{projectsV2(first:50){nodes{id number title url}}}}}'
    owner = graph(q, o=OWNER)['repositoryOwner']
    return owner['id'], next((p for p in owner['projectsV2']['nodes'] if p['title'] == TITLE), None)


VIEWS = (  # name, layout, filter
    ('Dangers first', 'table', 'kind:Finding -status:Done severity:Danger,"Stops build"'),
    ('Start here', 'table', 'is:open label:"good first issue","help wanted"'),
    ('Machines', 'board', 'kind:Machine'),
    ('Findings', 'table', 'kind:Finding -status:Done'),
    ('Bench trials', 'table', 'kind:Trial'),
    ('Makes itself', 'table', 'kind:Self-build'),
    ('Needs a specialist', 'table', 'needs:Specialist -status:Done'),
)


def views(board):
    q = 'query($p:ID!){node(id:$p){... on ProjectV2{views(first:50){nodes{name}}}}}'
    there = {v['name'] for v in graph(q, p=board['id'])['node']['views']['nodes']}
    who = gh('api', f'users/{OWNER}')
    base = f"orgs/{OWNER}" if who['type'] == 'Organization' else f"users/{who['id']}"
    for name, layout, text in VIEWS:
        if name not in there:
            write(
                'api',
                f"{base}/projectsV2/{board['number']}/views",
                '--input',
                '-',
                data=dict(name=name, layout=layout, filter=text),
            )


def options(rows):
    return [dict(name=r[0], color=r[1], description=r[2] if len(r) > 2 else '') for r in rows]


def fields(pid):
    q = 'query($p:ID!){node(id:$p){... on ProjectV2{fields(first:50){nodes{... on ProjectV2SingleSelectField{id name options{id name}}}}}}}'
    return {f['name']: f for f in graph(q, p=pid)['node']['fields']['nodes'] if f}


def items(pid):
    """Items on the board: issue number to item id and the names of the fields that are filled."""
    q = (
        'query($p:ID!,$c:String){node(id:$p){... on ProjectV2{items(first:100,after:$c){pageInfo{hasNextPage endCursor} nodes{id content{... on Issue{number}}'
        ' fieldValues(first:20){nodes{... on ProjectV2ItemFieldSingleSelectValue{field{... on ProjectV2SingleSelectField{name}}}}}}}}}}'
    )
    out, cursor = {}, None
    while True:
        page = graph(q, p=pid, c=cursor)['node']['items']
        for n in page['nodes']:
            if n['content'].get('number'):
                out[n['content']['number']] = (n['id'], {v['field']['name'] for v in n['fieldValues']['nodes'] if v})
        if not page['pageInfo']['hasNextPage']:
            return out
        cursor = page['pageInfo']['endCursor']


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')
    want = cards()
    assert len({c['key'] for c in want}) == len(want), 'two cards with one key'
    have, every = issues()
    new = [c for c in want if c['key'] not in have and not c.get('fixed')]
    want = [c for c in want if c['key'] in have or not c.get('fixed')]
    labels = {l['name'] for l in gh('api', f'repos/{OWNER}/{REPO}/labels?per_page=100')}
    need = {**LABELS, **{f'area: {x}': ('bfd4f2', f'Field: {x}') for x in AREAS}}
    stones = {m['title']: m['number'] for m in gh('api', f'repos/{OWNER}/{REPO}/milestones?state=all&per_page=100')}
    owner, board = project()
    print(
        f'{len(want)} cards, {len(new)} without an issue. Labels missing: {len(need.keys() - labels)}. Milestones missing: {len(MILESTONES.keys() - stones.keys())}. Board: {board["url"] if board else "missing"}'
    )
    if a.dry_run:
        for c in new:
            print(f"  {c['title'][:90]:92}{c['milestone']}")
        return

    for name in need.keys() - labels:
        write(
            'api',
            f'repos/{OWNER}/{REPO}/labels',
            '--input',
            '-',
            data=dict(name=name, color=need[name][0], description=need[name][1]),
        )
    for name in MILESTONES:
        if name not in stones:
            stones[name] = write(
                'api',
                f'repos/{OWNER}/{REPO}/milestones',
                '--input',
                '-',
                data=dict(title=name, description=MILESTONES[name]),
            )['number']

    for n, c in enumerate(new, 1):
        body = c['body']
        for key, i in have.items():
            body = body.replace('{' + key + '}', f"#{i['number']}")
        body += f"\n<!-- board:{c['key']} -->\n"
        i = write(
            'api',
            f'repos/{OWNER}/{REPO}/issues',
            '--input',
            '-',
            data=dict(title=c['title'], body=body, labels=c['labels'], milestone=stones[c['milestone']]),
        )
        have[c['key']] = every[i['number']] = i
        if n % 20 == 0 or n == len(new):
            print(f'  issues created: {n} of {len(new)}', flush=True)

    if not board:
        time.sleep(PACE)
        board = graph(
            'mutation($o:ID!,$t:String!){createProjectV2(input:{ownerId:$o,title:$t}){projectV2{id number title url}}}',
            o=owner,
            t=TITLE,
        )['createProjectV2']['projectV2']
        repo = gh('api', f'repos/{OWNER}/{REPO}')['node_id']
        graph(
            'mutation($p:ID!,$r:ID!){linkProjectV2ToRepository(input:{projectId:$p,repositoryId:$r}){repository{id}}}',
            p=board['id'],
            r=repo,
        )
        graph(
            'mutation($p:ID!,$s:String!,$r:String!){updateProjectV2(input:{projectId:$p,shortDescription:$s,readme:$r,public:false}){projectV2{id}}}',
            p=board['id'],
            s='From drawing to proof: every machine, finding, trial and the long list until the factory can make itself',
            r=(ROOT / 'planning/board.md').read_text(encoding='utf-8'),
        )
        status = fields(board['id'])['Status']
        graph(
            'mutation($f:ID!,$o:[ProjectV2SingleSelectFieldOptionInput!]){updateProjectV2Field(input:{fieldId:$f,singleSelectOptions:$o}){projectV2Field{... on ProjectV2SingleSelectField{id}}}}',
            f=status['id'],
            o=options(STATUS),
        )
    got = fields(board['id'])
    for name, rows in FIELDS.items():
        if name not in got:
            time.sleep(PACE)
            graph(
                'mutation($p:ID!,$n:String!,$o:[ProjectV2SingleSelectFieldOptionInput!]){createProjectV2Field(input:{projectId:$p,dataType:SINGLE_SELECT,name:$n,singleSelectOptions:$o}){projectV2Field{... on ProjectV2SingleSelectField{id}}}}',
                p=board['id'],
                n=name,
                o=options(rows),
            )
    got = fields(board['id'])

    on = items(board['id'])
    planned = {have[c['key']]['number']: c['fields'] for c in want}
    proof = {have[c['key']]['number'] for c in want if c.get('proof')}
    for number, i in every.items():  # tasks that were there before
        if number not in planned and i['state'] == 'open':
            planned[number] = dict(Kind='First task', Priority='Next', Needs='Nothing')
    done = 0
    for number, values in planned.items():
        item, filled = on.get(number, (None, set()))
        if not item:
            time.sleep(PACE)
            item = graph(
                'mutation($p:ID!,$c:ID!){addProjectV2ItemById(input:{projectId:$p,contentId:$c}){item{id}}}',
                p=board['id'],
                c=every[number]['node_id'],
            )['addProjectV2ItemById']['item']['id']
        ready = values['Kind'] in ('Finding', 'Trial', 'First task') and values.get('Priority') != 'Later'
        status = 'Waiting for proof' if number in proof else 'Ready' if ready else 'Open'
        values = {k: v for k, v in dict(values, Status=status).items() if k not in filled}
        if values:
            time.sleep(PACE)
            parts = []
            for n, (k, v) in enumerate(values.items()):
                option = next(o['id'] for o in got[k]['options'] if o['name'] == v)
                parts.append(
                    f'a{n}:updateProjectV2ItemFieldValue(input:{{projectId:"{board["id"]}",itemId:"{item}",fieldId:"{got[k]["id"]}",value:{{singleSelectOptionId:"{option}"}}}}){{projectV2Item{{id}}}}'
                )
            graph('mutation{' + ' '.join(parts) + '}')
        done += 1
        if done % 20 == 0 or done == len(planned):
            print(f'  board items ready: {done} of {len(planned)}', flush=True)
    views(board)
    print('Board:', board['url'])


if __name__ == '__main__':
    main()
