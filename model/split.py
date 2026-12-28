"""Turns rounds.json into finished pages: one JSON list, in no particular order.

    python3 split.py page/rounds.json pages.json

Keep both files out of git. The pages go into the game.days table, and the order they go in is the secret.

The model plays by the same rules as the player: five chips on five words. Here it places them to get
the best expected score from its own odds, at four points in its training."""
import collections, json, random, re, sys
src, out = sys.argv[1], sys.argv[2]
SCORE = [0, 40, 60, 75, 90, 100]        # points for having 0-5 chips on the right word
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

days = [day(r) for r in R]; random.SystemRandom().shuffle(days)
json.dump(days, open(out, 'w'), ensure_ascii=False)
total = lambda d, k: sum(SCORE[b['m'][k][b['t']]] for b in d['bets'])
avg = [round(sum(total(d, k) for d in days) / len(days)) for k in range(4)]
s = sorted(total(d, 3) for d in days)
print(len(days), 'days. Model average by stage', avg, 'finished model: low', s[0], 'median', s[len(s) // 2], 'high', s[-1], collections.Counter(d['title'] for d in days))
