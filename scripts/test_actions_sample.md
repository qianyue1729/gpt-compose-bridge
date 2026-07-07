Test round exercising every action type.

```action
{"id": "s1", "type": "read", "path": "README.md", "start_line": 1, "end_line": 5}
```

```action
{"id": "s2", "type": "search", "pattern": "def require_admin", "glob": "*.py"}
```

```action
{"id": "s3", "type": "run", "cmd": "git status --short"}
```

```action
{"id": "s4", "type": "write", "path": ".harness/scratch_test.txt"}
---CONTENT---
line one
line two TARGET line
line three
```

```action
{"id": "s5", "type": "patch", "path": ".harness/scratch_test.txt"}
---FIND---
line two TARGET line
---REPLACE---
line two PATCHED line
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
