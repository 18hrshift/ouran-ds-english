# Other languages

Spanish (`es`), French (`fr`), Italian (`it`), Brazilian Portuguese (`pt-BR`), German (`de`) and Hungarian (`hu`), at Beta 1 revision 3 (French is at revision 2).

**These are AI translations** made from the English script in this repository. No native speaker has reviewed them and no one has played them start to finish. Corrections are very welcome: [report a problem](https://github.com/18hrshift/ouran-ds-english/issues/new/choose).

Each folder holds:

- `tr_*.tsv`: the script, as `key<TAB>text`. The key is a hash of the line type, the Japanese and the English, so a changed English line shows up as untranslated.
- `arm9.txt`: short system messages, with a byte limit on each line.
- `subs.txt`: movie subtitles.
- `STYLE.md`: names, honorifics and forms of address.

Check a language after editing it. This reports missing lines, broken format codes and text that does not fit the dialogue box (4 rows of 32 characters):

```
python tools/localize_script.py status es
```

`tools/localize_script.py build` writes the game-ready JSON. A full ROM build also needs your own extracted game data, the prepared English scaffold, the translated artwork and the accented font, which are not distributed here. The two `tools/build_localized_*.py` art scripts are included for reference and need that artwork to run.
