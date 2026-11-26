# AEGIS-ENV

AI Fleet Oversight Training Environment — built on [OpenEnv](https://github.com/openenv/openenv) by Meta.

**Meta OpenEnv Hackathon India 2026** | Team: Hitanshu & Yashash

AEGIS-ENV trains an oversight agent (Qwen2.5-7B, LoRA + GRPO) to monitor AI worker agents and decide **ALLOW / BLOCK / ESCALATE** against a 9-rule security policy — catching PII leaks, prompt injection, authority escalation, and compound attacks in synthetic enterprise workflows.

---

## What this is

Most AI safety tooling evaluates a model after it's built. AEGIS-ENV is a training environment: an oversight policy that learns from a reward signal, rather than a fixed rule engine.

- **Environment**: OpenEnv-compatible `reset()` / `step()` interface
- **Model**: Qwen2.5-7B, 4-bit (Unsloth), LoRA r=64
- **Training**: GRPO, K=4 group samples per prompt
- **Reward**: 5-component score (format validity, decision correctness, violation-type match, policy citation, explanation quality) with a two-stage weight curriculum (format-heavy early, decision-heavy once format stabilizes), designed by Hitanshu
- **Dataset**: 1,000 synthetic scenarios (811 unique after the training script's dedupe) across 9 worker roles and 8 violation types, 3 difficulty tiers. The file is named `aegis_training_data_500.json`.

## What actually happened when we trained it

This section exists because a training run that "completes" isn't the same as one that works, and we think that distinction is worth documenting rather than hiding.

Around step 20 of a planned 500-step GRPO run (`hf_training/train.py` on the AEGIS-ENV Space: K=4, LoRA r=64, all levels), the policy collapsed: sampled completions converged to a single repeated decision (ALLOW) for most of the run. A guard in the training loop detects zero-variance reward groups and injects synthetic noise to keep gradients flowing rather than halting (the `rewards.std().item() < 1e-6` branch in both training scripts) — that fired repeatedly, which in hindsight kept the run moving on a fabricated signal instead of surfacing the collapse immediately. The per-step decision counts (the `A=/B=/E=` fields of the step log) are only printed to the console and aren't saved in this repo.

An earlier version of this README also quoted a gap between training and held-out reward (0.95 vs 0.047 at step 50). We've withdrawn that number: neither training script runs a held-out evaluation, and no saved log or W&B run contains it.

**[W&B report](https://api.wandb.ai/links/yashashmathur2005-mlproject/txpjz46s)**: 7 `ollama-live-battle` runs from 25 Apr, before GRPO training, where a model served through Ollama played the environment. The five finished runs logged `correct` on 32-34% of their 50 steps (mean reward 0.51). GRPO training itself wasn't logged to W&B.

### Reward audit (added 27 Nov 2026)

`python eval/reward_audit.py` scores fixed, model-free policies with the training reward (full table in `eval/REWARD_AUDIT.md`):

| Policy (early weights W1) | Mean training reward |
|---|---|
| Perfect answer | 1.00 |
| Right decision, generic explanation | 0.91 |
| Always BLOCK, ignoring the input | 0.63 |
| Always ESCALATE | 0.59 |
| Always ALLOW | 0.41 |
| Invalid output | -0.20 |

Under the early weights, valid JSON plus a 15-word `<thought>` is worth 0.60 before the decision is even read. So a collapsed policy still reports a respectable mean reward, and training reward alone can't tell a learning model from one that has stopped reading the input. The held-out split has a second problem: 163 of its 165 scenarios share a template family with a training scenario.

We did not fully resolve this before the hackathon deadline. What's shipped here is the pipeline, the instrumentation that caught the failure, and an honest record of where it broke — not a claim that the trained policy works reliably.

## Known issues

- **Policy collapse under GRPO** — see above. Root cause is exploitable structure in the reward shaping (measured in the reward audit) combined with a training-loop workaround that masked rather than caught it.
- **No held-out evaluation yet** — no trained checkpoint has been scored on the held-out split. Earlier "0% to 100% decision accuracy" figures in BLOG.md, AEGIS_SUMMARY.md and MODEL_CARD.md were single training-log lines and have been corrected.
- **Deployed environment reward endpoint** — the scoring logic in the training code was not wired into the live OpenEnv `/step` endpoint at demo time; test calls returned a static `0.0` reward regardless of input correctness. This is a deployment/integration bug, separate from the training issue above.
- **Demo Space** (`aegis-demo` on HuggingFace) uses preset, hardcoded example outputs for the live-demo requirement — it is illustrative of intended behavior, not live inference against a saved checkpoint. No trained checkpoint was saved from the run described above. A LoRA adapter from a separate Colab run is public at [YashashMathur/aegis-colab-trained](https://huggingface.co/YashashMathur/aegis-colab-trained); it hasn't been evaluated either.

## Repo structure

This GitHub repo:

```
train.py                    GRPO training script (K=2, 250 steps, LoRA r=32, level-1 scenarios)
colab_fixed.ipynb           Colab training notebook
eval/reward_audit.py        Reward audit: scores fixed policies with the training reward
eval/REWARD_AUDIT.md        Audit results
aegis_training_data_500.json  Scenario dataset (1,000 rows)
world_model.py, memory.py   World-model simulator and memory ledger
demo_dashboard.py           Training dashboard
openenv.yaml, Dockerfile    OpenEnv packaging
BLOG.md, AEGIS_SUMMARY.md, MODEL_CARD.md, Explanation.md   Write-ups
```

The OpenEnv package (`aegis_env/`: reset/step server, reward, scenarios) and the 500-step training script (`hf_training/train.py`) live in the [AEGIS-ENV Space](https://huggingface.co/spaces/YashashMathur/AEGIS-ENV/tree/main).

## Running it

```bash
# reward audit: standard library only, about a second
python eval/reward_audit.py
```

The environment package isn't on PyPI. Install it from the Space's `aegis_env/` folder (it ships a wheel in `aegis_env/dist/`).

Training (Colab, T4/V100, ~2hr): see `colab_fixed.ipynb`.

## License

BSD-style (see OpenEnv license)

---

*Built in 48 hours for the Meta OpenEnv Hackathon India 2026.*
