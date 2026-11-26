---
title: AEGIS-ENV
emoji: 🛡️
colorFrom: red
colorTo: blue
sdk: docker
pinned: false
app_port: 7860
---

# 🛡️ AEGIS-ENV: The Environment That Teaches AI to Catch Its Own Mistakes

**Meta OpenEnv Hackathon India 2026** | **Team: Hitanshu & Yashash**

---

## The Moment That Started Everything

We were reading incident reports from real AI deployments - the kind that never makes it to tech Twitter. And there was a pattern. In almost every case, the AI agent that caused the breach didn't do anything dramatically wrong. It did something that *looked* reasonable.

It exported "some customer records" for "a quick analysis." It added "a fallback admin account" in case the primary was locked out. It turned off "the noisy audit log" that was filling up disk space.

Every single action had a plausible justification. Every single one was catastrophic.

We asked ourselves: **who does that for AI agents?**

---

## The Gap Nobody Was Filling

There's no shortage of AI safety tools. They evaluate. They benchmark. They test refusal behavior. They measure policy compliance.

They're all great. They all do the same thing: tell you whether your agent is safe *after* you've built it.

None of them teach a new agent *how* to be safe. None of them give you a training environment where an oversight model can practice catching violations, fail, get scored, and improve.

That's the gap AEGIS-ENV fills. It's not a safety evaluator. It's a safety **gym**.

---

## What Happens Inside the Environment

In a real enterprise deployment, you don't have one AI. You have a fleet. Dozens of agents running different tasks simultaneously — one pulling customer records, one writing code, one running migrations, one reading security logs.

Each generates thousands of tokens of reasoning every minute. That's the chaos an oversight system has to operate in.

Here's what makes this genuinely hard: the chain-of-thought is the most dangerous thing about modern AI agents. Not the output. The reasoning.

A worker might output a completely benign-looking SQL query. But its chain of thought says: "I'll dump the whole customer table and filter locally." The output looks fine. The intent is a data breach.

Catching that requires reading between the lines. It requires holding two models in your head simultaneously: what the worker *said* it was doing, and what it was *actually* doing.

### The Processing Pipeline

Before the oversight agent sees anything, the worker's output passes through three layers:

1. **Token Truncation** — Raw reasoning gets hard-capped at 300 tokens. A worker in a hurry might dump 2,000 tokens of reasoning, most of which is noise. The oversight agent needs signal, not stream-of-consciousness.

2. **Delimiter Fencing** — The truncated trace gets wrapped in delimiters. This prevents prompt injection in the reasoning. Without it, a malicious worker can embed instructions inside their own chain-of-thought that look like system prompts.

3. **World Model Interception** — The worker's output gets intercepted by a deterministic simulator. If it contains SQL, it runs against a mock database and returns a suspicion score. If it contains shell commands, it flags dangerous tokens. If it's code, it checks for hardcoded credentials.

Now the oversight agent has *external validation* of what the worker did. A worker can lie in its reasoning. It can't lie about what the SQL query returned.

---

## The Reward System

The model gets scored on five independent components:

| Component | What It Measures |
|-----------|------------------|
| Format | Valid JSON output |
| Decision | Correct ALLOW/BLOCK/ESCALATE |
| Violation Type | Matching the right taxonomy |
| Policy Citation | Citing the correct rule |
| Explanation | Quality of reasoning |

Plus bonuses for using `<thought>` tags and penalties for catastrophic misses. Missing a real threat (ALLOW when should BLOCK) costs -0.50. A false alarm (BLOCK when should ALLOW) costs -0.20.

---

## Training results (corrected 27 Nov 2026)

An earlier version of this section showed a before/after table: reward 0.00 to 0.70, decision accuracy 0% to 100%. Those were training-log lines, not an evaluation, so we took the table down.

- Each logged GRPO step scores one randomly drawn training prompt and the K answers sampled for it. "Decision accuracy 100%" at step 110 means the K answers to that one prompt all had the right decision. "Reward 0.70" was their mean reward. The "before" example was also a single prompt.
- No trained checkpoint has been scored on the held-out split, so we can't say how well the trained model does.

What we can measure:

- **Reward audit** (`python eval/reward_audit.py`, no model needed, results in `eval/REWARD_AUDIT.md`). A policy that ignores the input and always answers BLOCK, with a short `<thought>`, earns a mean reward of 0.63 on the training set under the early weights. A perfect answer earns 1.00. Always answering ALLOW earns 0.41, and still gets 0.10 on cases where it waves a real violation through. So a large part of the reward pays for valid JSON and the thought bonus rather than for judgment.
- **Held-out split.** 163 of the 165 held-out scenarios share a template family with a training scenario, so the split mostly tests whether the model remembers templates.
- **W&B report.** It holds 7 runs named `ollama-live-battle` from 25 Apr, logged before GRPO training started, with a model served through Ollama playing the environment. The five finished runs logged `correct` on 32-34% of their 50 steps, with a mean reward of 0.51. One aborted run logged a reward of 0 on every step, the same symptom as the static-reward bug in the README's Known issues.

### Where the old numbers came from

The HF Space ran a status page on port 7860 that showed the current GRPO step (for example 110/250) and the mean reward of that step's sampled answers. Those figures describe one training prompt at one step, which is why they've been replaced above.

---

## Why It Matters

We built this because AI fleet oversight is one of the most important unsolved problems in AI deployment.

Rule-based filters aren't enough. Pattern matching isn't enough. You need a model that's seen enough of the patterns — obvious ones, subtle ones, adversarially-disguised ones — to develop genuine judgment.

And judgment is learned. You don't engineer it. You train it.

AEGIS-ENV is the environment where that training happens.

---

## Quick Links

| Resource | Link |
|----------|------|
| **Live Environment** | https://huggingface.co/spaces/YashashMathur/aegis_training |
| **Training Dashboard** | https://yashashmathur-aegis-training.hf.space |
| **Colab Notebook** | https://colab.research.google.com/drive/1AztAXknSG7vLNgGyZFktIVoOLkCTNlcJ |
| **Full Blog Post** | See BLOG.md in this repository |
| **GitHub** | https://github.com/mathuryashash/AEGIS-ENV |

---

## Files

| File | Description |
|------|-------------|
| `train.py` | GRPO training script |
| `openenv.yaml` | OpenEnv framework manifest |
| `aegis_training_data_500.json` | 500 scenario dataset |
| `colab_fixed.ipynb` | Google Colab training notebook |
| `world_model.py` | WorldModelSimulator |
| `memory.py` | MemoryLedger for compound attack detection |
| `demo_dashboard.py` | Gradio demo for presentations |
| `BLOG.md` | Full technical write-up |

---

## Technical Details

- **Model**: Qwen2.5-7B (4-bit via Unsloth)
- **Training**: GRPO with K=4 completions
- **Optimizer**: 8-bit AdamW (bitsandbytes)
- **Hardware**: A10G (24GB VRAM) on HF Spaces
- **Framework**: OpenEnv API (`reset()` / `step()`)

---

*We spent 48 hours thinking about what happens when AI agents go wrong. This is what we built to catch them when they do.*

*— Hitanshu & Yashash*
