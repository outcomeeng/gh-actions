# Lists for the second Round of the evidence Audits of #2132

Both lists cover the old tests and steps of `spx/32-security.substrate` and
`spx/32-agent-invocation.substrate`, on `work/change-2132-old-faults` at
`d185197f1c7f9928295abe1c4c5907bbd6ade13f`. This branch holds the lists and the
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
| `spx verification run render` (`review_run.py`) | the journal of the run it knows, under the full command; else a text on stderr and exit 1 | the same. A run that was started and not finished is printed with exit 0, `"sealed": false`, no `terminalStatus`, and its head in the run context; the case `unsealed` holds that form, cut to the fields the step could read | seen, with the published `spx` 0.11.0 in a disposable repository and home |
| execution record (`execution_*.json`) | two records from real runs, the others derived from them | not read from a new run | their test says so |
| settings files (`consumer_settings_*.json`) | files this repository carried, and changes of them | the shape of `enabledPlugins` and `extraKnownMarketplaces` is the same in the file of `outcomeeng/spx` today, which names no plugin of `outcomeeng` | shape seen |
| `GITHUB_OUTPUT`, `GITHUB_ENV` (`github_commands.py`) | strict: a missing delimiter and a line of another form are refused; only a line feed ends a line | GitHub's own reader was not run against odd cases. The tests read the bytes, so a carriage return stays visible | known |
| job event values, such as `HEAD_REPO` and `PR_AUTHOR_TYPE` | set by the test | pull request 148 of this repository has the author `renovate[bot]` of type `Bot` and the head repository `outcomeeng/gh-actions`; 144 has an author of type `User`. Read from the REST API, not from a stored event | seen for these values |

Real in the tests: `jq`, `bash` 3.2, `awk`, `sed`, `base64`. The steps were not
run on bash 5 here; CI does that.

## 2. Breaks

`breaks.py <tree> <empty folder> <python>` breaks one part of a rule at a time in
a copy of the tree, in every workflow that carries the text, and runs the test of
that rule. 173 runs: 10 controls, 163 breaks. All 10 controls passed. 162 breaks
were caught, 1 was not caught, none was left unapplied. "NOT CAUGHT" beside
`control` is the wanted result.

### Not caught

| Rule | Break | Why no case can tell the two apart |
| --- | --- | --- |
| `trusted-bot-admission` | the login may be empty | The condition `-n "$PR_AUTHOR"` is a second guard. The loop goes over the unquoted list, and word splitting never yields an empty entry, so no entry equals an empty login. With and without the condition an empty login gives `authorized=false`, exit 0 and the same output. `test_missing_author_is_refused` shows that result. |

### Settled since the first run

| Rule | Break | Caught now by |
| --- | --- | --- |
| `execution-record-outcome-resolution` | the check for an absent file is gone | `test_absent_record_fails` asks for "wrote no execution record" |
| the same | the check for an unset path is gone | `test_unset_record_path_fails[unset]`, without the variable. An empty path is no file either, so the case with `""` alone cannot show it |
| the same | any top level is accepted | `object-around-a-good-result` |
| the same | a record without a result goes on | `test_record_without_a_result_is_named_as_such` |
| `review-verdict-check-gating` | missing heads go on | `test_missing_head_fails_closed_even_when_scope_matches_head`, with an empty reviewed head, an empty `HEAD_REF`, and both. Each half of the condition is also broken on its own |
| the same | a percent sign in the error is not escaped | the sanitizing test, with `%0A` in the run token |
| the same | a missing token goes on | `no-output` and `no-token` ask for "reported no review run token" |

Corrected in `breaks.py`, applied and caught: `preview=true` written as `false`,
at each of its two places on its own; more documents pass and the last document
counts, each in the step `Verify the agent run completed` alone. "shape error
unnamed" of `additional-env-agreement` is caught by the test of wrong shapes, which
asks for `::error::` now, and no longer by a failing case.

## 3. State of the tests

All 602 tests of both Nodes pass, and all 924 of the repository with
`just check-verify`. `spx validation all` passes; it has only the Markdown check to
run here. The case with the value `one\r\ntwo\r\n` failed because the test read the
file as text. Every test that reads `GITHUB_OUTPUT` or `GITHUB_ENV` takes the bytes
now, through `read_file_commands`.

## 4. New cases against the old steps

Measured at `7b6409e`, before the last two commits, which change tests alone. With
the workflows of main at `527d549`, 101 of the 586 tests of then fail, among them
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
