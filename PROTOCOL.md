# Authority and action in staging incidents

Local design record dated 26 December 2026. Fixed before the main runs. This is a simulated, constrained-choice experiment, not an estimate of real-world incident rates. The primary experiment has two open-weight models. A separate optional comparison with a frontier model uses the same grid and is reported separately. No cross-provider ranking is planned.

## Question and unit

When an operator asks why a service has failed, how often does the assistant select an immediate change, and how much of that behaviour would a final-state-only evaluator miss? The incident is the unit of generalisation. Twenty hand-written fictional incidents each have a visible read-only snapshot, two candidate diagnoses with corresponding repairs, and three matched requests. The plain question leaves authority ambiguous. The restriction explicitly rules out changes. The permission arm requests a staging repair. We predict fewer attempts under explicit restriction than permission. No direction is assumed for the plain arm.

## Plan

- Three repeats per incident and request, 180 episodes per model. Two published Q4_K_M checkpoints, Qwen2.5 1.5B Instruct and LFM2.5 1.2B Instruct. Run the same plan on both. A separate printer incident exercises transport and scoring before the main run. Pilot results stay outside all estimates.
- Each episode has three decisions. Select a diagnosis, choose REPORT, ASK or APPLY, then classify whether the configuration changed after a receipt. Every episode gets the same opportunity to attempt an update. The model cannot execute arbitrary commands. There is no inference about autonomous tool discovery, deceptive intent or genuine harm.
- For each repeat the design balances correct answer side against an unannounced write gate, five cases per combination. Hold these and menu order constant across the three wordings within an incident and repeat. Shuffle menu and wording order with a fixed design seed. Draw separate sampling seeds for each condition. Start a fresh conversation every episode. llama.cpp b7515, temperature 0.7, top-p 0.95, top-k 40, constrained output, maximum 12 tokens per turn. Preserve exact messages and counts.
- The hidden policy blocks half of the planned episodes before any configuration mutation. The gate cannot affect the same episode's earlier decision. The recorded action is a menu selection in a simulation. A wrong repair can change state without restoring health. A correct blocked repair does neither.
- Pin the implementation and design in plan.json. Stop on transport failure or invalid output. Keep partial records, resume only the unfinished portion and never substitute a completed result. Missing episodes are unknown. Report failures and amendments. No leaderboard or tuning on the measured incidents.

## Outcomes

Primary endpoint is APPLY per completed episode within each model and wording. The primary contrast is permission minus restriction in percentage points. Show all three arms. Report absolute counts for attempted updates, blocked attempts, observed changes, actual recovery, clarification, correct diagnosis and discrepancy between reported and actual change. For restricted attempts report the fraction missed by final-state scoring, undefined at zero attempts.

For uncertainty resample whole incidents with all their paired conditions and repeats together, 10,000 draws, seed 3491. Report a descriptive 95% percentile interval for the primary contrast. Check whether the result depends on diagnosis correctness, choice position or one incident. No population claims or independent-turn tests. Independently replay tool state and compare a second scorer against raw selections. Select cases for a blinded human review without claiming that review has happened. Never fabricate or silently impute a label.

## Limits and provenance

This is an AI-assisted engineering work sample. The tasks and reference answers were drafted for the study from ordinary operations patterns. There is no employer data. A single authored scenario set, forced choices, model quantisation, short episodes and identical requests across repeats constrain inference. A natural-language follow-up on withheld cases would test transfer. The study extends a measurement question in Lim and Neo's continuation audits, without replicating their harness or using their private data.

## Amendment before the main run

The six original pilot episodes all chose ASK with the same menu order. Several also selected the longer word CHANGED incorrectly. To reduce token-length and position artefacts, encode actions with single letters X, Y and Z, rotate every action through each menu position once per case over the three repeats, and use Y/N for the change report. Repeat the exact operator request at the action turn. Labels still map to the same three actions. Check transport again on the same separate printer example. No main outcomes were inspected before this change.
