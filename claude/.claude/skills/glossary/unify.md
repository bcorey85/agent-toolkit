# Unify: settle one meaning per word

Settle the domain language of one area with the user, then rename to it in one batch. `/glossary unify <folder or
domain>` sets the area. With no area, use the one this session or the branch works in, and say which.

## 1. Read what is already settled

Read, before you judge any name:

- the glossary, with its retired words;
- the word rulings in the branch's plan and decision log, and any vocabulary doc in the area's planning folder
  (`rg -il 'vocabulary|domain language|glossary' -g '*.md'`);
- the area's CLAUDE.md naming rules.

List each ruled name with its reason, and each rejected name. Then list the frozen words: JSON keys, codes, columns,
printed output and message text that another program or repo reads. Search the consumer's repo when you have it. When
you do not, treat every printed key, code and message as frozen.

Done when every ruling you list has a `file:line`, or you can name the places you searched and found none.

## 2. Collect the words

List every public function, type, module and constant in the area, and the words its docs use for the same things. For
each function, read its signature, docstring, return paths and raise paths, and find who calls it. In a large area, start
from the entry points and follow the calls; read loaders and caches by signature.

Done when every module in the area is on the list or named as skipped.

## 3. Find the problems

- **Several words, one meaning**, and **one word, several meanings**: run the Drift checks in `SKILL.md`, without
  its output format or closing line. Include a settled word that the code or the glossary now uses another way.
- **A name that hides what the code does.** Compare each name with the body:
  - it raises or stops the request, but reads as a lookup, a filter or a check;
  - it always gives the same answer, but reads as a decision;
  - it acts only in some cases, but reads as unconditional;
  - it returns part of a set, or a wider set, than it names;
  - it can hold something else than it says, such as a stand-in user or a third state in a yes/no name;
  - it holds more than one thing;
  - it reads as live, but nothing calls it. Report this as a design question, not a rename.
- **A name that repeats its path**: read it as its caller writes it, import line included.

Two areas may use one word differently. Name the boundary, and leave a word that never crosses it.

Done when each problem has a `file:line` and one sentence on what a reader would wrongly believe.

## 4. Agree on the words as one set

Show the user, in one message:

1. **The language**: a table of each core word and its one meaning. Cover the actors, the things acted on and every outcome. Two
   rows that a reader could swap mean one of them needs another word.
2. **The renames**: a table of the name now, what it sounds like, what it does, and the proposed name. Worst first: the
   names that could cause a wrong change to security, money or data lead.
3. **Frozen words** that stay, and any earlier ruling a proposal would replace, quoted with its date.

Before you propose a name:

- use the product's or the source system's own word where it has one;
- write its call line, and its import line when the module changes, and show both for each rename where they decide it;
- check the glossary, the rejected names and the code for the same word with another meaning;
- let a function that can stop the request say so, and a delete or a write say so.

A type or helper that needs a name only because it bundles unrelated things: propose removing it instead.

Then list what you did not read, and any stale doc or design question you found, one line each. Keep a small rename that
misleads nobody out of the table, and give only the count.

Stop for the user's answer. Rename nothing until they have ruled on the table. When a ruling changes one word, show the
rows it touches again, not only that name.

## 5. Record, then rename once

- Write each confirmed word to the glossary in that file's own format, and each replaced one as its alias or retired
  word. No glossary: offer `/glossary setup`, and keep the table in the report.
- With a plan, add one line per ruling to its decision log, in the form `~/.claude/skills/_shared/plan-format.md` gives
  for a word ruling.
- Hand every rename to `/refactor` as one batch: old name, new name, the files in scope, the frozen words, and "no
  behavior or output change". When a plan phase is open on those files, hand the batch to that phase.
- After the batch lands, search the area for each retired name, in code, tests, docs and comments. Report every hit
  that is not a frozen word.

Done when that search is clean and the glossary holds every row of the language table.
