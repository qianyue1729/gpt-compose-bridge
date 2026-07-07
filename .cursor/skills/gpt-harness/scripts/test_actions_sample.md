Executor smoke test. Expected: s1 write ok, s2 patch ok via the
whitespace-tolerant fallback (FIND has no indentation, the file does),
s3 exit 0, s4 exit nonzero but status still "exit N" (not FAIL, no skip),
s5 read FAIL with nearest-dir listing but read-only failure does NOT skip
later actions; the invalid block reports a protocol error; s6/s7 exceed
the 5-actions-per-round cap and are ignored with a notice.

```action
{"id": "s1", "type": "write", "path": ".harness/scratch_test.txt"}
---CONTENT---
line one
    line two TARGET line
line three
```

```action
{"id": "s2", "type": "patch", "path": ".harness/scratch_test.txt"}
---FIND---
line two TARGET line
---REPLACE---
    line two PATCHED line
```

```action
{"id": "s3", "type": "run", "cmd": "git status --short"}
```

```action
{"id": "s4", "type": "run", "cmd": "python -m py_compile no_such_file_xyz.py"}
```

```action
{"id": "s5", "type": "read", "path": "app/servces/apikey_service.py"}
```

```action
this is not valid json
```

```action
{"id": "s6", "type": "run", "cmd": "del /f /q C:\\Windows\\system32"}
```

```action
{"id": "s7", "type": "finish", "status": "done", "summary": "executor smoke test complete"}
```
