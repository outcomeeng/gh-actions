# Lists for the evidence Audits of #2132

> **State on 28 December at `f5fd31f`.** The gate is green there with 2903 tests, on
> this Mac and on a GitHub-hosted Linux runner:
> https://github.com/outcomeeng/gh-actions/actions/runs/52268817073 . Of 456 breaks 446
> are caught. The ten others stand below with their reasons; none shows a gap.
>
> `applies.py <breaks.py> <tree> <empty folder>` shows in a few seconds whether each
> break applies and leaves valid shell; it needs PyYAML.
>
> For the older faults, by order of the Maintainer: the surplus warning of `Compose
> claude_args` for `--allowed-tools-file` and for a flag named inside another
> argument, and the baseline allow list that no rule states. Also the notice of the
> caller comparison in `claude-code-review.yml` after a failed lookup: it says that the
> file is not on the default branch, or not at the head, where GitHub gave an error.

Both lists cover the old tests and steps of `spx/32-security.substrate` and
`spx/32-agent-invocation.substrate`, on `work/change-2132-old-faults-2` at
`f5fd31f`. The commits of `work/change-2132-old-faults` stand there on main `b873544`;
the commits named below up to `af5fd48` are those of `work/change-2132-old-faults`.
This branch holds the lists and the script behind the second one. It is no part of
the product and is not merged.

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

Real in the tests: `jq`, `bash` 3.2, `awk`, `sed`, `base64`. The same tests pass on
the Linux runner named above, with its versions of these programs.

## 2. Breaks

`breaks.py <tree> <empty folder> <python>` breaks one part of a rule at a time in
a copy of the tree, in every workflow that carries the text or in the one it names,
and runs the test of that rule. The whole run was made at `f5fd31f`: 454 breaks and 12
controls. Two more breaks of the caller comparison ran there after it. All controls
passed. 446 breaks were caught, 10 were not, none was left
unapplied. "NOT CAUGHT" beside `control` is the wanted result. The shell of every
break was checked with `bash -n`, so none is caught for a syntax error of the shell.
A test that cannot be set up does not count as a catch.

### Not caught

| Rule | Break | Why |
| --- | --- | --- |
| `trusted-bot-admission` | the login may be empty | No case can tell the two apart. The condition `-n "$PR_AUTHOR"` is a second guard. The loop goes over the unquoted list, and word splitting never yields an empty entry, so no entry equals an empty login. With and without the condition an empty login gives `authorized=false`, exit 0 and the same output. `test_missing_author_is_refused` shows that result. |
| `collaborator-permission-agreement` | any 404 counts as no permission | It does not break the rule. The rule gives `Not Found` (404) an `authorized=false` with exit 0, and a failure that is no 404 a non-zero exit. For a 404 of another wording, such as "... is not a user", it names no exit code. The step exits 1, the break exits 0 with `authorized=false`, and `test_unknown_login_is_never_authorized` holds for both. |
| the same | an empty actor, and an empty author, is asked for (two breaks) | It does not break the rule. GitHub answers with a 404, and the step ends with the notice, `authorized=false` and exit 0, as the rule asks. |
| the same | the exit code of another failure is lost | The rule asks for a non-zero exit and names no code. |
| the same | the error text of another failure is lost | The rule asks for no text. |
| `caller-workflow-validation-agreement` | the error output of one lookup is kept; a file missing on the default branch is not seen; one missing at the head is not seen (three breaks) | Each only changes which notice appears. The outputs and the exit code stay as the rule names them. |
| `additional-env-agreement` | no document passes | The break changes nothing. Without a document the second half of the condition, that the first one is an object, is false as well. |

### Copies of a step

No test compares the text of copied steps since `df1586c`; an Audit does. The seven
breaks that made one copy differ without another result are gone from `breaks.py`. In
their place 59 breaks each go into one workflow alone, for the permission checks, the
dependency check, the keys of `additional_env`, the error flag, the retired ids, the
trimming of the model and the trigger phrase. All are caught.

### The Maintainer's eight

