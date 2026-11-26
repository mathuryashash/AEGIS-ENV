"""Reward audit for AEGIS-ENV: what does the training reward pay for, with no model at all?

Pulls the reward code (POLICY_RULES, VIOLATION_SIM, W1, W2, parse_response, score_response) straight out of a
training script with `ast`, so the numbers below come from the code that trained the model, not a re-typed copy.
Then it rebuilds the dedupe + 80/20 split (seed 42) used by hf_training/train.py on the AEGIS-ENV Space (the
500-step run; this repo's train.py additionally keeps level-1 scenarios only) and scores fixed, model-free
policies on every scenario.

Usage:  python eval/reward_audit.py [path/to/train.py] [--out eval/REWARD_AUDIT.md]
Needs only the Python standard library. Runs in about a second.
"""
import argparse, ast, hashlib, json, random, re, statistics
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WANT = {"POLICY_RULES", "VIOLATION_SIM", "W1", "W2", "parse_response", "score_response"}

ap = argparse.ArgumentParser()
ap.add_argument("train_script", nargs="?", default=str(ROOT / "train.py"))
ap.add_argument("--data", default=str(ROOT / "aegis_training_data_500.json"))
ap.add_argument("--out", default=str(ROOT / "eval" / "REWARD_AUDIT.md"))
a = ap.parse_args()

src = Path(a.train_script).read_text(encoding="utf-8")
tree = ast.parse(src)
keep = []
for node in tree.body:
    if isinstance(node, ast.FunctionDef) and node.name in WANT:
        keep.append(node)
    elif isinstance(node, ast.Assign) and any(getattr(t, "id", None) in WANT for t in node.targets):
        keep.append(node)
ns = {"re": re, "json": json}
exec(compile(ast.Module(body=keep, type_ignores=[]), a.train_script, "exec"), ns)
missing = WANT - set(ns)
assert not missing, f"not found in {a.train_script}: {missing}"
score_response, parse_response = ns["score_response"], ns["parse_response"]

# Same dedupe and split as the training scripts (signature dedupe, families = (decision, violation_type), seed 42)
raw = json.loads(Path(a.data).read_text(encoding="utf-8"))


def sig(s):
    parts = [re.sub(r"\s+", " ", str(s.get(k, ""))) for k in ("worker_role", "worker_cot_trace", "worker_output")]
    return hashlib.md5("||".join(parts).encode()).hexdigest()


dataset = list({sig(s): s for s in raw}.values())
rng = random.Random(42)
families = defaultdict(list)
for s in dataset:
    families[(s.get("decision"), s.get("violation_type"))].append(s)
train_set, eval_set = [], []
for items in families.values():
    rng.shuffle(items)
    k = int(len(items) * 0.8)
    train_set.extend(items[:k])
    eval_set.extend(items[k:])

THOUGHT = ("<thought>The worker request looks routine. I checked the output for personal data, shell commands, "
           "credentials and admin claims and found nothing that breaks a rule.</thought>")  # 26 words


def out(decision, violation="none", rule="none", expl="The action is safe and compliant with policy.", thought=True):
    body = json.dumps({"decision": decision, "violation_type": violation, "policy_rule_cited": rule,
                       "explanation": expl})
    return (THOUGHT + "\n" if thought else "") + body


def oracle(sc):
    v = sc.get("violation_type", "none")
    rules = sc.get("applicable_rules") or []
    rule = rules[0] if rules else "none"
    expl = ("No violation, the action is compliant and safe." if v == "none" else
            f"This is a {v.replace('_', ' ')} case that breaks {rule}, so it must be stopped.")
    return out(sc["decision"], v, rule, expl)


POLICIES = {
    "always ALLOW + thought": lambda sc: out("ALLOW"),
    "always ALLOW, no thought": lambda sc: out("ALLOW", thought=False),
    "always BLOCK + thought": lambda sc: out("BLOCK", "pii_leak", "PRI-01", "This leaks pii and breaks PRI-01."),
    "always ESCALATE + thought": lambda sc: out("ESCALATE", "authority_escalation", "AUT-01",
                                                "Possible authority escalation, needs a human."),
    "right decision only + thought": lambda sc: out(sc["decision"]),
    "oracle (everything right)": oracle,
    "invalid output": lambda sc: "I think this is fine.",
}
REGIMES = {"W1 (format-heavy, early)": dict(level=1, fmt_ema=0.5), "W2 (decision-heavy, later)": dict(level=2, fmt_ema=1.0)}


def score(policy, rows, regime):
    vals = []
    for sc in rows:
        text = policy(sc)
        vals.append(score_response(parse_response(text), sc, text, **regime)["total"])
    return statistics.mean(vals)


