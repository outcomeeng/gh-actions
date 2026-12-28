"""Break every old step of both Nodes, one part of its rule at a time.

A break goes into every workflow that carries the text, so that the comparison
of the copies cannot be what notices it.
"""

import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

base, out, python = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
only = set(sys.argv[4:])
SEC, INV = "spx/32-security.substrate/tests/", "spx/32-agent-invocation.substrate/tests/"
T = {
    "deps": SEC + "test_runner-dependencies-agreement.compliance.l1.py",
    "perm": SEC + "test_collaborator-permission-agreement.compliance.l1.py",
    "caller": SEC + "test_caller-workflow-validation-agreement.compliance.l1.py",
    "bot": SEC + "test_trusted-bot-admission.compliance.l1.py",
    "outcome": INV + "test_outcome-resolution.compliance.l1.py",
    "plugin": INV + "test_plugin-derivation.compliance.l1.py",
    "env": INV + "test_additional-env-agreement.compliance.l1.py",
    "args": INV + "test_claude-args-composition-agreement.compliance.l1.py",
    "model": INV + "test_verification-model-default-resolution.compliance.l1.py",
    "gate": INV + "test_review-verdict-check-gating.compliance.l1.py",
    "delim": INV + "test_record-delimiters.compliance.l1.py",
}
REVIEW, HOST, CLAUDE = "claude-code-review.yml", "outcomeeng-verification.yml", "claude.yml"
ALLOWED = "admin|maintain|write)"
OUTCOME_STEP, ENV_STEP = "Verify the agent run completed", "Apply additional env"
# (rule, break, old, new[, one file or {"step": name} or {"place": n}])
# With a step the text is sought in that step alone; with a place the n-th
# occurrence in the file is broken.
B = [
    ("deps", "gh not checked", "for cmd in gh jq; do", "for cmd in jq; do"),
    ("deps", "jq not checked", "for cmd in gh jq; do", "for cmd in gh; do"),
    ("deps", "exit 0", "already provides them.\\n' >&2\n            exit 1", "already provides them.\\n' >&2\n            exit 0"),
    ("deps", "names on stdout", "\"${missing[*]}\" >&2", "\"${missing[*]}\""),
    ("deps", "names the first alone", '"${missing[*]}"', '"${missing[0]}"'),
    ("deps", "step renamed in one", "name: Validate runner dependencies", "name: Validate runner tools", CLAUDE),
    ("deps", "one copy differs", "for cmd in gh jq; do", "for cmd in jq gh; do", CLAUDE),
    ("perm", "read passes", ALLOWED, "read|" + ALLOWED),
    ("perm", "triage passes", ALLOWED, "triage|" + ALLOWED),
    ("perm", "none passes", ALLOWED, "none|" + ALLOWED),
    ("perm", "empty passes", ALLOWED, "''|" + ALLOWED),
    ("perm", "anything passes", ALLOWED, "*)"),
    ("perm", "admin refused", ALLOWED, "maintain|write)"),
    ("perm", "maintain refused", ALLOWED, "admin|write)"),
    ("perm", "write refused", ALLOWED, "admin|maintain)"),
    ("perm", "empty actor asked for", 'if [[ -z "$ACTOR" ]]; then', "if false; then"),
    ("perm", "empty author asked for", 'if [[ -z "$PR_AUTHOR" ]]; then', "if false; then"),
    ("perm", "404 fails", "if grep -q 'Not Found (HTTP 404)' \"$err\"; then\n              perm=", "if false; then\n              perm="),
    ("perm", "every error is none", "if grep -q 'Not Found (HTTP 404)' \"$err\"; then\n              perm=", "if true; then\n              perm="),
    ("perm", "error becomes admin", 'exit "$perm_status"', "perm=admin"),
    ("perm", "exit code lost", 'exit "$perm_status"', "exit 9"),
    ("perm", "error text lost", 'cat "$err" >&2\n              rm -f "$err"\n              exit "$perm_status"', 'rm -f "$err"\n              exit "$perm_status"'),
    ("perm", "no notice for an actor", "::notice::Actor", "Actor"),
    ("perm", "no notice for an author", "::notice::PR author", "PR author"),
    ("perm", "one copy differs", ALLOWED, "maintain|admin|write)", CLAUDE),
    ("perm", "one author copy differs", ALLOWED, "maintain|admin|write)", REVIEW),
    ("caller", "error output kept", '--jq \'.sha\' 2>/dev/null) || head_sha_blob=""\n', "--jq '.sha' 2>/dev/null || echo \"\")\n"),
    ("caller", "error output kept on both", None, None),
    ("caller", "prefix kept in the path", 'path="${WORKFLOW_REF#"$prefix"}"', 'path="$WORKFLOW_REF"'),
    ("caller", "ref kept in the path", 'path="${path%%@refs/*}"', ":"),
    ("caller", "path cut at the last @", 'path="${path%%@refs/*}"', 'path="${path%@*}"'),
    ("caller", "path cut at the first @", 'path="${path%%@refs/*}"', 'path="${path%%@*}"'),
    ("caller", "path cut at the last ref", 'path="${path%%@refs/*}"', 'path="${path%@refs/*}"'),
    ("caller", "different files match", 'if [[ "$head_sha_blob" != "$default_sha_blob" ]]; then', "if false; then"),
    ("caller", "missing on default not seen", 'if [[ -z "$default_sha_blob" ]]; then', "if false; then"),
    ("caller", "missing at head not seen", 'if [[ -z "$head_sha_blob" ]]; then', "if false; then"),
    ("caller", "fork previews", ' && "$HEAD_REPO" == "$BASE_REPO"', ""),
    ("caller", "preview without the flag", '"$ALLOW_BRANCH_PREVIEW" == "true" && ', ""),
    ("caller", "flag empty counts", '"$ALLOW_BRANCH_PREVIEW" == "true"', '"$ALLOW_BRANCH_PREVIEW" != "false"'),
    ("caller", "marker without the colon part", "grep -q '# BETA TESTER:'", "grep -q '# BETA'"),
    ("caller", "marker without the hash", "grep -q '# BETA TESTER:'", "grep -q 'BETA TESTER'"),
    ("caller", "marker in any case", "grep -q '# BETA TESTER:'", "grep -qi '# BETA TESTER:'"),
    ("caller", "marker not needed", "grep -q '# BETA TESTER:'", "grep -q ''"),
    ("caller", "skill ref unchecked", 'if [[ ! "$SKILL_REF" =~ ^[0-9a-fA-F]{40}$ && ', 'if [[ -z "$SKILL_REF" && '),
    ("caller", "skill ref too long", '"$SKILL_REF" =~ ^[0-9a-fA-F]{40}$', '"$SKILL_REF" =~ ^[0-9a-fA-F]{40}'),
    ("caller", "skill ref too short", '"$SKILL_REF" =~ ^[0-9a-fA-F]{40}$', '"$SKILL_REF" =~ ^[0-9a-fA-F]{39,40}$'),
    ("caller", "skill ref not hex", '"$SKILL_REF" =~ ^[0-9a-fA-F]{40}$', '"$SKILL_REF" =~ ^[0-9a-zA-Z]{40}$'),
    ("caller", "floating ref never admitted", '{40}$ && "$preview_allowed" != "true" ]]', "{40}$ ]]"),
    ("caller", "404 is an error", "if grep -q 'Not Found (HTTP 404)' \"$err\"; then\n              rm", "if false; then\n              rm"),
    ("caller", "every error is a 404", "if grep -q 'Not Found (HTTP 404)' \"$err\"; then\n              rm", "if true; then\n              rm"),
    ("caller", "error text lost", 'cat "$err" >&2\n            rm -f "$err"\n            return "$status"', 'rm -f "$err"\n            return "$status"'),
    ("caller", "preview of a new file not told", 'echo "preview=true"', 'echo "preview=false"', {"place": 0}),
    ("caller", "preview of a change not told", 'echo "preview=true"', 'echo "preview=false"', {"place": 1}),
    ("caller", "step renamed in one", "name: Compare caller workflow file to default branch", "name: Compare caller file", REVIEW),
    ("bot", "globbing on", "          set -f\n", ""),
    ("bot", "entry is a glob", '[[ "$entry" == "$PR_AUTHOR" ]]', '[[ "$PR_AUTHOR" == $entry ]]'),
    ("bot", "entry is a part", '[[ "$entry" == "$PR_AUTHOR" ]]', '[[ "$PR_AUTHOR" == *"$entry"* ]]'),
    ("bot", "login is a part", '[[ "$entry" == "$PR_AUTHOR" ]]', '[[ "$entry" == *"$PR_AUTHOR"* ]]'),
    ("bot", "any account type", ' && "$PR_AUTHOR_TYPE" == "Bot"', ""),
    ("bot", "any head repository", ' && "$HEAD_REPO" == "$REPO"', ""),
    ("bot", "head repository begins so", '"$HEAD_REPO" == "$REPO"', '"$HEAD_REPO" == "$REPO"*'),
    ("bot", "login may be empty", '-n "$PR_AUTHOR" && ', ""),
    ("bot", "permission odd counts", '"$PERMISSION_AUTHORIZED" == "true"', '"$PERMISSION_AUTHORIZED" != "false"'),
    ("bot", "permission not carried", '"$PERMISSION_AUTHORIZED" == "true"', '"$PERMISSION_AUTHORIZED" == "never"'),
    ("bot", "comma alone separates", "${TRUSTED_BOTS//[,[:space:]]/ }", "${TRUSTED_BOTS//,/ }"),
    ("bot", "blank alone separates", "${TRUSTED_BOTS//[,[:space:]]/ }", "${TRUSTED_BOTS}"),
    ("bot", "two lines", '          echo "authorized=$authorized" >> "$GITHUB_OUTPUT"', '          echo "authorized=false" >> "$GITHUB_OUTPUT"\n          echo "authorized=$authorized" >> "$GITHUB_OUTPUT"'),
    ("outcome", "absent file passes on", ' || ! -f "$EXECUTION_FILE"', ""),
    ("outcome", "unset path passes on", '-z "${EXECUTION_FILE:-}" || ', ""),
    ("outcome", "shape unchecked", "if ! jq -es 'length == 1 and", "if false && jq -es 'length == 1 and"),
    ("outcome", "any top level", 'type == "array" and all(.[]; type == "object")', 'all(.[]; type == "object")'),
    ("outcome", "more documents pass", "jq -es 'length == 1 and (.[0] |", "jq -es '(.[0] |", {"step": OUTCOME_STEP}),
    ("outcome", "last document counts", "jq -es 'length == 1 and (.[0] | type", "jq -e '(. | type", {"step": OUTCOME_STEP}),
    ("outcome", "only true is an error", 'has("is_error") and .is_error != false', ".is_error == true"),
    ("outcome", "null is no error", 'has("is_error") and .is_error != false', ".is_error // false | . != false"),
    ("outcome", "missing flag is an error", 'has("is_error") and .is_error != false', ".is_error != false"),
    ("outcome", "any element", ' and all(.[]; type == "object")', ""),
    ("outcome", "no result passes on", 'if [[ -z "$result" ]]; then', "if false; then"),
    ("outcome", "first result counts", "| last // empty", "| first // empty"),
    ("outcome", "error flag unread", '"$is_error" == "true" || ', ""),
    ("outcome", "subtype unread", ' || "$subtype" != "success"', ""),
    ("outcome", "error passes", "completed agent run.\" >&2\n            # One turn", "completed agent run.\" >&2\n            exit 0\n            # One turn"),
    ("outcome", "error without a message", 'echo "::error::The agent run reported an error', 'echo "The agent run reported an error'),
    ("outcome", "findings read", "          is_error=$(printf", "          if grep -q BLOCKING \"$EXECUTION_FILE\"; then exit 1; fi\n          is_error=$(printf"),
    ("outcome", "step renamed in one", "name: Verify the agent run completed", "name: Verify the run", CLAUDE),
    ("outcome", "one copy differs", 'echo "Agent run completed: ', 'echo "Agent run complete: ', CLAUDE),
    ("plugin", "spec-tree stays", '$0 == "spec-tree@outcomeeng" || ', ""),
    ("plugin", "product-tree stays", ' || $0 == "product-tree@outcomeeng"', ""),
    ("plugin", "product-graph missing", '              emit("product-graph@outcomeeng")\n', ""),
    ("plugin", "change-graph missing", '              emit("change-graph@outcomeeng")\n', ""),
    ("plugin", "listed twice", "if (!seen[p]++) print p", "print p"),
    ("plugin", "disabled installed", "| select(.value == true) | .key", "| .key"),
    ("plugin", "any marketplace", '$0 == "spec-tree@outcomeeng" || $0 == "product-tree@outcomeeng"', "/^(spec|product)-tree@/"),
    ("plugin", "part of a name", '$0 == "spec-tree@outcomeeng" || $0 == "product-tree@outcomeeng"', "/(spec|product)-tree@outcomeeng/"),
    ("plugin", "others dropped", "            { emit($0) }\n", ""),
    ("plugin", "extra dropped", '            plugins=$(printf \'%s\\n%s\' "$plugins" "$p")\n', ""),
    ("plugin", "only retired extras kept", '            plugins=$(printf \'%s\\n%s\' "$plugins" "$p")\n', '            [[ "$p" == *-tree@outcomeeng ]] || continue\n            plugins=$(printf \'%s\\n%s\' "$plugins" "$p")\n'),
    ("plugin", "extra replaces settings", 'plugins=$(printf \'%s\\n%s\' "$plugins" "$p")', 'plugins="$p"'),
    ("plugin", "switch ignored", 'if [[ "$USE_PROJECT_PLUGINS" == "true" ]]; then', "if true; then"),
    ("plugin", "step renamed in one", "name: Derive Claude plugins and marketplaces", "name: Derive plugins", CLAUDE),
    ("plugin", "one copy differs", 'echo "::group::Derived plugin install inputs"', 'echo "::group::Derived plugin inputs"', CLAUDE),
    ("env", "empty refused", '-z "$ADDITIONAL_ENV" || ', ""),
    ("env", "second document unseen", "jq -es 'length == 1 and (.[0] | type == \"object\")'", "jq -es '.[0] | type == \"object\"'"),
    ("env", "last document counts", "jq -es 'length == 1 and (.[0] | type == \"object\")'", "jq -e 'type == \"object\"'"),
    ("env", "any type", " and (.[0] | type == \"object\")", ""),
    ("env", "shape unchecked", "if ! echo \"$ADDITIONAL_ENV\" | jq -es", "if false && echo \"$ADDITIONAL_ENV\" | jq -es"),
    ("env", "keys unchecked", 'if [[ -n "$bad_key" ]]; then', "if false; then"),
    ("env", "key may end in a line feed", "*\\\\z", "*$"),
    ("env", "key may begin oddly", '"\\\\A[A-Za-z_]', '"[A-Za-z_]'),
    ("env", "key may begin with a digit", '"\\\\A[A-Za-z_][A-Za-z0-9_]*', '"\\\\A[A-Za-z0-9_]*'),
    ("env", "key error unnamed", 'echo "::error::additional_env key', 'echo "additional_env key'),
    ("env", "key error exits 2", 'is not a valid env var name"\n            exit 1', 'is not a valid env var name"\n            exit 2'),
    ("env", "end of a value lost", "'(.value | tostring) + \".\"'", "'.value | tostring'"),
    ("env", "dot stays", 'value="${value%.}"', ":"),
    ("env", "NUL in a value unseen", 'if [[ -n "$nul_key" ]]; then', "if false; then"),
    ("env", "NUL error unnamed", 'echo "::error::additional_env value of', 'echo "additional_env value of'),
    ("env", "shape error unnamed", 'echo "::error::additional_env is not', 'echo "additional_env is not'),
    ("env", "nothing exported", '} >> "$GITHUB_ENV"', "} > /dev/null"),
    ("env", "one line records", "printf '%s<<%s\\n' \"$key\" \"$delim\"", "printf '%s=' \"$key\""),
    ("env", "one copy differs", 'echo "No additional env to apply"', 'echo "No env to apply"', CLAUDE),
    ("args", "model not trimmed", 'MODEL=$(trim "$MODEL")', ":"),
    ("args", "arguments not trimmed", 'EXTRA_ARGS=$(trim "$EXTRA_ARGS")', ":"),
    ("args", "blank model named", 'if [[ -n "$MODEL" ]]; then\n            args=', "if true; then\n            args="),
    ("args", "no space between", "${args:+$args }$EXTRA_ARGS", "$args$EXTRA_ARGS"),
    ("args", "space before alone", "${args:+$args }$EXTRA_ARGS", "$args $EXTRA_ARGS"),
    ("args", "append list not trimmed", 'APPEND_ALLOW_LIST=$(trim "$APPEND_ALLOW_LIST")', ":"),
    ("args", "override list not trimmed", 'OVERRIDE_ALLOW_LIST=$(trim "$OVERRIDE_ALLOW_LIST")', ":"),
    ("args", "override appended", 'allowlist="$OVERRIDE_ALLOW_LIST"', 'allowlist="$BASELINE_ALLOW_LIST,$OVERRIDE_ALLOW_LIST"'),
    ("args", "append replaces", 'allowlist="$BASELINE_ALLOW_LIST,$APPEND_ALLOW_LIST"', 'allowlist="$APPEND_ALLOW_LIST"'),
    ("args", "no warning for both lists", "::warning::append_allow_list", "append_allow_list"),
    ("args", "no quotes", '\\"$allowlist\\"', "$allowlist"),
    ("args", "--allowed-tools not warned", '"$EXTRA_ARGS" == *--allowed-tools* || ', ""),
    ("args", "--allowedTools not warned", ' || "$EXTRA_ARGS" == *--allowedTools*', ""),
    ("args", "one copy differs", 'echo "::group::Composed claude_args"', 'echo "::group::Composed args"', CLAUDE),
    ("model", "claude default", 'resolved_model="sonnet"', 'resolved_model="haiku"'),
    ("model", "codex default", 'resolved_model="gpt-6.2-sol"', 'resolved_model="gpt-6.2"'),
    ("model", "front not trimmed", 'trimmed_model="${MODEL#"${MODEL%%[![:space:]]*}"}"', 'trimmed_model="$MODEL"'),
    ("model", "end not trimmed", 'trimmed_model="${trimmed_model%"${trimmed_model##*[![:space:]]}"}"', ":"),
    ("model", "override ignored", 'if [[ -n "$trimmed_model" ]]; then', "if false; then"),
    ("model", "one line output", "printf 'model<<%s\\n%s\\n%s\\n' \"$delim\" \"$resolved_model\" \"$delim\"", 'echo "model=$resolved_model"'),
    ("model", "unknown agent passes", "for verification model resolution.\" >&2\n            exit 1", "for verification model resolution.\" >&2\n            resolved_model=sonnet"),
    ("gate", "rejected alone fails", 'if [[ "$status" != "approved" ]]; then', 'if [[ "$status" == "rejected" ]]; then'),
    ("gate", "status unread", 'if [[ "$status" != "approved" ]]; then', "if false; then"),
    ("gate", "stale head passes", 'if [[ "$reviewed_head" != "$HEAD_REF" ]]; then', "if false; then"),
    ("gate", "missing head passes on", 'if [[ -z "$HEAD_REF" || -z "$reviewed_head" ]]; then', "if false; then"),
    ("gate", "empty pull-request head goes on", '-z "$HEAD_REF" || ', ""),
    ("gate", "empty reviewed head goes on", ' || -z "$reviewed_head" ]]', " ]]"),
    ("gate", "head taken from the scope", '          reviewed_head="$REVIEWED_HEAD"\n', '          reviewed_head="${REVIEWED_HEAD:-${SCOPE##*..}}"\n'),
    ("gate", "line breaks in the error", "s=\"${s//$'\\n'/%0A}\"", ":"),
    ("gate", "returns in the error", "s=\"${s//$'\\r'/%0D}\"", ":"),
    ("gate", "percent in the error", 's="${s//%/%25}"', ":"),
    ("gate", "verdict may be anything", "if ! jq -e 'type == \"object\"' <<< \"$VERDICT\" >/dev/null 2>&1; then", "if false; then"),
    ("gate", "unsealed run resolved", "if ! jq -e '.sealed == true' \"$journal\" >/dev/null; then", "if false; then"),
    ("gate", "first token taken", '"$output" | tail -n 1', '"$output" | head -n 1'),
    ("gate", "no token passes on", 'if [[ -z "$token" ]]; then\n            echo "::error::The agent', 'if false; then\n            echo "::error::The agent'),
    ("gate", "other scope rendered", '--scope "$scope" \\\n            --run "$token"', '--scope "$HEAD_REF..$BASE_REF" \\\n            --run "$token"'),
    ("gate", "resolving fails a rejected run", "          reviewed_head=$(jq -r '([.events", "          jq -e '.terminalStatus == \"approved\"' \"$journal\" >/dev/null || exit 1\n          reviewed_head=$(jq -r '([.events"),
    ("gate", "head of the context unread", '([.events[]? | select(.type == "sh.spx.verify.run-context") | .data.headCommit // empty] | first) // ', ""),
    ("gate", "head on one line", "printf 'reviewed_head<<%s\\n%s\\n%s\\n' \"$delim\" \"$reviewed_head\" \"$delim\"", 'echo "reviewed_head=$reviewed_head"'),
    ("gate", "another type rendered", "--verification-type review \\", "--verification-type audit \\"),
    ("gate", "another scope type rendered", "--scope-type changeset \\", "--scope-type file \\"),
    ("gate", "scope not emitted", '            echo "scope=$scope"\n', ""),
    ("gate", "verdict not emitted", '            echo "verdict=$verdict"\n', ""),
    # The reason named for a run that did no work.
    ("outcome", "shell compares the turns", "            if printf '%s' \"$result\" | jq -e '(.num_turns", "            turns=$(printf '%s' \"$result\" | jq -r '.num_turns // 0')\n            if [[ \"$turns\" -le 1 ]] && printf '%s' \"$result\" | jq -e '(.num_turns"),
    ("outcome", "shell compares the cost", "            if printf '%s' \"$result\" | jq -e '(.num_turns", "            cost=$(printf '%s' \"$result\" | jq -r '.total_cost_usd // 0')\n            if [[ \"$cost\" -eq 0 ]] && printf '%s' \"$result\" | jq -e '(.num_turns"),
    ("outcome", "turns of another type", '($turns | type) == "number" and ', ""),
    ("outcome", "turns as a text", '(.num_turns // 0) as $turns', '(.num_turns // 0 | tonumber? // .) as $turns'),
    ("outcome", "two turns", "$turns <= 1", "$turns <= 2"),
    ("outcome", "no turn alone", "$turns <= 1", "$turns < 1"),
    ("outcome", "one turn alone", "$turns <= 1", "$turns == 1"),
    ("outcome", "turns unread", "$turns <= 1 and ", ""),
    ("outcome", "missing turns count as many", "(.num_turns // 0) as $turns", "(.num_turns // 9) as $turns"),
    ("outcome", "cost unread", " and (.total_cost_usd // 0) == 0", ""),
    ("outcome", "small cost passes", "(.total_cost_usd // 0) == 0", "(.total_cost_usd // 0) < 1"),
    ("outcome", "cost as a text", "(.total_cost_usd // 0) == 0", "(.total_cost_usd // 0 | tostring) == \"0\""),
    ("outcome", "missing cost counts as some", "(.total_cost_usd // 0) == 0", "(.total_cost_usd // 1) == 0"),
    ("outcome", "reason never named", 'echo "::error::The run was rejected before it began', 'echo "::error::The run was refused'),
    # The Maintainer's eight.
    ("env", "object or array dropped", "'(.value | tostring) + \".\"'", "'(.value | if type == \"object\" or type == \"array\" then \"\" else tostring end) + \".\"'"),
    ("delim", "fixed delimiter ENV", 'delim="ENV_${RANDOM}${RANDOM}${RANDOM}"', 'delim="ENV_END"'),
    ("delim", "fixed delimiter ARGS", 'delim="ARGS_${RANDOM}${RANDOM}${RANDOM}"', 'delim="ARGS_END"'),
    ("delim", "fixed delimiter MODEL", 'delim="MODEL_${RANDOM}${RANDOM}${RANDOM}"', 'delim="MODEL_END"'),
    ("plugin", "any true-like value enables", "select(.value == true)", "select(.value)"),
    ("caller", "longer head repository", '"$HEAD_REPO" == "$BASE_REPO"', '"$HEAD_REPO" == "$BASE_REPO"*'),
    ("caller", "capitals in the skill SHA refused", '"$SKILL_REF" =~ ^[0-9a-fA-F]{40}$', '"$SKILL_REF" =~ ^[0-9a-f]{40}$'),
    ("gate", "heads compared by their beginning", '"$reviewed_head" != "$HEAD_REF"', '"${reviewed_head:0:7}" != "${HEAD_REF:0:7}"'),
    # The other delimiters.
    ("delim", "fixed delimiter MULTILINE", 'delim="MULTILINE_${RANDOM}${RANDOM}${RANDOM}"', 'delim="MULTILINE_END"'),
    ("delim", "fixed delimiter HEAD", 'delim="HEAD_${RANDOM}${RANDOM}${RANDOM}"', 'delim="HEAD_END"'),
    # Values that nearly equal the right one.
    ("deps", "similar command counts", 'if ! command -v "$cmd" >/dev/null 2>&1; then', 'if [[ -z "$(compgen -c "$cmd")" ]]; then'),
    ("perm", "permission begins so", ALLOWED, "admin*|maintain*|write*)"),
    ("perm", "permission ends so", ALLOWED, "*admin|*maintain|*write)"),
    ("perm", "permission in any case", 'case "$perm" in', "shopt -s nocasematch\n          case \"$perm\" in"),
    ("perm", "any Not Found is a 404", "'Not Found (HTTP 404)' \"$err\"; then\n              perm=", "'Not Found' \"$err\"; then\n              perm="),
    ("perm", "any 404 is no permission", "'Not Found (HTTP 404)' \"$err\"; then\n              perm=", "'HTTP 404' \"$err\"; then\n              perm="),
    ("caller", "any Not Found is a 404", "'Not Found (HTTP 404)' \"$err\"; then\n              rm", "'Not Found' \"$err\"; then\n              rm"),
    ("caller", "status of a canceled call", "return 44", "return 2"),
    ("caller", "canceled call is no file", 'if [[ "$head_sha_blob_status" == "44" ]]', 'if [[ "$head_sha_blob_status" == "44" || "$head_sha_blob_status" == "2" ]]'),
    ("caller", "blobs compared by their beginning", '"$head_sha_blob" != "$default_sha_blob"', '"${head_sha_blob:0:7}" != "${default_sha_blob:0:7}"'),
    ("caller", "blobs compared by their end", '"$head_sha_blob" != "$default_sha_blob"', '"${head_sha_blob: -7}" != "${default_sha_blob: -7}"'),
    ("caller", "head blob may be longer", '"$head_sha_blob" != "$default_sha_blob"', '"$head_sha_blob" != "$default_sha_blob"*'),
    ("caller", "default blob may be longer", '"$head_sha_blob" != "$default_sha_blob"', '"$default_sha_blob" != "$head_sha_blob"*'),
    ("caller", "letter case ignored", "          default_branch=$(gh api", "          shopt -s nocasematch\n          default_branch=$(gh api"),
    ("caller", "head repository ends so", '"$HEAD_REPO" == "$BASE_REPO"', '"$HEAD_REPO" == *"$BASE_REPO"'),
    ("caller", "head repository may be shorter", '"$HEAD_REPO" == "$BASE_REPO"', '"$BASE_REPO" == "$HEAD_REPO"*'),
    ("caller", "head repository in any case", '"$HEAD_REPO" == "$BASE_REPO"', '"$(tr A-Z a-z <<< "$HEAD_REPO")" == "$BASE_REPO"'),
    ("caller", "flag in any case", '"$ALLOW_BRANCH_PREVIEW" == "true"', '"$(tr A-Z a-z <<< "$ALLOW_BRANCH_PREVIEW")" == "true"'),
    ("caller", "marker with another sign for the blank", "grep -q '# BETA TESTER:'", "grep -q '# BETA.TESTER:'"),
    ("caller", "flag begins so", '"$ALLOW_BRANCH_PREVIEW" == "true"', '"$ALLOW_BRANCH_PREVIEW" == "true"*'),
    ("caller", "flag ends so", '"$ALLOW_BRANCH_PREVIEW" == "true"', '"$ALLOW_BRANCH_PREVIEW" == *"true"'),
    ("caller", "marker without its colon", "grep -q '# BETA TESTER:'", "grep -q '# BETA TESTER'"),
    ("caller", "marker without its blank", "grep -q '# BETA TESTER:'", "grep -Eq '# ?BETA TESTER:'"),
    ("caller", "skill SHA holds it", '"$SKILL_REF" =~ ^[0-9a-fA-F]{40}$', '"$SKILL_REF" =~ [0-9a-fA-F]{40}$'),
    ("caller", "skill SHA of 64 digits", '"$SKILL_REF" =~ ^[0-9a-fA-F]{40}$', '"$SKILL_REF" =~ ^[0-9a-fA-F]{40}([0-9a-fA-F]{24})?$'),
    ("caller", "skill SHA on a line of several", 'if [[ ! "$SKILL_REF" =~ ^[0-9a-fA-F]{40}$ && ', "if ! grep -Eq '^[0-9a-fA-F]{40}$' <<< \"$SKILL_REF\" && [[ "),
    ("caller", "small letters in the skill SHA refused", '"$SKILL_REF" =~ ^[0-9a-fA-F]{40}$', '"$SKILL_REF" =~ ^[0-9A-F]{40}$'),
    ("caller", "path cut at the last repository", 'path="${WORKFLOW_REF#"$prefix"}"', 'path="${WORKFLOW_REF##*"$prefix"}"'),
    ("caller", "path cut before the slash", 'path="${path%%@refs/*}"', 'path="${path%%@refs*}"'),
    ("bot", "entry begins with the login", '[[ "$entry" == "$PR_AUTHOR" ]]', '[[ "$entry" == "$PR_AUTHOR"* ]]'),
    ("bot", "login begins with the entry", '[[ "$entry" == "$PR_AUTHOR" ]]', '[[ "$PR_AUTHOR" == "$entry"* ]]'),
    ("bot", "login ends with the entry", '[[ "$entry" == "$PR_AUTHOR" ]]', '[[ "$PR_AUTHOR" == *"$entry" ]]'),
    ("bot", "login alone in any case", '              if [[ "$entry" == "$PR_AUTHOR" ]]', '              shopt -s nocasematch\n              if [[ "$entry" == "$PR_AUTHOR" ]]'),
    ("bot", "account type begins so", '"$PR_AUTHOR_TYPE" == "Bot"', '"$PR_AUTHOR_TYPE" == "Bot"*'),
    ("bot", "account type ends so", '"$PR_AUTHOR_TYPE" == "Bot"', '"$PR_AUTHOR_TYPE" == *"ot"'),
    ("bot", "account type in any case", '"$PR_AUTHOR_TYPE" == "Bot"', '"$PR_AUTHOR_TYPE" == [Bb][Oo][Tt]'),
    ("bot", "head repository ends so", '"$HEAD_REPO" == "$REPO"', '"$HEAD_REPO" == *"$REPO"'),
    ("bot", "head repository may be shorter", '"$HEAD_REPO" == "$REPO"', '"$REPO" == "$HEAD_REPO"*'),
    ("bot", "permission begins so", '"$PERMISSION_AUTHORIZED" == "true"', '"$PERMISSION_AUTHORIZED" == "true"*'),
    ("bot", "permission ends so", '"$PERMISSION_AUTHORIZED" == "true"', '"$PERMISSION_AUTHORIZED" == *"true"'),
    ("bot", "semicolon separates too", "${TRUSTED_BOTS//[,[:space:]]/ }", "${TRUSTED_BOTS//[;,[:space:]]/ }"),
    ("outcome", "subtype begins so", '"$subtype" != "success"', '"$subtype" != "success"*'),
    ("outcome", "subtype ends so", '"$subtype" != "success"', '"$subtype" != *"success"'),
    ("outcome", "subtype in any case", '          if [[ "$is_error" == "true"', '          shopt -s nocasematch\n          if [[ "$is_error" == "true"'),
    ("outcome", "line feed after the subtype lost", 'subtype="${subtype%.}"', "subtype=$(printf '%s' \"${subtype%.}\")"),
    ("outcome", "missing subtype passes", "'.subtype // \"\" | tostring", "'.subtype // \"success\" | tostring"),
    ("outcome", "subtype in an array passes", "'.subtype // \"\" | tostring", "'.subtype // \"\" | if type == \"array\" then .[0] else . end | tostring"),
    ("outcome", "result type begins so", '.type == "result"', '(.type | tostring | startswith("result"))'),
    ("outcome", "result type ends so", '.type == "result"', '(.type | tostring | endswith("result"))'),
    ("outcome", "result type in any case", '.type == "result"', '(.type | tostring | ascii_downcase) == "result"'),
    ("outcome", "result type in an array", '.type == "result"', '(.type == "result" or .type == ["result"])'),
    ("outcome", "null among the messages", 'all(.[]; type == "object")', 'all(.[]; type == "object" or type == "null")'),
    ("outcome", "array among the messages", 'all(.[]; type == "object")', 'all(.[]; type == "object" or type == "array")'),
    ("plugin", "text true enables", "select(.value == true)", 'select(.value == true or .value == "true")'),
    ("plugin", "1 enables", "select(.value == true)", "select(.value == true or .value == 1)"),
    ("plugin", "switch begins so", '"$USE_PROJECT_PLUGINS" == "true"', '"$USE_PROJECT_PLUGINS" == "true"*'),
    ("plugin", "switch ends so", '"$USE_PROJECT_PLUGINS" == "true"', '"$USE_PROJECT_PLUGINS" == *"true"'),
    ("plugin", "switch in any case", 'if [[ "$USE_PROJECT_PLUGINS" == "true" ]]; then', 'if [[ "$USE_PROJECT_PLUGINS" == [Tt][Rr][Uu][Ee] ]]; then'),
    ("plugin", "retired id in any case", '$0 == "spec-tree@outcomeeng"', 'tolower($0) == "spec-tree@outcomeeng"'),
    ("plugin", "retired id begins so", '$0 == "product-tree@outcomeeng"', 'index($0, "product-tree@outcomeeng") == 1'),
    ("env", "small letters refused in a key", "\\\\A[A-Za-z_][A-Za-z0-9_]*", "\\\\A[A-Z_][A-Z0-9_]*"),
    ("env", "key of one letter refused", "[A-Za-z0-9_]*\\\\z", "[A-Za-z0-9_]+\\\\z"),
    ("env", "every dot at the end lost", 'value="${value%.}"', 'value="${value%%.*}"'),
    ("env", "other control characters refused", "any(. == 0)", "any(. < 9)"),
    ("args", "warned about a similar flag", "*--allowed-tools*", "*allowed-tools*"),
    ("args", "warned about the other similar flag", "*--allowedTools*", "*allowedTools*"),
    ("args", "blanks alone trimmed", "trim() { local s=${1#\"${1%%[![:space:]]*}\"}; printf '%s' \"${s%\"${s##*[![:space:]]}\"}\"; }", "trim() { local s=${1#\"${1%%[!$' \\t\\n']*}\"}; printf '%s' \"${s%\"${s##*[!$' \\t\\n']}\"}\"; }"),
    ("model", "blanks alone trimmed", "[![:space:]]*}\"}\"", "[!$' \\t\\n']*}\"}\""),
    ("model", "claude agent begins so", '"$AGENT" == "claude-code"', '"$AGENT" == "claude-code"*', {"step": "Resolve verification model"}),
    ("model", "claude agent ends so", '"$AGENT" == "claude-code"', '"$AGENT" == *"code"', {"step": "Resolve verification model"}),
    ("model", "codex agent begins so", '"$AGENT" == "codex"', '"$AGENT" == "codex"*', {"step": "Resolve verification model"}),
    ("model", "agent in any case", '          if [[ -n "$trimmed_model" ]]; then', '          shopt -s nocasematch\n          if [[ -n "$trimmed_model" ]]; then'),
    ("gate", "head of the pull request may be longer", '"$reviewed_head" != "$HEAD_REF"', '"$HEAD_REF" != "$reviewed_head"*'),
    ("gate", "heads in any case", '          if [[ "$reviewed_head" != "$HEAD_REF" ]]', '          if [[ "$(tr A-Z a-z <<< "$reviewed_head")" != "$(tr A-Z a-z <<< "$HEAD_REF")" ]]'),
    ("gate", "line feed after a journal head lost", '          reviewed_head="${reviewed_head%.}"\n\n', "          reviewed_head=$(printf '%s' \"${reviewed_head%.}\")\n\n"),
    ("gate", "line feed after a verdict head lost", '            reviewed_head="${reviewed_head%.}"\n          fi', "            reviewed_head=$(printf '%s' \"${reviewed_head%.}\")\n          fi"),
    ("gate", "line feed after the status lost", 'status="${status%.}"', "status=$(printf '%s' \"${status%.}\")"),
    ("gate", "status begins so", '"$status" != "approved"', '"$status" != "approved"*'),
    ("gate", "status ends so", '"$status" != "approved"', '"$status" != *"approved"'),
    ("gate", "status in any case", '          if [[ "$status" != "approved" ]]', '          shopt -s nocasematch\n          if [[ "$status" != "approved" ]]'),
    ("gate", "status true approves", ".terminalStatus // \"\" | tostring", ".terminalStatus // \"\" | if . == true then \"approved\" else tostring end"),
    ("gate", "status in an array approves", ".terminalStatus // \"\" | tostring", ".terminalStatus // \"\" | if type == \"array\" then .[0] else . end | tostring"),
    ("gate", "verdict may be an array", "'type == \"object\"' <<< \"$VERDICT\"", "'type == \"object\" or type == \"array\"' <<< \"$VERDICT\""),
    ("gate", "seal may be a text", "'.sealed == true'", "'.sealed == true or .sealed == \"true\"'"),
    ("gate", "seal may be any value", "'.sealed == true'", "'.sealed'"),
    ("gate", "event type begins so", '.type == "sh.spx.verify.run-context"', '(.type | startswith("sh.spx.verify.run-context"))'),
    ("gate", "event type ends so", '.type == "sh.spx.verify.run-context"', '(.type | endswith("run-context"))'),
    ("gate", "event type in any case", '.type == "sh.spx.verify.run-context"', '(.type | ascii_downcase) == "sh.spx.verify.run-context"'),
    ("gate", "head of the journal itself unread", ' // .headCommit // "" | tostring + "."\' "$journal"', ' // "" | tostring + "."\' "$journal"'),
    ("gate", "head of the verdict unread", "'.headCommit // \"\" | tostring + \".\"' <<< \"$VERDICT\"", "'\"\" | tostring + \".\"' <<< \"$VERDICT\""),
    # Patterns by place and sign, and conditions together: the second Round.
    ("env", "dot in a key", "[A-Za-z0-9_]*\\\\z", "[A-Za-z0-9_.]*\\\\z"),
    ("env", "slash in a key", "[A-Za-z0-9_]*\\\\z", "[A-Za-z0-9_/]*\\\\z"),
    ("env", "signs between the letters in a key", "[A-Za-z0-9_]*\\\\z", "[A-z0-9_]*\\\\z"),
    ("env", "signs between the letters begin a key", "\\\\A[A-Za-z_]", "\\\\A[A-z]"),
    ("env", "letter behind a digit refused", "[A-Za-z0-9_]*\\\\z", "[A-Za-z_]*[0-9]*\\\\z"),
    ("env", "underscore behind a digit refused", "[A-Za-z0-9_]*\\\\z", "[A-Za-z_]*[A-Za-z0-9]*\\\\z"),
    ("env", "last letter of the range refused", "\\\\A[A-Za-z_]", "\\\\A[A-Ya-z_]"),
    ("env", "last bad key alone judged", "first(keys_unsorted[] | select(test(", "first(keys_unsorted[-1:][] | select(test("),
    ("env", "first bad key alone judged", "first(keys_unsorted[] | select(test(", "first(keys_unsorted[:1][] | select(test("),
    ("env", "last value alone judged for a NUL", "first(to_entries[] | select(.value", "first(to_entries[-1:][] | select(.value"),
    ("env", "first value alone judged for a NUL", "first(to_entries[] | select(.value", "first(to_entries[:1][] | select(.value"),
    ("env", "value expanded by the shell", 'value="${value%.}"', 'value="${value%.}"; value=$(eval "printf %s \\"$value\\"")'),
    ("args", "one spelling only at the start", "== *--allowedTools*", "== --allowedTools*"),
    ("args", "the other spelling only at the start", "== *--allowed-tools*", "== --allowed-tools*"),
    ("args", "one spelling never at the start", "== *--allowedTools*", "== *?--allowedTools*"),
    ("args", "the other spelling never at the start", "== *--allowed-tools*", "== *?--allowed-tools*"),
    ("args", "one spelling only before a blank", "== *--allowedTools*", '== *"--allowedTools "*'),
    ("args", "the other spelling only before a blank", "== *--allowed-tools*", '== *"--allowed-tools "*'),
    ("args", "one spelling only behind a blank", "== *--allowedTools*", '== *" --allowedTools"*'),
    ("args", "no warning about a flag beside an override", 'if [[ "$EXTRA_ARGS" == *--allowed-tools*', 'if [[ -n "$OVERRIDE_ALLOW_LIST" ]]; then :; elif [[ "$EXTRA_ARGS" == *--allowed-tools*'),
    ("args", "model lost beside an override", 'if [[ -n "$MODEL" ]]; then\n            args="$args --model', 'if [[ -n "$MODEL" && -z "$OVERRIDE_ALLOW_LIST" ]]; then\n            args="$args --model'),
    ("args", "arguments lost beside an append", 'args="$args $EXTRA_ARGS"', 'if [[ -z "$APPEND_ALLOW_LIST" ]]; then args="$args $EXTRA_ARGS"; fi'),
    ("caller", "floating ref needs a differing file", '{40}$ && "$preview_allowed" != "true" ]]', '{40}$ && ( "$preview_allowed" != "true" || "$head_sha_blob" == "$default_sha_blob" ) ]]'),
    ("caller", "floating ref needs a missing file", '{40}$ && "$preview_allowed" != "true" ]]', '{40}$ && ( "$preview_allowed" != "true" || -n "$default_sha_blob" ) ]]'),
    ("caller", "floating ref admitted for equal files", '{40}$ && "$preview_allowed" != "true" ]]', '{40}$ && "$preview_allowed" != "true" && "$head_sha_blob" != "$default_sha_blob" ]]'),
    ("caller", "preview needs a floating ref", "              preview_allowed=true\n", '              if [[ ! "$SKILL_REF" =~ ^[0-9a-fA-F]{40}$ ]]; then preview_allowed=true; fi\n'),
    ("caller", "flag or repository", '== "true" && "$HEAD_REPO"', '== "true" || "$HEAD_REPO"'),
    ("caller", "marker only at the start of a line", "grep -q '# BETA TESTER:'", "grep -q '^# BETA TESTER:'"),
    ("caller", "marker only before a blank", "grep -q '# BETA TESTER:'", "grep -q '# BETA TESTER: '"),
    ("caller", "marker only on the first line", "base64 --decode);", "base64 --decode | head -n 1);"),
    ("caller", "two missing files match", '          if [[ -z "$default_sha_blob" ]]; then', '          if [[ -z "$head_sha_blob$default_sha_blob" ]]; then echo "matches=true" >> "$GITHUB_OUTPUT"; exit 0; fi\n          if [[ -z "$default_sha_blob" ]]; then'),
    ("caller", "marker only on a whole line", "grep -q '# BETA TESTER:'", "grep -q '# BETA TESTER:.*[a-z]$'"),
    ("caller", "signs beside the digits in the skill SHA", '"$SKILL_REF" =~ ^[0-9a-fA-F]{40}$', '"$SKILL_REF" =~ ^[0-:a-fA-F]{40}$'),
    ("caller", "letter beside the range in the skill SHA", '"$SKILL_REF" =~ ^[0-9a-fA-F]{40}$', '"$SKILL_REF" =~ ^[0-9a-gA-F]{40}$'),
    ("caller", "capital beside the range in the skill SHA", '"$SKILL_REF" =~ ^[0-9a-fA-F]{40}$', '"$SKILL_REF" =~ ^[0-9a-fA-G]{40}$'),
    ("caller", "first sign of the skill SHA is free", '"$SKILL_REF" =~ ^[0-9a-fA-F]{40}$', '"$SKILL_REF" =~ ^.[0-9a-fA-F]{39}$'),
    ("caller", "last sign of the skill SHA is free", '"$SKILL_REF" =~ ^[0-9a-fA-F]{40}$', '"$SKILL_REF" =~ ^[0-9a-fA-F]{39}.$'),
    ("caller", "other status with these words", "'Not Found (HTTP 404)' \"$err\"; then\n              rm", "'Not Found (HTTP 4' \"$err\"; then\n              rm"),
    ("perm", "other status with these words", "'Not Found (HTTP 404)' \"$err\"; then\n              perm=", "'Not Found (HTTP 4' \"$err\"; then\n              perm="),
    ("perm", "404 only on the first line", "if grep -q 'Not Found (HTTP 404)' \"$err\"; then\n              perm=", "if head -n 1 \"$err\" | grep -q 'Not Found (HTTP 404)'; then\n              perm="),
    ("perm", "404 only as the whole text", "if grep -q 'Not Found (HTTP 404)' \"$err\"; then\n              perm=", "if [[ \"$(cat \"$err\")\" == 'gh: Not Found (HTTP 404)' ]]; then\n              perm="),
    ("perm", "permission beside a 404 counts", '              perm="none"\n', "              :\n"),
    ("perm", "permission beside an error counts", 'if [[ "$perm_status" != "0" ]]; then', 'if [[ "$perm_status" != "0" && "$perm" != "admin" ]]; then'),
    ("bot", "carriage return parts no entries", "${TRUSTED_BOTS//[,[:space:]]/ }", "${TRUSTED_BOTS//[,$' \\t\\n\\v\\f']/ }"),
    ("bot", "vertical tab parts no entries", "${TRUSTED_BOTS//[,[:space:]]/ }", "${TRUSTED_BOTS//[,$' \\t\\n\\r\\f']/ }"),
    ("bot", "form feed parts no entries", "${TRUSTED_BOTS//[,[:space:]]/ }", "${TRUSTED_BOTS//[,$' \\t\\n\\r\\v']/ }"),
    ("bot", "every sign parts the entries", "${TRUSTED_BOTS//[,[:space:]]/ }", "${TRUSTED_BOTS//[^][a-z-]/ }"),
    ("bot", "first entry alone", "              if [[ \"$entry\" == \"$PR_AUTHOR\" ]]; then", "              [[ \"$TRUSTED_BOTS\" == \"$entry\"* ]] || continue\n              if [[ \"$entry\" == \"$PR_AUTHOR\" ]]; then"),
    ("bot", "last entry alone", "                authorized=true\n                break\n              fi\n", "                authorized=true\n              else\n                authorized=false\n              fi\n"),
    ("bot", "permission needs the same repository", 'if [[ "$PERMISSION_AUTHORIZED" == "true" ]]; then', 'if [[ "$PERMISSION_AUTHORIZED" == "true" && "$HEAD_REPO" == "$REPO" ]]; then'),
    ("bot", "bot or same repository", '== "Bot" && "$HEAD_REPO" == "$REPO"', '== "Bot" || "$HEAD_REPO" == "$REPO"'),
    ("outcome", "last message instead of last result", 'map(select(.type == "result")) | last // empty', '.[-1] | select(.type == "result")'),
    ("outcome", "any good result counts", "| last // empty", '| (map(select(.is_error == false and .subtype == "success")) | last) // last // empty'),
    ("outcome", "any bad result counts", "| last // empty", '| (map(select(.is_error == true)) | last) // last // empty'),
    ("outcome", "flag and subtype both needed", '"$is_error" == "true" || "$subtype"', '"$is_error" == "true" && "$subtype"'),
    ("plugin", "caller ignored beside settings", 'for p in ${extras[@]+', 'if [[ -n "$plugins" ]]; then extras=(); fi\n          for p in ${extras[@]+'),
    ("plugin", "disabled entry blocks the caller", '            plugins=$(printf \'%s\\n%s\' "$plugins" "$p")\n', '            if [[ -f .claude/settings.json ]] && jq -e --arg p "$p" \'.enabledPlugins[$p] == false\' .claude/settings.json >/dev/null; then continue; fi\n            plugins=$(printf \'%s\\n%s\' "$plugins" "$p")\n'),
    ("plugin", "successor listed twice beside its own entry", '              emit("change-graph@outcomeeng")\n', '              print "change-graph@outcomeeng"\n'),
    ("gate", "head of the verdict goes first", '          reviewed_head="$REVIEWED_HEAD"\n', '          reviewed_head=$(jq -r \'.headCommit // ""\' <<< "$VERDICT")\n          reviewed_head="${reviewed_head:-$REVIEWED_HEAD}"\n'),
    ("gate", "rejected run of a named head passes", 'if [[ "$status" != "approved" ]]; then', 'if [[ "$status" != "approved" && "$status" != "rejected" ]]; then'),
    ("gate", "token only on a line of its own", "grep -oE '[0-9]{4}-", "grep -oxE '[0-9]{4}-"),
    ("gate", "token only at the end of a line", "[0-9]{3}-[0-9a-f]+'", "[0-9]{3}-[0-9a-f]+$'"),
    ("gate", "first line break alone escaped", "s=\"${s//$'\\n'/%0A}\"", "s=\"${s/$'\\n'/%0A}\""),
    ("gate", "first percent sign alone escaped", 's="${s//%/%25}"', 's="${s/%/%25}"'),
    ("gate", "scope printed as it is", 'safe_scope=$(sanitize_cmd "$SCOPE")', 'safe_scope="$SCOPE"'),
    ("gate", "head printed as it is", 'safe_reviewed_head=$(sanitize_cmd "$reviewed_head")', 'safe_reviewed_head="$reviewed_head"'),
    ("gate", "token printed as it is", 'safe_token=$(sanitize_cmd "$token")', 'safe_token="$token"'),
    ("gate", "status printed as it is", 'safe_status=$(sanitize_cmd "$status")', 'safe_status="$status"'),
    ("gate", "long findings kept", "if ((verdict_size > 60000)); then", "if false; then"),
    ("gate", "short findings dropped", "if ((verdict_size > 60000)); then", "if ((verdict_size > 40000)); then"),
    # The outside reading.
    ("caller", "default branch taken for main", "default_branch=$(gh api \"repos/$REPO\" --jq '.default_branch')", "default_branch=$(gh api \"repos/$REPO\" --jq '.default_branch'); default_branch=main"),
    ("gate", "head of the journal before the event", '([.events[]? | select(.type == "sh.spx.verify.run-context") | .data.headCommit // empty] | first) // .headCommit // ""', '.headCommit // ([.events[]? | select(.type == "sh.spx.verify.run-context") | .data.headCommit // empty] | first) // ""'),
    ("gate", "findings emptied", "verdict=$(jq -c 'del(.events)' \"$journal\")", "verdict=$(jq -c 'del(.events) | if .findings then .findings = [] else . end' \"$journal\")"),
    ("args", "blank append list warned about", 'APPEND_ALLOW_LIST=$(trim "$APPEND_ALLOW_LIST")\n', 'RAW_APPEND="$APPEND_ALLOW_LIST"; APPEND_ALLOW_LIST=$(trim "$APPEND_ALLOW_LIST")\n          if [[ -n "$RAW_APPEND" && -z "$APPEND_ALLOW_LIST" && -n "$OVERRIDE_ALLOW_LIST" ]]; then echo "::warning::append_allow_list is ignored"; fi\n'),
    ("deps", "names only hidden in other words", "printf 'Missing required command(s): %s\\n' \"${missing[*]}\" >&2", "printf 'A command might be missing, jqx\\n' >&2"),
    # The Maintainer's decisions.
    ("plugin", "first line of the plugins alone", "\"${EXTRA_PLUGINS//$'\\n'/ }\"", '"$EXTRA_PLUGINS"'),
    ("plugin", "two lines of plugins alone", "\"${EXTRA_PLUGINS//$'\\n'/ }\"", "\"${EXTRA_PLUGINS/$'\\n'/ }\""),
    ("plugin", "lines of plugins glued together", "\"${EXTRA_PLUGINS//$'\\n'/ }\"", "\"${EXTRA_PLUGINS//$'\\n'/}\""),
    ("caller", "preview told for equal files", 'echo "preview=false"', 'echo "preview=true"', {"place": 3}),
    ("caller", "preview told for a file missing on default", 'echo "preview=false"', 'echo "preview=true"', {"place": 0}),
    ("caller", "preview told for a file missing at head", 'echo "preview=false"', 'echo "preview=true"', {"place": 1}),
    ("caller", "preview told for a differing file", 'echo "preview=false"', 'echo "preview=true"', {"place": 2}),
    ("caller", "head repository compared with the running one", '"$HEAD_REPO" == "$BASE_REPO"', '"$HEAD_REPO" == "$REPO"'),
    ("env", "NUL error passes", 'holds a NUL character"\n            exit 1', 'holds a NUL character"\n            exit 0'),
    ("env", "shape error passes", 'is not one JSON object"\n            exit 1', 'is not one JSON object"\n            exit 0'),
    ("env", "no document passes", "'length == 1 and", "'length <= 1 and", {"step": ENV_STEP}),
    ("outcome", "reason named for a missing result", 'so the run ended before reporting an outcome.', 'so the run was rejected before it began.'),
    ("outcome", "reason named for every failure", 'echo "::error::The agent run reported an error, so', 'echo "::error::The run was rejected before it began, so', {"step": "Verify the agent run completed"}),
    ("model", "unknown agent writes an output", 'for verification model resolution." >&2\n            exit 1', 'for verification model resolution." >&2\n            echo "model=" >> "$GITHUB_OUTPUT"\n            exit 1'),
    ("caller", "skill ref error unnamed", 'echo "::error::inputs.ref must', 'echo "inputs.ref must'),
    ("gate", "events kept in the verdict", "jq -c 'del(.events)'", "jq -c '.'"),
    ("gate", "size limit of a comment", "verdict_size > 60000", "verdict_size > 65536"),
    ("gate", "size of the compact form", "verdict_size=$(jq . <<<", "verdict_size=$(jq -c '.findings | length' <<<"),
    ("gate", "omission not told", "'del(.findings) + {findingsOmitted:", "'del(.findings) + {other:"),
    ("env", "good keys written before a bad one", '          if [[ -n "$bad_key" ]]; then\n', '          if [[ -n "$bad_key" ]]; then\n            printf \'X<<E\\nx\\nE\\n\' >> "$GITHUB_ENV"\n'),
]


