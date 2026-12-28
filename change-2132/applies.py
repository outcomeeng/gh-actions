"""Report every break that does not apply to a tree, without running a test."""
import re, sys, shutil, subprocess, yaml
from pathlib import Path
src = Path(sys.argv[1]).read_text()
ns = {}
code = src.split("def run(item):")[0].replace("base, out, python = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]", "").replace("only = set(sys.argv[4:])", "")
exec(compile(code, "breaks", "exec"), ns)
tree, tmp = Path(sys.argv[2]), Path(sys.argv[3])
bad = 0
for rule, name, old, new, *one in ns["B"]:
    if old is None:
        continue
    work = tmp / "one"
    if work.exists():
        shutil.rmtree(work)
    shutil.copytree(tree / ".github", work / ".github")
    note = ns["replace"](work, old, new, one[0] if one else None)
    for path in (work / ".github/workflows").glob("*.yml"):
        if path.read_text() == (tree / ".github/workflows" / path.name).read_text():
            continue
        try:
            jobs = yaml.safe_load(path.read_text())["jobs"]
        except yaml.YAMLError as e:
            print("YAML", rule, name); continue
        for job in jobs.values():
            for step in job.get("steps") or []:
                if "run" in step:
                    r = subprocess.run(["/bin/bash", "-n", "-c", step["run"]], capture_output=True, text=True)
                    if r.returncode:
                        print("SYNTAX", rule, "|", name, "|", r.stderr[:120])
    if note:
        bad += 1
        print(rule, "|", name, "|", note)
print(len(ns["B"]), "breaks,", bad, "do not apply")
