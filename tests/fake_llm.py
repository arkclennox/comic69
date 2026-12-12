"""A stand-in LLM for tests: 'translates' by tagging each line, and 'detects' one text box."""
import json
import re
import sys

prompt = sys.stdin.read()
if "Find every piece of text" in prompt:
    r = {"box": [100, 50, 600, 120], "kind": "bubble", "text": "Some cities only exist after midnight."}
    if '"translation"' in prompt:  # detection and translation in one go
        r["translation"] = "[ID] " + r["text"]
    print("```json\n" + json.dumps([r]) + "\n```")
    sys.exit(0)
if "Reply with ONLY YAML" in prompt:
    print("""```yaml
pages:
  - layout: [1, 2]
    panels:
      - description: A girl finds a glowing sword at a night market stall
        balloons:
          - {type: speech, speaker: rina, text: "Is this sword... talking?"}
      - description: Close-up of the sword's eye opening
        balloons:
          - {type: shout, text: "Finally! Someone who can hear me!"}
```""")
    sys.exit(0)
m = re.search(r"\[\s*\{.*\}\s*\]", prompt, re.S)
items = json.loads(m.group(0))
print(json.dumps({it["id"]: "[ID] " + it["text"] for it in items}, ensure_ascii=False))
