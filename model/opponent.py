"""Place the opponent's chips on finished pages.  python3 opponent.py model.gguf pages.json out.json
Needs llama-cpp-python and SmolLM2-135M-Instruct in Q4_1 (it ships in the PyPI package llm-smollm2)."""
import json, sys
import numpy as np
from llama_cpp import Llama

SCORE = [0, 40, 60, 75, 90, 100]
SOFTEN = 1.3    # above 1 makes it less sure of itself


def logprobs(llm, before, words):
    """How likely each word is to come next. The text before the gap is read once."""
    space = '' if not before or before[-1] in '\n"(-—' else ' '
    start = llm.tokenize(before.rstrip(' ').encode(), add_bos=True)
    llm.reset(); llm.eval(start)
    n, first, out = len(start), llm.scores[len(start) - 1].copy(), []
    for word in words:
        tokens, row, total = llm.tokenize((space + word).encode(), add_bos=False), first, 0
        llm.n_tokens = n
        for i, k in enumerate(tokens):
            row = row - row.max(); total += row[k] - np.log(np.exp(row).sum())
            if i < len(tokens) - 1: llm.eval([k]); row = llm.scores[llm.n_tokens - 1].copy()
        out.append(float(total))
    return np.array(out)


def place(p):
    """Put each chip where it adds the most expected points."""
    chips = [0] * 5
    for _ in range(5):
        j = max(range(5), key=lambda j: p[j] * (SCORE[chips[j] + 1] - SCORE[chips[j]])); chips[j] += 1
    return chips


if __name__ == '__main__':
    llm = Llama(sys.argv[1], n_ctx=1024, logits_all=True, verbose=False)
    pages = json.load(open(sys.argv[2])); total = 0
    for page in pages:
        for b in page['bets']:
            before = '\n\n'.join(page['text'][:b['p']] + [page['text'][b['p']][:b['a']]])
            l = logprobs(llm, before, b['w']) / SOFTEN; p = np.exp(l - l.max())
            b['m'][3] = place(p / p.sum()); total += SCORE[b['m'][3][b['t']]]
    json.dump(pages, open(sys.argv[3], 'w')); print('average', total / len(pages))
