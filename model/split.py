"""Turns rounds.json into one small file per day.

    python3 split.py rounds.json ../site

The model plays by the same rules as the player: five chips on five words. Here it places them to get
the best expected score from its own odds, at four points in its training."""
import collections, json, os, random, re, sys
src, out = sys.argv[1], sys.argv[2]; random.seed(2027)
START = '2026-12-28'; SCORE = [0, 40, 60, 75, 90, 100]        # points for having 0-5 chips on the right word
rows = json.load(open(src)); head, R = rows[0], rows[1:]
head['read'] = head['read'][-4:]
GRIM = re.compile(r"\b(dying|died|death|funeral|coffin|suicide|mad(man|woman)|lunatic|asylum|artificial respiration|cannibal\w*|knife|pistol|revolver|strangl\w*|insane|idiot\w*)\b", re.I)
R = [r for r in R if r['text'][-1][-1] in '.?!"\'' and not GRIM.search(' '.join(r['text']))]

def place(odds):
    c = [0] * 5
    for _ in range(5): j = max(range(5), key=lambda j: odds[j] * (SCORE[c[j] + 1] - SCORE[c[j]])); c[j] += 1
    return c
def day(r):
    text = r['text'][:]
    if text[-1].count('"') % 2 and text[-1][-1] != '"': text[-1] += '"'
    bets = [{'p': b['p'], 'a': b['a'], 'b': b['b'], 'w': ['I' if w == 'i' else w for w in b['w']], 't': b['t'], 'm': [place(o) for o in b['o'][-4:]]} for b in r['bets']]
    for b in bets: assert text[b['p']][b['a']:b['b']].lower() == b['w'][b['t']].lower() and len(set(b['w'])) == 5
    return {'title': r['title'], 'author': r['author'], 'year': r['year'], 'text': text, 'bets': bets}

by = collections.defaultdict(list)
for r in R: by[r['title']].append(day(r))
for v in by.values(): random.shuffle(v)
practice = [v.pop() for v in by.values() for _ in range(2)]; random.shuffle(practice)
days, prev = [], None
while any(by.values()):                                        # never the same book two days running while there is a choice
    left = [k for k in by if by[k] and k != prev] or [k for k in by if by[k]]
    prev = random.choices(left, [len(by[k]) ** 2 for k in left])[0]; days.append(by[prev].pop())
first = next(i for i, d in enumerate(days) if d['text'][0].startswith('She was both beautiful and young'))   # an easy one to open with
def ok(L): return all(a['title'] != b['title'] for a, b in zip(L, L[1:]))
d = days.pop(first); days.insert(0, d)
for i in range(1, len(days)):                                  # mend any repeat that moving it left behind
    if days[i]['title'] == days[i - 1]['title']:
        j = next(j for j in range(2, len(days)) if ok((lambda L: (L.__setitem__(i, days[j]), L.__setitem__(j, days[i]), L)[2])(days[:]))); days[i], days[j] = days[j], days[i]
extra = practice[:]                                            # held back while ordering; they go on the end, so no dated page ever moves
while extra: days.append(extra.pop(next((i for i, d in enumerate(extra) if d['title'] != days[-1]['title']), 0)))
os.makedirs(f'{out}/days', exist_ok=True)
for f in os.listdir(f'{out}/days'): os.remove(f'{out}/days/{f}')
for i, d in enumerate(days, 1): json.dump(d, open(f'{out}/days/{i}.json', 'w'), ensure_ascii=False, separators=(',', ':'))
total = lambda d, k: sum(SCORE[b['m'][k][b['t']]] for b in d['bets'])
avg = [round(sum(total(d, k) for d in days) / len(days)) for k in range(4)]
json.dump({'start': START, 'days': len(days), 'read': head['read'], 'avg': avg}, open(f'{out}/game.json', 'w'))
s = sorted(total(d, 3) for d in days)
print(len(days), 'days. Model average by stage', avg, 'finished model: low', s[0], 'median', s[len(s) // 2], 'high', s[-1], collections.Counter(d['title'] for d in days))
