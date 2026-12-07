# Krillion question bank and answer key

This repository builds a searchable bank of Krillion prompts and answers arranged by the game's scoring tiers. The default bank uses krillion.io. The checkout also contains collectors and deck builders for earlier playdaily.org data.

| Stage | Code and outputs |
|---|---|
| `10_quizlet/` | `k_collect2.py` collected playdaily.org prompts and answer tiers in `bank*.jsonl`. `k_deck.py` combines those records with saved answers and verdicts to write `krillion_data.json`, `krillion_deck.txt`, and `krillion_mine.txt`. `k_page.py` writes `krillion_picker.html`. `k_validate.py` checks collected answers, and `k_browse.py` builds `krillion_bank.html`. |
| `20_endless/` | `k_endless.py` and `k_endless_cdp.py` read a local `answers.json` on the Mint machine and log playdaily.org Endless rounds in `endless_log.tsv`. `k_mp_cdp.py` records multiplayer reveals in `mp_reveals.jsonl`. |
| `30_io/` | `io_pull.py` saves krillion.io answer sheets under `raw/` and builds `io_bank.jsonl`. `io_daily.py` records completed single-player dives in `daily_played.tsv`. `io_party.py` and the `kio_*.py` scripts collect Puffer Party records in `party_answers_*.jsonl`. |
| `40_multi/` | `mp_listen.py` recorded playdaily.org multiplayer prompts and answers in `answers.jsonl` and `ours.jsonl`. `k_modes.py` recorded Duel and Krillocity race data in `modes_*.jsonl`. `k_blitz_daily.py` wrote `blitz_daily.jsonl`. |
| `99_overall/` | `code/coverage_estimate.py` summarizes prompt coverage from Puffer Party records. Slurm jobs write logs under `output/logs/`. |

## Run

The bank builder uses the configured checkout at `/home/baspring/projects/independent/krillion`. Supply `10_quizlet/krillion_data.json`, `10_quizlet/names_test.json`, and the saved answer files. Run `python3 10_quizlet/k_browse.py` from the project root and open `10_quizlet/krillion_bank.html`. Set `IO_ONLY=0` to include saved playdaily.org records.

The page groups reworded prompts, sorts prompts by deal count, and lets readers download selected answers as a tab-separated flashcard file. The Quizlet publishing script `k_replace.sh` is retired.

The recurring Slurm job, `10_quizlet/k_refresh.sbatch`, runs the daily-dive collection and answer validation and starts `refresh_party.py` for Puffer Party records. The `30_io/STOPPED` marker gates standalone collector jobs. The playdaily.org collection scripts are historical.

`10_quizlet/k_publish.sh` builds `10_quizlet/site/index.html` with the personal answer fields cleared and publishes the page from the configured site checkout. [Public question bank](https://bryceaspringfield.github.io/krillion-bank/).

## Data sources

- The default bank uses krillion.io's answer sheets for the daily dive, Unlimited, and packs, plus Puffer Party reveals. [krillion.io](https://krillion.io/), [Puffer Party](https://krillion.io/party).
- Earlier files use playdaily.org's Krillion and Krillocity prompts, revealed answers, and scored test answers. [Krillion](https://playdaily.org/krillion), [Krillocity](https://playdaily.org/krillocity).
- Earlier files also include locally supplied answers and a forename list in `10_quizlet/names_test.json`. [Forebears forenames](https://forebears.io/earth/forenames).
