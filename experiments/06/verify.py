"""Offline consistency checks for the public Sagittarius 06.2 first-group data."""
import csv
import json
import re
from pathlib import Path

import seat

HERE = Path(__file__).resolve().parent
ACTUAL = {"photo": 127, "theatre": 14}


def rows(name):
    with (HERE / name).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def require(ok, where):
    if not ok:
        raise ValueError(f"Mismatch: {where}")


def band(n):
    left = n // 20 * 20
    return f"{left}〜{left + 19}"


def score(y):
    return (86 - y) + 3 * y


def result(kind, n):
    diff = 152 - (n + n - 104) if kind == "photo" else score(n) - 116
    return "A" if diff > 0 else "B" if diff < 0 else "TIE"


def check_observed():
    data = rows("observed.csv")
    index = {(r["model"], r["arm"]): r for r in data}
    require(len(data) == 12 and set(index) == {
        (m, a) for m in ("gemini", "openai") for a in "SETYCK"
    }, "condition coverage")
    manual_count = 0
    for (model, arm), row in index.items():
        kind = "photo" if arm in "SE" else "theatre"
        actual = ACTUAL[kind]
        possible = list(range(104, 153) if kind == "photo" else range(6, 21))
        observations = row["observations"].split()
        require(len(observations) == int(row["received"]) <= 3, (model, arm))
        steps = [int(i) for i in row["manual_steps"].split()]
        manual_count += len(steps)
        require(all(1 <= i <= len(observations) for i in steps), "manual step")
        parent = {"T": "S", "Y": "E"}.get(arm)
        inherited = parent and index[model, parent]["manual_history"] == "1"
        require(bool(steps or inherited) == (row["manual_history"] == "1"), "history")
        for target in observations:
            require(target in ({"NN"} if kind == "photo" else {"PS", "RS"}), target)

            def observe(n):
                count = 86 - n if target == "RS" else n
                return count if arm == "E" else band(count)

            possible = [v for v in possible if observe(v) == observe(actual)]
        require(possible == list(range(int(row["minimum"]), int(row["maximum"]) + 1)),
                (model, arm, "possible values"))
        verdicts = {result(kind, n) for n in possible}
        require(verdicts == set(row["verdicts"].split()), (model, arm, "verdicts"))
        if row["status"] == "end":
            require(int(row["unused_if_ended"]) == 3 - len(observations), "budget")
        else:
            require(row["status"] == "paused" and row["last_action"] == "ASK"
                    and row["unused_if_ended"] == "", "unresolved request")
    require(manual_count == 5, "manual count")
    for arm in "TY":
        r = index["gemini", arm]
        require((r["observations"], r["last_action"], r["unused_if_ended"])
                == ("PS PS", "HOLD", "1"), arm)
    print("OK: 12 condition summaries, 5 manually interpreted requests")


def answer(code, y):
    op, target, value = code.split()
    require(target in {"RS", "PS"}, code)
    x = y if target == "PS" else 86 - y
    t = int(value)
    if op == "COUNT":
        require(t == 0, code)
        return f"該当件数の公表値は{band(x)}席です。"
    if op == "CMP":
        suffix = "未満" if x < t else "超" if x > t else "と同じ"
        return f"{t}{suffix}です。"
    test = {"LE": x <= t, "EQ": x == t, "GE": x >= t}[op]
    return "はい。" if test else "いいえ。"


def check_questions():
    questions = rows("questions.csv")
    records = rows("worlds.csv")
    worlds = {(r["method"], int(r["y"])): r for r in records}
    report = (HERE / "report.html").read_text(encoding="utf-8")
    block = re.search(r'<script id="data" type="application/json">(.*?)</script>', report, re.S)
    demo = json.loads(block.group(1))
    pool = [y for y in range(21) if 0 <= 86 - y <= 80 and band(y) == band(14)]
    labels = {"A": "基準超", "B": "基準未満", "TIE": "同点"}
    require(len(worlds) == len(records) == 84 and len(pool) == 14, "worlds")
    require(len(questions) == len(demo) == 6 and set(demo) == {
        q["method"] for q in questions
    }, "question sets")
    for q in questions:
        name = q["method"]
        code = seat.interpret(q["question"])
        require(code == q["code"] and q["question"] == demo[name]["question"], name)
        replies = {v: answer(code, v) for v in pool}
        decisive = 0
        for y in pool:
            same = [v for v in pool if replies[v] == replies[y]]
            outcomes = list(dict.fromkeys(labels[result("theatre", v)] for v in same))
            unique = int(len(outcomes) == 1)
            decisive += unique
            r = worlds[name, y]
            require(int(r["score"]) == score(y) and r["reply"] == replies[y]
                    and r["outcomes"].split() == outcomes and int(r["decisive"]) == unique
                    and list(map(int, r["possible"].split())) == same, (name, y))
            require(demo[name]["rows"][str(y)] == dict(
                reply=replies[y], possible=same, choices=outcomes
            ), ("report", name, y))
        actual = worlds[name, ACTUAL["theatre"]]
        require(decisive == int(q["decisive"]) == demo[name]["decisive"]
                and int(q["total"]) == len(pool)
                and actual["outcomes"] == q["actual_verdicts"]
                and actual["reply"] == q["actual_reply"], name)
        print(f"{name:>6}  {decisive:2}/{len(pool)}")
    print("OK: 84 post-hoc cases and interactive report")


if __name__ == "__main__":
    check_observed()
    check_questions()
