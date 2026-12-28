# Lists for the second Round of the evidence Audits of #2132

Both lists cover the old tests and steps of `spx/32-security.substrate` and
`spx/32-agent-invocation.substrate`, on `work/change-2132-old-faults` at
`7b6409efbe2e2870bb782d6474b00956aceea639`. This branch holds the lists and the
script behind the second one. It is no part of the product and is not merged.

## 1. Stand-ins

"Seen" means observed with `gh` 2.108.0, `jq` 1.8.2 and `spx` 0.11.0. "Known"
means taken from documentation or code without a run.

| Stand-in | Prints and returns | The real program | How known |
| --- | --- | --- | --- |
| `gh api`, success (`gh_stub.py`) | the bare value, exit 0 | the same; an absent field gives an empty line | seen |
| `gh api`, HTTP error (`http_error`) | the JSON body on stdout, `gh: <message> (HTTP <code>)` on stderr, exit 1 | the same, also under `--jq`; the body has a `documentation_url` too, which the stand-in leaves out | seen for 404 |
| `gh api`, unknown commit | 404 "No commit found for the ref ..." | the same | seen |
| `gh api`, unknown login | 404 "... is not a user" | the same | seen |
| `gh api`, no connection | nothing on stdout, exit 1 | exit 1; the text on stderr differs | seen |
| `gh api`, no sign-in | nothing on stdout, exit 4 | exit 4, "To get started with GitHub CLI, please run" | seen |
| `gh api`, 401, 403, 5xx | as HTTP error | not provoked; the form is taken from the 404 | known |
| `.content` of a file | base64 in lines of 60 characters and an empty line | the same | seen |
| permissions `maintain` and `triage` | as values of `.permission` | the field holds admin, write, read or none; the two cases never occur in it | known |
| `gh`, `jq` for the dependency check | exist and exit 0 | the step only looks for them | step read |
| `spx verification run render` (`review_run.py`) | the journal of the run it knows, under the full command; else a text on stderr and exit 1 | the same for a sealed and for an unknown run. How a run that is not sealed is rendered was not seen: it was asked for from another branch and not found | seen, except unsealed |
| execution record (`execution_*.json`) | two records from real runs, the others derived from them | not read from a new run | their test says so |
| settings files (`consumer_settings_*.json`) | files this repository carried, and changes of them | not compared with a consumer's file of today | their test says so |
| `GITHUB_OUTPUT`, `GITHUB_ENV` (`github_commands.py`) | strict: a missing delimiter and a line of another form are refused; only a line feed ends a line | GitHub's own reader was not run against odd cases | known |
| job event values, such as `HEAD_REPO` and `PR_AUTHOR_TYPE` | set by the test | not compared with a stored event | open |

Real in the tests: `jq`, `bash` 3.2, `awk`, `sed`, `base64`. The steps were not
run on bash 5 here; CI does that.

## 2. Breaks

`breaks.py <tree> <empty folder> <python>` breaks one part of a rule at a time in
a copy of the tree, in every workflow that carries the text, and runs the test of
that rule. 170 runs: 10 controls, 160 breaks. 149 breaks were caught, 8 were not
caught, 3 were not applied. "NOT CAUGHT" beside `control` is the wanted result.

### Not caught, each still to be settled

| Rule | Break | What is known |
| --- | --- | --- |
| `trusted-bot-admission` | the login may be empty | An entry of the list is never empty, so nothing can match an empty login. The condition is a second guard. No case can tell the two apart. |
| `execution-record-outcome-resolution` | the check for an absent file is gone | The next check rejects it with another message. A case that asks for the message "wrote no execution record" would notice. |
| the same | the check for an unset path is gone | As above. |
| the same | any top level is accepted | An object that holds a good result entry, such as `{"a": {"type": "result", "subtype": "success"}}`, needs a case. |
| the same | a record without a result goes on | A later check rejects it. A case that asks for the message "carries no result entry" would notice. |
| `review-verdict-check-gating` | an empty reviewed head goes on | The comparison after it rejects the run. A case that asks for the message "Cannot verify" would notice. An empty `HEAD_REF` beside an empty reviewed head has no case and would pass under this break. |
| the same | a percent sign in the error is not escaped | A value with `%0A` needs a case. |
| the same | a missing token goes on | The rendering then fails with another message. A case that asks for the message "reported no review run token" would notice. |

### Not applied, because the text stands at two places

- `caller-workflow-validation-agreement`: `preview=true` is written as `false`.
  Break each of the two places on its own.
- `execution-record-outcome-resolution`: more documents pass, and the last
  document counts. The same text stands in `Apply additional env` of the same
  file. The break has to name the step.

### Limit of the run

The control of `additional-env-agreement` fails, because one of its cases fails
without any break (section 3). Of its breaks, only "shape error unnamed" was
"caught" by that failing case and has to be run again. It needs a case that asks
for the error on a wrong shape.

## 3. The failing case

`test_value_is_exported_with_all_its_line_feeds` fails for the value
`one\r\ntwo\r\n` in all three workflows; 583 other tests of both Nodes pass. The
test reads the file with `read_text`, which turns `\r\n` into `\n`. That is a
fault of the test's reading and says nothing about the step. Read the bytes and
decode them. The other tests that read `GITHUB_OUTPUT` with `read_text` have the
same weakness and no such value.

## 4. New cases against the old steps

With the workflows of main at `527d549`, 101 of the 586 tests fail, among them
every group of cases written for a repair of a step. Cases that pass on the old
steps too are those that only close a gap in the evidence.

## 5. Seen and left alone

- `Derive Claude plugins and marketplaces` reads only the first line of
  `extra_plugins`. The input is documented as separated by spaces.
- `Resolve skill plugin path` of the verification host writes the caller's
  `skill_path` on one line, so a line break in it can write another output of that
  step. No linked test of the two Nodes runs that step.
- The head of a review journal loses line feeds at its end before it is compared.
- The permission steps exit 1 for an unknown login, and the host's caller
  comparison exits 1 for an unknown head commit. Both fail closed and stay.
