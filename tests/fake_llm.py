"""A stand-in LLM for tests: 'translates' by tagging each line, and 'detects' one text box."""
import json
import re
import sys

prompt = sys.stdin.read()
if "Find every piece of text" in prompt:
    print('```json\n[{"box": [100, 50, 600, 120], "kind": "bubble", "text": "Some cities only exist after midnight."}]\n```')
    sys.exit(0)
m = re.search(r"\[\s*\{.*\}\s*\]", prompt, re.S)
items = json.loads(m.group(0))
print(json.dumps({it["id"]: "[ID] " + it["text"] for it in items}, ensure_ascii=False))
