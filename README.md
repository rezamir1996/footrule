# FootRule

A stated total has to equal the sum of the stated parts.

Every report, invoice pack, budget sheet and KPI table ends in a total. Auditors call the
check casting, and it is the fastest way to find that a row was dropped, a column was pasted
over, or a number was typed by hand after the sheet was built. Nobody runs it by machine,
because the machine first has to read a table without a table: find the sentence that calls
itself the total, find the sentences that list the components, and do the addition.

`FootRule` does the addition. The model locates, the contract decides.

## What the model does and what code does

The model answers two narrow questions about one numbered document:

1. which sentence states the total,
2. which sentences list the components being added.

It never sees a verdict, never adds, never subtracts. Everything after the reading is
contract code:

| step | code | what it does |
|---|---|---|
| 1 | `_units` | numbers the sentences; a document that cannot be numbered in full is refused, not trimmed |
| 2 | `_figures` | reads whole figures out of a sentence, keeps a leading minus sign, canonicalises `12,000` to `12000`, and reports whether it saw a decimal |
| 3 | `_is_year` | a four digit figure between 1900 and 2100 is a year, not an amount, and is skipped |
| 4 | `check` | the total sentence must hold exactly one figure; the components are added; the total is subtracted; a zero difference is `FOOTS` |

The value compared between validators is the contract's own print of what it located,
`OK:t=5|p=2+3+4`, never free text, so a re-worded or re-punctuated sentence cannot split a
vote.

## Verdicts

| verdict | meaning |
|---|---|
| `FOOTS` | the parts add up to the stated total |
| `OFF_FOOT` | they do not, and the exact signed difference is stored as `delta_of` |
| `NO_TOTAL` | the reading named no usable total sentence |
| `NO_PARTS` | no component figure was found to add |
| `UNUSABLE` | the reading could not be turned into sentence numbers, the total sentence was ambiguous, or a decimal had to be added |

`foots` is true only for `FOOTS`. It is false for every other verdict and for an unknown
case, so a consumer that reads one boolean cannot certify a table whose total it could not
read.

## What it refuses, on purpose

It adds whole figures only. A figure with a decimal point makes the case `UNUSABLE` instead
of being rounded into an almost right answer, because a chain that certifies a table with a
hidden rounding error is worse than a chain that says it could not read the table. A total
sentence holding two numbers is `UNUSABLE`, not a guess at which number was meant. A document
whose figures are all years is `NO_PARTS`.

## Deploy

```
contract file : contracts/foot_rule.py
class name    : FootRule
constructor   : site_label, 3 to 64 characters
```

## Write method

```
check(case_id: str, text: str) -> str
```

`case_id` is 2 to 32 characters of letters, digits, `-`, `_` or `.`, and is written once.
`text` is 20 to 4000 characters and 60 sentences at most. Each call returns the verdict and
stores the reading.

## Read methods

| method | returns |
|---|---|
| `foots(case_id)` | the single boolean a downstream contract should read |
| `verdict_of(case_id)` | one of the five verdicts, `""` for an unknown case |
| `total_of(case_id)` | sentence and figure the document calls its total, for example `s1:45000` |
| `parts_of(case_id)` | every component added, with its sentence, for example `s2:12000 s3:16000` |
| `sum_of(case_id)` | the addition the contract performed, as text so a negative sum survives |
| `delta_of(case_id)` | total minus sum; zero means it foots, negative means the parts overshoot |
| `counts_of(case_id)` | `"3,1000"`, components added and absolute difference |
| `part_count_of(case_id)` | how many component figures were added |
| `unit_count_of(case_id)` | how many sentences the document was numbered into |
| `unit_text(case_id, n)` | the exact sentence behind a number |
| `text_of(case_id)` | the document as stored |
| `case_count()` / `config()` / `site_name()` | deployment state |

## Honest limits

Component sentences must hold whole figures: a table written with decimals is `UNUSABLE`
rather than silently rounded. A minus sign before the figure is read as a negative, but an
amount written in brackets is not. The contract adds the figures the model located, so a row
in a sentence the model did not name is not added. Years are skipped by their four digit
range, so a genuine amount between 1900 and 2100 would be ignored.

## Why this is deterministic

Two validators can word their reading differently and still agree, because what crosses the
boundary is a canonical signal the contract builds itself. Disagreement is a reading that
names a different total sentence or a different set of component sentences. Both sides do the
same addition afterwards, so the verdict is a pure function of the agreed reading.

## Test

```
python -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python scripts/prepare_test_sdk.py
.venv/bin/pytest tests/direct -q
```

45 direct mode tests: the splitter, the figure reader, the year rule, the sign rule, all five
verdicts, a total in the middle of the document, a negative line, several figures in one
sentence, the validator accepting an agreeing reading and rejecting six kinds of disagreeing
one, every refusal path, and the views after a check. No network, no Studio, the GenVM runs in
memory.

## License

MIT
