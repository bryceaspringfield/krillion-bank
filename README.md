# Krillion question bank

A searchable bank of Krillion prompts and answers organized by the game's scoring tiers.

## Screenshot

![Krillion question bank with search, category filters, and color-coded answer tiers](docs/images/question-bank.png)

## Use

- Open the [public question bank](https://bryceaspringfield.github.io/krillion-bank/).
- Search prompts or answers, filter by category, or toggle individual scoring tiers.
- Expand a tier to see more of its answers.

## Repository layout

| Folder | Contents |
| --- | --- |
| `10_quizlet/` | Question bank, deck, and site builders |
| `30_io/` | krillion.io answer-sheet collection and Puffer Party records |
| `20_endless/`, `40_multi/` | Earlier playdaily.org Endless and multiplayer collection |
| `99_overall/` | Prompt coverage checks |
| `gh-pages` branch | Published site |

## Build

The builder reads saved answer files, `krillion_data.json`, and `names_test.json` from the checkout path configured in `10_quizlet/k_browse.py`.

```sh
PUBLIC=1 python3 10_quizlet/k_browse.py krillion_bank.html
```

Open `krillion_bank.html` in a browser.

## Sources

- The default bank uses krillion.io answer sheets for the daily dive, Unlimited, and packs, plus Puffer Party reveals.
- Set `IO_ONLY=0` to include earlier playdaily.org Krillion and Krillocity records when building locally.

## License

- [PolyForm Noncommercial 1.0.0](LICENSE.md): people, nonprofits, schools, public research, and government bodies may use, copy, change, and share it; commercial use is not allowed.
- Credit is appreciated but not required.
- The license covers this repository's code. Data gathered from other sites stays with its sources.
