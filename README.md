# Krillion question bank and answer key

Prompts of Krillion Unlimited, Classic mode (https://playdaily.org/krillion), with the game's One in a Krillion answers and Bryce's own answers.

No Krillion set goes to Quizlet (2026-11-04): the three sets made were deleted and `k_replace.sh` exits at once.

| File | Contents |
|---|---|
| `bank.jsonl`, `bank2.jsonl`, `bank3.jsonl` | One prompt a line: id, text, category, and the answer list the game shows after a round (tiers 0 to 5, at most 10 answers a tier; tier 5 is One in a Krillion) |
| `seeds*.txt` | Bryce's answers, as he sent them (`prompt; answer.`) |
| `verdicts.jsonl` | The tier the game's scoring endpoint gave each of Bryce's answers, when its prompt was dealt |
| `krillion_deck.txt` | Quizlet deck, prompt TAB answers: Bryce's answers first, then every One in a Krillion answer |
| `krillion_mine.txt` | Quizlet deck, one answer a prompt (Bryce's newest) |
| `krillion_picker.html` | The answer picker: choose one answer a prompt, download the Quizlet file |
| `set_id_full.txt`, `set_id_mine.txt` | The current Quizlet set of each deck |

| Script | Use |
|---|---|
| `k_collect2.py`, `k_collect2.sbatch` | Collector (cluster job): deals games until 100 deals in a row bring at most 2 new prompts |
| `k_deck.py` | Builds both decks and `krillion_data.json` from the bank and seeds |
| `k_page.py` | Builds `krillion_picker.html` |
| `k_replace.sh full` or `k_replace.sh mine` | Makes a new Quizlet set from the deck, checks it card by card, then deletes the old set |
| `qz_job.sbatch`, `w_make.py`, `w_delete.py`, `w_hold.py` | The Quizlet steps, run as cluster jobs in real Chrome on a virtual display, signed in by the cookies in `~/.config/quizlet_state.json` |
| `w_cookies.py`, `qz_probe.py` | Refresh the saved sign-in from the work laptop's chat Chrome (when Quizlet signs the cluster out); test the sign-in on the cluster |
| `work_ps.sh`, `work_put.sh` | Relay helpers for the work laptop |


## Layout (2026-11-09)

| Folder | Holds |
|---|---|
| `10_quizlet/` | the answer bank, the Quizlet sets and their publishing (`k_*.py`, `qz_*`, `w_*`), the bank's built pages, `site/`, `sweep/`, and `paced/`; scripts run from this folder |
| `20_endless/` | the playdaily.org Endless scripts, run on the Mint from `~/krillion/` |
| `30_io/` | the krillion.io bots and pulls (`io_*.py`, `kio_*.py`), their answer files, and `claims/` |
| `40_multi/` | the playdaily.org multiplayer collectors and their answer files |
| `99_overall/output/logs/` | every job's log |

Each stage keeps its data beside its code, as its scripts read it.

## Rate (measured 2026-11-03 from one cluster address, 20 s a level, k_rate.py)

| In flight | Deals a second | Answers scored a second | Median latency | Refused |
|---|---|---|---|---|
| 128 | 1,196 | 1,240 | 0.10 s | 0 |
| 256 | 2,327 | 2,270 | 0.11 s | 0 |
| 512 | 2,173 | 2,001 | 0.23 to 0.25 s | 0 |

256 requests in flight is the peak (about 2,300 a second); 512 doubles latency with fewer requests a second. The site refused nothing at any level.

## Rate limit added by the site (measured 2026-11-04, 00:10 ET)

From about 23:50 ET on 2026-11-03, after the answer sweep ran at about 3,000 requests a second, the scoring endpoint answers
`429 {"error":"request unavailable"}` with `Retry-After: 2`. On one fresh ticket, 12 of 60 answers sent 1 a second were accepted. The
sweep (`k_sweep.py`) was stopped at 3,417 of 67,122 answers; its hits are in `10_quizlet/sweep/hits_*.tsv`.

## The bank page (`k_browse.py`, rebuilt every 5 minutes by `k_refresh.sbatch`, pushed hourly by `k_publish.sh`)

- Cards sort by the number of times we saw the prompt dealt (top-right number): bank deals, multiplayer reveals, and Puffer Party rounds.
- 16 standard categories, mapped from the game's own; a prompt with none takes its closest playdaily.org prompt's category.
- Multiplayer rewordings join their prompt's card (`k_match.canon`); refused answers sit in the page source as HTML comments.
- Pages of 60 cards; tiers fold to 2 lines (See more, See less); tier toggles and preferred answers are kept in the browser's local
  storage, and the Q icon downloads the preferred answers as Quizlet flashcards (prompt, a tab, the answers).
- The game masks profanity in the browser; `40_multi/mp_listen.py` loads its script with the mask off (2026-11-06), and earlier masked
  answers take the one known answer fitting the mask, or are dropped.

## Collectors by game mode (2026-11-06)

| Mode | Collector | Writes |
|---|---|---|
| playdaily.org Classic and Endless | `k_collect2.py` (runs until 100 deals bring at most 2 new prompts) | `bank*.jsonl` |
| playdaily.org multiplayer rooms | `40_multi/mp_listen.py` (`mp_listen.sbatch`) | `40_multi/answers.jsonl`, `40_multi/ours.jsonl` |
| playdaily.org 1 vs 1 Duel and Krillocity races | `40_multi/k_modes.py` MODE=duel, MODE=race (`40_multi/k_modes.sbatch`), typing the test answers only | `40_multi/modes_prompts.jsonl`, `40_multi/modes_answers.jsonl`, `40_multi/modes_raw.jsonl` |
| Krillocity daily race (7 prompts a day, today and yesterday served) | `40_multi/k_blitz_daily.py`, hourly in `k_modes.sbatch` | `40_multi/blitz_daily.jsonl` |
| krillion.io daily dive, Unlimited, and packs | `30_io/io_pull.py`, `30_io/io_daily.py` (hourly in `k_refresh.sbatch`) | `30_io/io_bank.jsonl` |
| krillion.io Puffer Party | `30_io/io_party.py`, four bots (`io_party.sbatch`, N=1 to 4, SIZE 1V1, 3S, 4–6, 8–10), Rated and Quick Play in turn | `30_io/party_answers_<N>.jsonl` |

Duel and races put the bot against real players: with the bank's rarest answers it won a race by 19,000 m and a Duel 7,000 m to
1,850 m, so both modes type the test answers (`RACE_ANSWERS=bank` restores the bank answers in races).

## Test answers and autocorrect (2026-11-07)

- Every bot tests the five assfish answers, then the world's 50 most common first names of any gender (`names_test.json`,
  from https://forebears.io/earth/forenames), in rank order.
- An answer the game autocorrects counts as typed: each collector saves the typed form (`sent`) beside the game's spelling, and the page
  lists both in the game's tier. Test results saved before 2026-11-07 kept only the game's spelling; the page recovers the typed test
  answer spelled the same in letters and digits.

## krillion.io only (2026-11-07)

The bank holds krillion.io's data alone (`k_browse.py` IO_ONLY, the default): playdaily.org's prompts and tiers differ. Only 16 of
krillion.io's 252 answer sheets share a wording with playdaily.org's 2,434 prompts; on those 16, krillion.io's sheet lists 627 of the
680 answers playdaily.org lists, and 400 of the 627 share a tier. `IO_ONLY=0 python3 k_browse.py` builds the page from both sites.

The playdaily.org collectors (`40_multi/mp_listen.sbatch`, `40_multi/k_modes.sbatch`, `k_collect2.py`) were stopped on 2026-11-07, since the
bank holds krillion.io's data alone; their files stay in `40_multi/` and `bank*.jsonl`.
