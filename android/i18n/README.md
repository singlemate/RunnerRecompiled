# Interface translations

Edit `catalog.json` in UTF-8. Each Russian key has an array with the target
(`a` for Android, `d` for desktop, `b` for both), followed by English,
German, French, Spanish, Portuguese, Polish and Simplified Chinese.
Keep formatting placeholders and literal backslash-n sequences intact.

Run `python android/i18n/generate.py` from the repository root and commit
the generated Android and desktop tables. Run
`python android/i18n/generate.py --check` to validate the catalog and the
generated tables without writing files. CI checks literal keys, duplicate
keys, formatting placeholders and missing or stale translations. Dynamic
messages and visual layout still need manual review.

On Android, the interface follows the system language on first launch.
Existing installations start with the interface language previously
selected through the game language. Changes to the two settings are
independent. Game languages and audio depend on the imported GOG files.
