import json

samples = []

with open("data\\feverous\\test.jsonl", "r", encoding="utf-8") as f:
    for i, line in enumerate(f):
        samples.append(json.loads(line))
        if i >= 9:
            break

with open("data\\feverous\\sample.json", "w", encoding="utf-8") as f:
    json.dump(samples, f, ensure_ascii=False, indent=2)