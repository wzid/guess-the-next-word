# Guess the next word

A daily game: **https://nextword.cameron.rs**

Seven words are missing from a page of an old novel. You have five chips to bet on each, and a small language model gets the same page and the same chips. Everyone gets the same page each day.

One to five chips on the right word score 40, 60, 75, 90 or 100. The first chip is worth the most, so it pays to go all in when you are sure and to spread out when you aren't.

## The site

`site/` is static, with no build step.

- `index.html` is the whole game. Streaks and past results are kept in the player's own browser.
- `ai/index.html` explains the AI to players, at https://nextword.cameron.rs/ai. Its examples are real output from saved checkpoints of the tiny model.
- `game.json` holds the average scores: the opponent's, and the tiny model's as it learned.
- `api/wake.mjs` runs once a day so the free database isn't paused for being quiet.

```sh
cd site && python3 -m http.server
```

## Tests

Most people play on a phone, so the tests in `tests/` play the game at nine screen sizes, with the browser's own bars taking up their usual space, in Safari's engine for iPhones and Chrome's for Android. They check that the gap, all five words and the lock button are on screen together for every word, that the quote never sits in a scrolling box of its own, that nothing scrolls sideways, and that buttons are big enough to tap. They use a made-up page and a stand-in for the database, and GitHub runs them on every push.

```sh
npm ci && npx playwright install chromium webkit
npm test
```

## Visitor counts

Umami counts visits, where they came from, and three events: `Start`, `Finish` and `Share`. It uses no cookies, and only runs on nextword.cameron.rs. To see how a post did, tag its link: `https://nextword.cameron.rs/?utm_source=hackernews`.

## The database

`supabase/migrations/` sets up a Supabase project.

- `game.days` holds the pages, in an order that isn't in this repo. `game.plays` holds one row per browser per day, under a random id.
- Neither table can be read from outside. The browser calls a few functions. `nw_open` refuses any day that hasn't started and returns the text only up to the first gap. `nw_bet` stores a bet for good, then reveals that word and the text up to the next gap. Days change at midnight Eastern.
- `select * from game.stats;` in the SQL editor shows plays, finishes, shares and how many people came back the next day.

## The opponent

Players bet against [SmolLM2-135M-Instruct](https://huggingface.co/HuggingFaceTB/SmolLM2-135M-Instruct) (Apache 2.0). It averages 499 points out of 700 and gets 67% of the words right. Its bets were worked out ahead of time by `model/opponent.py` and are the last of the four sets stored with each word. Pages 1 and 2 keep the tiny model's bets, because people had already played them.

## The tiny model

`model/` has everything that made the pages. The tiny model was the first opponent, and the `/ai` page shows it learning. It averages 347. It is a 4.2-million-parameter transformer trained from scratch on 41 public-domain novels (6.3 million words) in 27 minutes on two CPU cores. The seven books quoted in the game were kept out of its training.

```sh
cd model                                  # needs torch and numpy
# put the GITenberg book folders in gb/, then:
python3 prep.py                           # tokenise, hold out the seven books
python3 train.py                          # saves checkpoints as it goes
mkdir -p page && python3 rounds.py 56 7,1,60 4,1,200    # choose passages and wrong answers
python3 split.py page/rounds.json pages.json   # finished pages, ready for game.days
```

To add days, insert new pages after the last `n` in `game.days`. Changing an existing day would change something people have already played.

The passages come from public-domain texts at Project Gutenberg, through GITenberg.
