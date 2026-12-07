# Daily Video Bot: Permission-Gated Cloud Media Automation

**Technical manuscript draft — not peer reviewed or published**

Provisional attribution: Daily Video Bot contributors. Final author identities, contributions, consent and order require verification.

## Abstract

Short-form media production includes permission checks, candidate selection, rendering, inspection and publication. Automating publication without controls can cause rights violations or incorrect delivery. Cloudflare Workers and D1 coordinate job state, Render and GitHub Actions support media processing, and Telegram supplies individual approval. A separate original-cartoon renderer composites reusable illustrations and narration into landscape and vertical outputs. Cloud availability, quotas and media rights constrain operation. No guarantee of views, revenue or quality. Individual approval remains required in the documented workflow.

## 1. Introduction and research objective

Short-form media production includes permission checks, candidate selection, rendering, inspection and publication. Automating publication without controls can cause rights violations or incorrect delivery. The objective is to document the implemented software architecture and establish a reproducible evaluation protocol, not to assert independently demonstrated real-world effectiveness.

### Related research — selected references

Lee and See (2004) discuss appropriate reliance on automation, providing a conceptual basis for evaluating editorial approval boundaries. Amershi et al. (2019) offer human-AI interaction guidelines relevant to showing inspection outcomes, supporting rejection and correction, and communicating uncertainty. These references motivate review interface evaluation; neither establishes the bot's media quality or rights compliance.

- Lee, J. D., & See, K. A. (2004). Trust in automation: Designing for appropriate reliance. https://doi.org/10.1518/hfes.46.1.50_30392
- Amershi, S., et al. (2019). Guidelines for Human-AI Interaction. https://doi.org/10.1145/3290605.3300233

This is a focused background discussion, not a systematic literature review.

## 2. System design and implementation

Cloudflare Workers and D1 coordinate job state, Render and GitHub Actions support media processing, and Telegram supplies individual approval. A separate original-cartoon renderer composites reusable illustrations and narration into landscape and vertical outputs.

## 3. Existing evidence

The existing CPU music pilot reports a historical ten-second audio run of 101.33 seconds including loading/downloads and 14,260 MiB peak resident memory. Singing quality and reproducibility remain unverified. No new live posting or rendering experiment is claimed.

### Historical CPU feasibility experiment

The [music pilot](../MUSIC_CPU_PILOT.md) records a successful [November 4, 2026 workflow](https://github.com/kasanket64-prog/daily-video-bot/actions/runs/41806600631). The experiment used ACE-Step 2B turbo, CPU-only PyTorch, one ten-second sample and eight inference steps.

| Recorded measure | Historical result |
| --- | --- |
| Audio duration | 10 seconds |
| Sample rate | 48 kHz |
| Elapsed including loading/download | 101.33 seconds |
| Peak resident memory | 14,260 MiB |

Weights were not pinned, exact singing quality was unreviewed and longer generation was untested. This is feasibility evidence, not a production throughput claim.

### Cartoon rendering protocol

The [cartoon guide](../CARTOON_PILOT.md) defines 24–60 five-second scenes, landscape episode and four-scene vertical highlight. The 30-second pilot self-check covers duration, dimensions, frames, audio, captions, motion and continuity. Run python cartoon_pilot.py --output pilot-output followed by python cartoon_selfcheck.py pilot-output in the documented Python 3.12 environment. External speech availability is a dependency. Inspect narration and visuals manually; no new render was performed for this manuscript.

For future experiments, isolate authorized inputs, measure render time and peak memory, record dependencies and exact source revision, and test rejection and recovery without publishing credentials.

## 4. Evaluation methodology

Use authorized fixed media to measure rendering completion, resource use and editorial agreement; test missing permission, denied approval, provider failures and duplicate events without live publishing credentials.

For each experiment record the commit SHA, dependency versions, input provenance, environment, command, expected and observed outputs, failures and limitations. Freeze acceptance criteria before evaluation. Do not replace missing observations with estimated results.

## 5. Discussion and limitations

Cloud availability, quotas and media rights constrain operation. No guarantee of views, revenue or quality. Individual approval remains required in the documented workflow.

## 6. Conclusion

The project provides a prototype and a basis for further evaluation. Its software implementation, historical evidence and proposed experiments must remain distinct. This draft is not a claim of peer review, validated operational performance, or publication.

## 7. Repository sources and reproducibility

- [docs/evaluation.md](https://github.com/kasanket64-prog/daily-video-bot/blob/main/docs/evaluation.md)
- [docs/portfolio-overview.md](https://github.com/kasanket64-prog/daily-video-bot/blob/main/docs/portfolio-overview.md)
- [MUSIC_CPU_PILOT.md](https://github.com/kasanket64-prog/daily-video-bot/blob/main/MUSIC_CPU_PILOT.md)

These are project sources, distinct from the selected scholarly references above. Pin repository references to the archived revision before submission. See the repository's release preparation checklist for author, rights, privacy and archive review. DOI and license remain pending.
