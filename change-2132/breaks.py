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
    ("perm", "404 fails", "if grep -q 'Not Found' \"$err\"; then\n              perm=", "if false; then\n              perm="),
    ("perm", "every error is none", "if grep -q 'Not Found' \"$err\"; then\n              perm=", "if true; then\n              perm="),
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
    ("caller", "404 is an error", "if grep -q 'Not Found' \"$err\"; then\n              rm", "if false; then\n              rm"),
    ("caller", "every error is a 404", "if grep -q 'Not Found' \"$err\"; then\n              rm", "if true; then\n              rm"),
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
    done = subprocess.run([python, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", T[rule]], cwd=root, env=env, capture_output=True, text=True)
    failed = re.findall(r"^(?:FAILED|ERROR) \S+?::(\S+)", done.stdout, re.M)
    return rule, name, f"caught by {failed[0]}" if failed else ("NOT CAUGHT" if done.returncode == 0 else "ERROR " + (done.stdout + done.stderr)[-200:])


items = [("control", "")] and [(rule, "control", "", "") for rule in T] + B
items = [i for i in enumerate(items) if not only or i[1][0] in only or i[1][1] in only]
with ThreadPoolExecutor(5) as pool:
    results = list(pool.map(run, items))
for rule, name, result in results:
    print(f"{rule:8} {name:32} {result}")
print(sum("NOT CAUGHT" in r[2] and r[1] != "control" for r in results), "not caught;", sum("NOT APPLIED" in r[2] for r in results), "not applied;", len(results), "runs")
