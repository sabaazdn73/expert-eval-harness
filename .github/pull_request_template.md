**What this changes**

**For a new task**
- [ ] `task.json`, `prompt.md`, `files/`, `key.md` and `grader_check/` are present
- [ ] `python3 -m harness.run preflight --tasks "tasks/<task>"` passes
- [ ] The key cites clauses and editions without copying licensed code text
- [ ] Who wrote and checked the key:

**For a code change**
- [ ] `python3 -m pytest -q tests` passes
- [ ] `python3 -m harness.run run --models mock-good mock-bad --k 1` passes