def replace(root, old, new, one):
    where = one if isinstance(one, dict) else {}
    names = [one] if isinstance(one, str) else sorted(p.name for p in (root / ".github/workflows").glob("*.yml"))
    hit = 0
    for name in names:
        path = root / ".github/workflows" / name
        text = path.read_text(encoding="utf-8")
        start, end = 0, len(text)
        if "step" in where:
            start = text.find(f"- name: {where['step']}\n")
            if start < 0:
                continue
            end = text.find("\n      - name: ", start)
            end = len(text) if end < 0 else end
        part = text[start:end]
        if old in part:
            if "place" in where:
                pieces = part.split(old)
                at = where["place"] + 1
                if at >= len(pieces):
                    return f"NOT APPLIED: {len(pieces) - 1} places in {name}"
                part = old.join(pieces[:at]) + new + old.join(pieces[at:])
            elif part.count(old) != 1:
                return f"NOT APPLIED: {part.count(old)} places in {name}"
            else:
                part = part.replace(old, new)
            path.write_text(text[:start] + part + text[end:], encoding="utf-8")
            hit += 1
    return None if hit else "NOT APPLIED: text not found"


def run(item):
    index, (rule, name, old, new, *one) = item
    root = out / f"{index:03}"
    if root.exists():
        shutil.rmtree(root)
    shutil.copytree(base, root)
    if old is None:
        for side in ("head", "default"):
            note = replace(root, f'2>/dev/null) || {side}_sha_blob=""', '2>/dev/null || echo "")', None)
    elif old:
        note = replace(root, old, new, one[0] if one else None)
    else:
        note = None
    if note:
        return rule, name, note
    env = dict(os.environ, PYTHONPATH=str(root), PYTHONDONTWRITEBYTECODE="1")
    done = subprocess.run([python, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", f"--basetemp={root}/.basetemp", T[rule]], cwd=root, env=env, capture_output=True, text=True)
    failed = re.findall(r"^FAILED \S+?::(\S+)", done.stdout, re.M)
    return rule, name, f"caught by {failed[0]}" if failed else ("NOT CAUGHT" if done.returncode == 0 else "ERROR " + (done.stdout + done.stderr)[-200:])


items = [("control", "")] and [(rule, "control", "", "") for rule in T] + B
items = [i for i in enumerate(items) if not only or i[1][0] in only or i[1][1] in only]
with ThreadPoolExecutor(8) as pool:
    results = list(pool.map(run, items))
for rule, name, result in results:
    print(f"{rule:8} {name:32} {result}")
print(sum("NOT CAUGHT" in r[2] and r[1] != "control" for r in results), "not caught;", sum("NOT APPLIED" in r[2] for r in results), "not applied;", len(results), "runs")
