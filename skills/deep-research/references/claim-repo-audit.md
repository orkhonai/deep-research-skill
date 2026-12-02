# Auditing a technical claim repo (math, algorithm, benchmark) before experts see it

Use when someone publishes or links a repo or preprint with a strong claim and asks "check it: will the experts be impressed, and what will they find?". Output is a sober reviewer's verdict, not cheerleading.

## Steps
1. **Clone and map**: `git log --oneline`, file sizes, stars/issues via the GitHub API. Read README and the top-level report fully; read the proofs that carry the headline claim (existence/main theorem and the one that gives the numbers), not every file. State in the answer which files were and were not read.
2. **Run the repo's own verifier on a clean clone in a disposable machine or container**: start it in the background (`nohup bash verify/run_all.sh > ~/run.log 2>&1 &`), then poll the log (`grep -E '^PASS|^FAIL|ALL' ~/run.log`), each poll under your tool timeout. Report the measured wall time and the machine; it will differ from the README's runtime claim. Passing the author's checker proves self-consistency only.
3. **Write a small independent check** that does not import the repo's code: recompute a quantity the repo publishes (e.g. exact small-n values with `fractions.Fraction`, canonical-form enumeration) and compare with the repo's data file and the claimed bounds. A match is real evidence; say exactly how far it reaches (small n only).
4. **Find where the proof is a recipe, not a proof**: look for steps of the form "if this finite list of inequalities holds, the claim follows" with the reduction described but not derived. That is the first place a referee looks; name it.
5. **Check the margins and the unpackaged evidence**: thin certified gaps, heuristic numbers (simulation) whose code is not in the repo, and third-party measurements that disagree with the claim.
6. **Check attribution and tone**: who actually made the conjecture being refuted (the popularizer is often not the author), titles that overclaim ("refutation"), and AI-only review being stated as review. Experts discount model-to-model approval.
7. **Check the public reaction** (replies on X, GitHub stars and issues) before predicting how people will respond.

## Answer shape
Verdict first (will they take it seriously; will they say "proved"?), then what was actually run, strengths, weak points ranked by how soon a referee hits them, and one proposed next batch of work (full proof of the key step, simulation code in repo, title/runtime wording fixes) before contacting the experts. Never count AI cross-reviews as human verification.