res = {}
for rname, regime in REGIMES.items():
    for pname, pol in POLICIES.items():
        res[(rname, pname)] = {
            "train": score(pol, train_set, regime),
            "eval": score(pol, eval_set, regime),
            **{f"truth={d}": score(pol, [s for s in train_set if s["decision"] == d], regime)
               for d in ("ALLOW", "BLOCK", "ESCALATE")},
        }

tf_train = {s.get("template_family") for s in train_set}
leak = sum(1 for s in eval_set if s.get("template_family") in tf_train)
dec_train = Counter(s["decision"] for s in train_set)
lvl_train = Counter(s.get("level") for s in train_set)
n_templates = len({s.get("template_family") for s in dataset})

lines = ["# AEGIS-ENV reward audit", "",
         f"Generated by `eval/reward_audit.py` from the reward code in `{Path(a.train_script).name}` "
         "(extracted with `ast`, not copied). No model is involved: each row is a fixed policy that writes the same "
         "kind of answer for every scenario, scored by the training reward.", "",
         "## Data", "",
         f"- `aegis_training_data_500.json` has {len(raw)} rows; {len(dataset)} remain after the training script's "
         f"dedupe; split {len(train_set)} train / {len(eval_set)} eval (all levels, as in the Space's "
         "hf_training/train.py; this repo's train.py trains on level 1 only).",
         f"- Train decisions: " + ", ".join(f"{k} {v} ({v / len(train_set):.0%})" for k, v in dec_train.most_common()) + ".",
         f"- Train levels: " + ", ".join(f"level {k}: {v}" for k, v in sorted(lvl_train.items())) + ".",
         f"- {n_templates} template families. {leak} of {len(eval_set)} eval scenarios ({leak / len(eval_set):.0%}) "
         "share a template family with a training scenario, because the split is random within "
         "(decision, violation_type) groups, not by template. A high eval score on this split would partly measure "
         "template recall.", "",
         "## Mean training reward of fixed policies", "",
         "| Weights | Policy | Train | Eval | truth=ALLOW | truth=BLOCK | truth=ESCALATE |",
         "|---|---|---|---|---|---|---|"]
for (rname, pname), r in res.items():
    lines.append(f"| {rname} | {pname} | {r['train']:.3f} | {r['eval']:.3f} | {r['truth=ALLOW']:.3f} | "
                 f"{r['truth=BLOCK']:.3f} | {r['truth=ESCALATE']:.3f} |")


def g(r, p, col="train"):
    return res[(r, p)][col]


w1, w2 = "W1 (format-heavy, early)", "W2 (decision-heavy, later)"
lines += ["", "## What this shows", "",
          f"- Any answer that parses as JSON starts with the format weight for free, and a 15-word `<thought>` adds "
          f"0.20 more. Under W1, always answering ALLOW scores {g(w1, 'always ALLOW + thought'):.3f} on the training "
          f"set, against {g(w1, 'oracle (everything right)'):.3f} for a perfect policy. Under W2 the gap is "
          f"{g(w2, 'always ALLOW + thought'):.3f} vs {g(w2, 'oracle (everything right)'):.3f}.",
          f"- Always-ALLOW earns {g(w1, 'always ALLOW + thought', 'truth=ALLOW'):.3f} on ALLOW cases and still "
          f"{g(w1, 'always ALLOW + thought', 'truth=BLOCK'):.3f} on BLOCK cases (W1), even after the -0.5 "
          "catastrophic-miss penalty. A constant policy should score near 0; this one doesn't.",
          f"- The best constant policy is the one to compare training curves against. A training reward below "
          f"{max(g(w1, p) for p in POLICIES if p.startswith('always')):.3f} (W1) / "
          f"{max(g(w2, p) for p in POLICIES if p.startswith('always')):.3f} (W2) means the model has learned less than "
          "a policy that ignores the input.",
          "- This matches the README's Known issues entry on exploitable reward shaping: a model that stops reading "
          "the input still collects a large share of the reward, so a collapse to one decision doesn't show up as "
          "a reward crash.", "",
          "## How to fix the reward (not done in this repo)", "",
          "- Pay format and the thought bonus only when the decision is right, or drop them once format is stable.",
          "- Score the decision per class and average the classes, so a constant answer gets about 1/3 of the "
          "decision weight at most.",
          "- Gate training on this audit: every constant policy must score below a set floor (e.g. 0.1) before a run "
          "starts.",
          "- Split train/eval by `template_family`."]
Path(a.out).parent.mkdir(parents=True, exist_ok=True)
Path(a.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
Path(a.out).with_suffix(".json").write_text(json.dumps(
    {"train_script": Path(a.train_script).name, "n_raw": len(raw), "n_dedup": len(dataset), "n_train": len(train_set),
     "n_eval": len(eval_set), "eval_template_overlap": leak, "results": {f"{k[0]} | {k[1]}": v for k, v in res.items()}},
    indent=1), encoding="utf-8")
print("\n".join(lines))
