# Guess the next word

A daily game: **https://nextword.cameron.rs**

Seven words are missing from a page of an old novel. You have five chips to bet on each, and a small language model gets the same page and the same chips. Everyone gets the same page each day.

One to five chips on the right word score 40, 60, 75, 90 or 100. The first chip is worth the most, so it pays to go all in when you are sure and to spread out when you aren't.

## The site

`site/` is static, with no build step.

- `index.html` is the whole game. Results and streaks are kept in the player's own browser. The date picks the page, so nothing has to run at midnight.
- `game.json` holds the start date, the number of days and the model's average scores.
- `days/1.json` is day 1, and so on. Each file already holds the bets the model made, so no model runs when someone plays. After the last day it starts again from the first.

```sh
cd site && python3 -m http.server
```

## The model

`model/` has everything that made the pages. The model is a 4.2-million-parameter transformer trained from scratch on 41 public-domain novels (6.3 million words) in 27 minutes on two CPU cores. The seven books quoted in the game were kept out of its training.

```sh
cd model                                  # needs torch and numpy
# put the GITenberg book folders in gb/, then:
python3 prep.py                           # tokenise, hold out the seven books
python3 train.py                          # saves checkpoints as it goes
mkdir -p page && python3 rounds.py 56 7,1,60 4,1,200    # choose passages and wrong answers
python3 split.py page/rounds.json ../site # one file per day
```

`data/rounds.json` is the output of the third step, so `python3 split.py data/rounds.json ../site` rebuilds the days without training anything. To add days, make more passages and append them: changing the order would change days people have already played.

The passages come from public-domain texts at Project Gutenberg, through GITenberg.
