# FootRule evidence

Everything below was read back from the deployed contract on GenLayer Studio, not copied
from a local run.

## Deployment

```
contract address : 0x0B6f371C5E7b953797583F715D188E51b1F113C6
owner            : 0x74b60694EfBBCF6B5F78240Ed61139282b4C17A9
class name       : FootRule
constructor arg  : site_label = ledger
deploy tx        : 0x98a75baa2a28655ea8d72a808a55372d37159a9f371b053a87a710a013cff9e7
status           : FINALIZED
```

The calldata decodes to `args -> ["ledger"]`. The contract code stored with the transaction
is 19289 bytes with CRLF line endings, which is the repository file 18789 bytes plus one
carriage return per line and minus the final newline. Content is the same code the direct
mode tests run against.

## State right after deployment

```
site_name()  -> ledger
config()     -> ledger|0 cases
case_count() -> 0
```

## Three checks, three different verdicts

Each check was a separate write transaction from the owner account, and each one is
FINALIZED.

| case | tx | verdict | `foots` | total | components | sum | delta | counts |
|---|---|---|---|---|---|---|---|---|
| `t1` | `0x9b7c02741db1f07b308614a355c7ef4d0dacbba3b28f6a48473d46079609fc8e` | `FOOTS` | `true` | `s1:45000` | `s2:12000\|s3:16000\|s4:17000` | `45000` | `0` | `3,0` |
| `t2` | `0x031538ab5316d5e1e4cc630f99cd5aee55bafb1bfb771c3d523b46cffbe5c3cd` | `OFF_FOOT` | `false` | `s1:45000` | `s2:12000\|s3:16000\|s4:16000` | `44000` | `1000` | `3,1000` |
| `t3` | `0xaf6683563163ca19b93185f2750898393beac7c5cadb0eddcf68025e7c9ea75e` | `NO_TOTAL` | `false` | `""` | `""` | `""` | `""` | `0,0` |

### What `t1` and `t2` differ by

The two documents are identical except for one component:

```
t1: The total for the year was 45,000. Product contributed 12,000.
    Services contributed 16,000. Support contributed 17,000.

t2: The total for the year was 45,000. Product contributed 12,000.
    Services contributed 16,000. Support contributed 16,000.
```

In `t1` the components add to the stated total and the contract says so. In `t2` one
component is a thousand short, and the contract names both the sum it performed and the exact
difference:

```
verdict_of(t2)  -> OFF_FOOT
sum_of(t2)      -> 44000
delta_of(t2)    -> 1000
counts_of(t2)   -> 3,1000
unit_text(t2,4) -> support contributed 16,000
```

The sentence read back from the contract is the audit trail: a reader does not have to trust
the verdict, they can fetch the exact line the finding points at.

### Why `t3` is not certified

The third document lists two components and never states a total:

```
t3: Product contributed 12,000. Services contributed 16,000.
    The board reviewed the numbers in March.
```

```
verdict_of(t3) -> NO_TOTAL
total_of(t3)   -> ""
delta_of(t3)   -> ""
foots(t3)      -> false
```

There is nothing to add the components against, so the contract refuses to certify instead of
inventing a total. This is the fail closed behaviour a consumer relies on.

### Deployment state after the three checks

```
case_count() -> 3
config()     -> ledger|3 cases
```

All three cases are stored separately: `foots` is true for `t1` and false for `t2` and `t3`,
the same view answering about three different documents from one deployment.

## How to reproduce

Reads, no transaction:

```
python scripts/read_state.py 0x0B6f371C5E7b953797583F715D188E51b1F113C6 verdict_of t2
python scripts/read_state.py 0x0B6f371C5E7b953797583F715D188E51b1F113C6 sum_of t2
python scripts/read_state.py 0x0B6f371C5E7b953797583F715D188E51b1F113C6 delta_of t2
python scripts/read_state.py 0x0B6f371C5E7b953797583F715D188E51b1F113C6 unit_text t2 4
python scripts/read_state.py 0x0B6f371C5E7b953797583F715D188E51b1F113C6 config
```

The contract is also readable in the explorer with no script, at
`https://explorer-studio.genlayer.com/address/0x0B6f371C5E7b953797583F715D188E51b1F113C6`.

Any of the three transactions can be verified independently at
`https://explorer-studio.genlayer.com/tx/<hash>`.

## Deterministic boundary

The model reading is not the compared value. Both leader and validators run the same prompt,
each builds its own canonical signal from what it located, `OK:t=1|p=s2+s3+s4`, and only that
string crosses the boundary. A validator that names a different total, a different set of
components, a sentence number that does not exist, or a reading that should be `UNUSABLE`
rejects. The addition that produces `FOOTS` and `OFF_FOOT` runs afterwards, in contract code,
on the agreed sentence numbers, so two validators with different wordings of the same finding
still produce the same verdict.

## Local checks on the same files

```
45 passed in 1.02s            pytest tests/direct -q
Lint passed (3 checks)        genvm-lint check contracts/foot_rule.py
No type errors found          genvm-lint typecheck contracts/foot_rule.py
Methods: 15 (14 view, 1 write)
```

Repository files at the time of the run: `contracts/foot_rule.py` 18789 bytes,
`tests/direct/test_foot_rule.py` 15739 bytes, both ASCII only.
