# Labels for a copy in app code, a name or a word

All three are should-fix. Each item of either reviewer's list is one finding, a `fix` at its first place.

- smell:S1 A copy in app code, or a business rule repeated in a skill or doc a model acts on, as `~/.claude/agents/copy-reviewer.md` says. Class `duplication`. Name every place by `file:line`. An item with one place is smell:S4, one entry with the smell list's.
- smell:S5 A clash or a bad name, as `~/.claude/agents/domain-language-reviewer.md` says. Class `naming`, kind `synonyms` for two words, `two-meanings` for one word, or `bad-name` for any other, a test file's name too.
- core:S4 A break of a written naming rule, the glossary or a ruling, quoted. Class `naming`, kind `wrong-word`, or `stale-entry` for a glossary entry that the diff makes untrue.