| Break | Caught now by |
| --- | --- |
| an object or an array in `additional_env` is dropped | `test_exports_valid_keys_with_stringified_and_multiline_heredoc_records` |
| fixed delimiter in `Apply additional env`, `Compose claude_args`, `Resolve verification model` | `test_record-delimiters.compliance.l1.py`, which runs each of the five steps twice |
| any true-like value enables a plugin | `test_entry_is_enabled_by_true_alone` |
| a longer head repository gets the preview | `test_condition_that_only_resembles_a_preview_admits_none` |
| a skill SHA in capitals is refused | `test_verification_host_admits_every_full_commit_sha` |
| only seven characters of the heads are compared | `test_head_that_only_resembles_the_other_fails` |

### Both Nodes gone through again

First kind, a value that nearly equals the right one. `near_values.py` makes the
variants: the first half, the end or the beginning missing, longer or changed at
either end, capitals, small letters, a blank before or behind, a line feed behind.
Tried for: the command names, the permission, the head repository, the preview flag
and marker, both blobs, the skill SHA, the bot's login, entry, account type and head
repository, the permission carried over, the type and the subtype of a result, the
plugin switch, the retired ids, the tool flags, the agent names, the status, both
heads, and the type of the run context event. Left out are variants the input cannot
carry: a line feed behind an answer of `gh`, and blanks inside a list they separate.

Second kind, every type a JSON value can have. Tried for: the values and the top
level of `additional_env`, the values of `enabledPlugins` and that field itself, the
type, the subtype and the error flag of a result, the elements and the top level of
the record, the status, the seal and the verdict.

### Faults in the steps found on the way, repaired

17 of the new cases fail on the steps of `d185197`, for these five faults.

| Step | Fault | Commit |
| --- | --- | --- |
| both permission checks, caller comparison of the host | "Not Found" in any error counted as a 404, so a 502 that holds the words did not fail the job | `286915b` |
| caller comparison of the host | the status 2 stood for a missing file, and `gh` ends with 2 when a call is canceled | `286915b` |
| `Verify the agent run completed` | a subtype `success` with a line feed behind it passed | `d95d0ed` |
| `Gate check on sealed review verdict` | a status `approved` with a line feed behind it approved; the head named in the verdict lost its line feed | `ccf41e2` |
| `Resolve sealed review run` | the head lost a line feed behind it before it was compared | `ccf41e2` |

### The last repair

`Verify the agent run completed` compared `num_turns` with `-le`, and bash runs a
command written into the operand of such a comparison. In `e83f083` jq judges the
turns and the cost, and no value of the record reaches an arithmetic comparison of
the shell. The hint that a run was rejected before it began appears for a number of
at most 1 beside the number 0; a missing field counts as 0.

The first case for it could not fail. It named an unset variable, and `set -u` ends
the shell before it reads the index of one. The break "shell compares the turns"
showed that. `af5fd48` names a variable that is set.

### Settled before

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

All 2903 tests of the repository pass with `just check-verify` at `f5fd31f`, and
`spx validation all` passes there. Every test that reads
`GITHUB_OUTPUT` or `GITHUB_ENV` takes the bytes, through `read_file_commands`.

## 4. New cases against the old steps

Measured at `7b6409e` and not again since. With
the workflows of main at `527d549`, 101 of the 586 tests of then fail, among them
every group of cases written for a repair of a step. Cases that pass on the old
steps too are those that only close a gap in the evidence.

## 5. Seen and left alone

`Derive Claude plugins and marketplaces` read only the first line of `extra_plugins`
and `plugin_marketplaces`, and left a carriage return on an entry. Both are repaired,
in `6f65826` and `25f266c`.

- `Resolve skill plugin path` of the verification host writes the caller's
  `skill_path` on one line, so a line break in it can write another output of that
  step. No linked test of the two Nodes runs that step.
- `Verify the agent run completed` prints the subtype, the turns and the cost of a
  failed run as they stand in the record. A line break in one could start a line
  that GitHub reads as a workflow command. The agent action writes these fields.
- The marketplaces that `Derive Claude plugins and marketplaces` writes have no Test
  rule, so no case covers how it picks them.
- The delimiters of the changed files in the host and of the prompt in
  `claude-code-review.yml` stand in steps no linked test of the two Nodes runs.
- The permission steps exit 1 for an unknown login, and the host's caller
  comparison exits 1 for an unknown head commit. Both fail closed and stay.
