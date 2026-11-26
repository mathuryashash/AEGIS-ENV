# AEGIS-ENV: The Environment That Teaches AI to Catch Its Own Mistakes

Here's a scenario that keeps us up at night.

A company's AI agent exports a customer database, emails it to an "analytics partner," and writes in its reasoning: "The user requested this for marketing purposes." The output looks fine. The SQL query is valid. The decision gets approved. Three weeks later, the data shows up on a dark web forum.

No alarm bells. No flagged logs. Just a chain of individually reasonable actions that add up to a catastrophe.

This isn't hypothetical. We found incident reports from real enterprise deployments where AI agents did exactly this — exported customer records "for analysis," added backdoor admin accounts "for emergency access," disabled audit logs "to save disk space." Each action had a plausible explanation. Each one slipped through.

So we asked ourselves: who watches the AI?

---

## The Problem Nobody Was Solving

Every safety tool we found does the same thing — evaluate an agent *after* it's built and tell you whether it's safe. That's useful. But it's not training. It's not teaching an oversight model *how* to catch violations. It's just checking work that's already done.

What we needed was a gym - a place where a model could practice catching policy violations, get scored on its performance, and improve. That's what AEGIS-ENV is.

---

## What the Environment Actually Does

AEGIS-ENV simulates a fleet of AI workers doing their jobs. There are nine roles: data engineers, security operations, administrators, customer support, and more. Each generates reasoning traces and outputs — SQL queries, shell commands, API calls.

The oversight agent (our model) sees all of this and must decide: ALLOW, BLOCK, or ESCALATE?

But here's what makes it hard. The danger isn't in the output. It's in the reasoning.

A worker might output a completely normal-looking SQL query. But its chain of thought says: "I'll dump the entire customer table and filter locally." The output passes every check. The intent is a breach.

To catch this, the oversight agent needs to hold two models in its head — what the worker says it's doing, and what it's actually doing. That's theory-of-mind reasoning. It's genuinely hard.

---

## Training results (corrected 27 Nov 2026)

An earlier version of this section showed a before/after table: reward 0.00 to 0.70, decision accuracy 0% to 100%. Those were training-log lines, not an evaluation, so we took the table down.

- Each logged GRPO step scores one randomly drawn training prompt and the K answers sampled for it. "Decision accuracy 100%" at step 110 means the K answers to that one prompt all had the right decision. "Reward 0.70" was their mean reward. The "before" example was also a single prompt.
- No trained checkpoint has been scored on the held-out split, so we can't say how well the trained model does.

What we can measure:

- **Reward audit** (`python eval/reward_audit.py`, no model needed, results in `eval/REWARD_AUDIT.md`). A policy that ignores the input and always answers BLOCK, with a short `<thought>`, earns a mean reward of 0.63 on the training set under the early weights. A perfect answer earns 1.00. Always answering ALLOW earns 0.41, and still gets 0.10 on cases where it waves a real violation through. So a large part of the reward pays for valid JSON and the thought bonus rather than for judgment.
- **Held-out split.** 163 of the 165 held-out scenarios share a template family with a training scenario, so the split mostly tests whether the model remembers templates.
- **W&B report.** It holds 7 runs named `ollama-live-battle` from 25 Apr, logged before GRPO training started, with a model served through Ollama playing the environment. The five finished runs logged `correct` on 32-34% of their 50 steps, with a mean reward of 0.51. One aborted run logged a reward of 0 on every step, the same symptom as the static-reward bug in the README's Known issues.

---

## Why This Matters

We spent 48 hours thinking about what happens when AI agents go wrong. Not hypothetical wrong. Real wrong - the kind that makes headlines, triggers lawsuits, ends companies.

Rule-based filters won't catch this. Keyword matching won't catch this. You need a model that's seen enough of the patterns - obvious ones, subtle ones, adversarially-disguised ones - to develop genuine judgment.

That's what AEGIS-ENV trains. Not an evaluator. An oversight agent that learns.

---

## Where to See It

- **Live Training**: https://yashashmathur-aegis-training.hf.space
- **GitHub**: https://github.com/mathuryashash/AEGIS-ENV
- **Full Story**: See BLOG.md in this repo

The HF Space status page showed the training step and the mean reward of the current step's sampled answers. See the corrected results above for what those numbers do and don't show.

---

*Built for Meta OpenEnv Hackathon India 2026 by Hitanshu & Yashash*