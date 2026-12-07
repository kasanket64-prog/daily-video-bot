# (Project) Daily Video Bot — Content Automation

[![README views](https://hits.sh/github.com/kasanket64-prog/daily-video-bot.svg?label=README%20views)](https://hits.sh/github.com/kasanket64-prog/daily-video-bot/)

<sub>Third-party README hit counter; not GitHub unique visitors or historical traffic.</sub>

[![Regression checks](https://github.com/kasanket64-prog/daily-video-bot/actions/workflows/check.yml/badge.svg?branch=main)](https://github.com/kasanket64-prog/daily-video-bot/actions/workflows/check.yml)
[![Dependency audit](https://github.com/kasanket64-prog/daily-video-bot/actions/workflows/dependency-audit.yml/badge.svg?branch=main)](https://github.com/kasanket64-prog/daily-video-bot/actions/workflows/dependency-audit.yml)

A cloud-based media automation system that discovers eligible video moments, creates short-form edits, checks their quality, and coordinates human-approved publishing. A separate original-cartoon pipeline generates narrated episodes and vertical highlights using reusable artwork.

**Status:** working software prototype with documented cloud workflows; live provider availability, publication success and editorial quality require separate verification.

[Operating guide](GTA_SETUP.md) · [Cartoon renderer](CARTOON_PILOT.md) · [Architecture](docs/portfolio-overview.md) · [Evaluation](docs/evaluation.md)

## Contents

- [Problem and approach](#problem-and-approach)
- [What the project contains](#what-the-project-contains)
- [How the system works](#how-the-system-works)
- [Original cartoon pipeline](#original-cartoon-pipeline)
- [Engineering decisions](#engineering-decisions)
- [Repository map](#repository-map)
- [Getting started](#getting-started)
- [Configuration and deployment](#configuration-and-deployment)
- [Testing and evidence](#testing-and-evidence)
- [Limitations and roadmap](#limitations-and-roadmap)

## Problem and approach

Preparing a short video involves more than cutting footage: source permission, scene selection, understandable audio, visual formatting, review, scheduling and platform-specific delivery all require attention. Automating these steps without explicit safeguards can publish unsuitable material, duplicate posts or reuse footage without permission.

This project separates media preparation from publication. It uses cloud orchestration to coordinate independent media workers, a persistent job record to track progress, and Telegram as the operator's review interface. Its intended user is a creator managing their own authorized content or campaign material.

## What the project contains

| Capability | Implementation and boundary |
| --- | --- |
| GTA livestream discovery | Reviewed creator feeds and optional Twitch-wide discovery; unknown creators are permission-check leads only |
| Short-form editing | Candidate selection and rendering with a footage-grounded hook, payoff, original audio and on-screen question |
| Editorial inspection | Rejects unsuitable candidates; automated inspection is not a guarantee of quality |
| Review and publication | Individual Telegram approval and scheduled delivery to configured accounts |
| Original cartoons | Story JSON, reusable 2D art, narration, landscape episode and vertical highlight; separate enablement |
| Trend-inspired content | Broader design and partial modules; see CONTENT_ENGINE.md for boundaries |
| CPU music pilot | Manual feasibility experiment, not a scheduled production feature |

## How the system works

```mermaid
flowchart TD
    S[Cloudflare scheduled Worker] --> D[Reviewed source discovery]
    D --> P{Reuse permitted?}
    P -->|No or unknown| H[Hold or permission lead]
    P -->|Yes| R[Render candidate]
    R --> I[Inspect media]
    I -->|Fail or uncertain| H
    I -->|Pass| T[Telegram preview]
    T --> A{Owner approves?}
    A -->|No or absent| H
    A -->|Yes| Q[Scheduled publishing]
    Q --> Y[YouTube]
    Q --> M[Instagram when enabled]
    S --> DB[(D1 job state)]
    Q --> DB
```

For example, the operator first confirms that a creator's campaign allows the planned edit and reposting. A scheduled check discovers a suitable moment, renders a candidate, inspects the result and sends a private preview. The operator can reject it or approve the particular video. Approval queues publication rather than immediately bypassing the schedule. After publication, campaign submission remains a manual activity.

### Runtime components

| Component | Purpose |
| --- | --- |
| Cloudflare Workers | Scheduling, coordination, account integration and approval handling |
| D1 | Persistent jobs, metadata, expiry and separate YouTube/Instagram status |
| Render live service | Source discovery and live clip processing |
| GitHub Actions | Reviewed-source and cartoon render workflows; separate regression checks |
| Python and FFmpeg/PyAV | Media processing and rendering |
| Telegram | Private previews, approval controls and operational notices |

### Job persistence

The D1 schema defines a jobs table with a job ID, run ID, status, metadata, file/message references, expiry and destination-specific states and IDs. A settings table stores named values. Separate platform states allow one destination to complete while another remains waiting. See [schema.sql](cloudflare/schema.sql). This design does not establish exactly-once delivery under every failure condition.

## Original cartoon pipeline

The Milo & Pip renderer uses original generated illustrations, not third-party cartoon footage. These are actual repository assets, not mock application screenshots.

<table><tr><td align="center"><img src="assets/cartoon/milo.png" width="160" alt="Milo bunny artwork"><br>Milo</td><td align="center"><img src="assets/cartoon/pip.png" width="160" alt="Pip bird artwork"><br>Pip</td><td align="center"><img src="assets/cartoon/garden.png" width="260" alt="Garden background artwork"><br>Garden</td></tr></table>

The story format contains 24–60 five-second scenes, producing a 2–5-minute episode and a 20-second vertical highlight. Supported actions include idle, walk, search, find, return, play and celebrate. Rendering composites sprites, expressions, camera framing and motion; narration uses Edge TTS and the soundtrack is synthesized locally. It is not a full 3D or lip-sync animation engine.

```mermaid
flowchart LR
    A[Original story JSON] --> B[Scene actions and narration]
    B --> C[2D artwork composition]
    C --> D[Landscape episode]
    C --> E[Vertical highlight]
    D --> F[Inspection and private preview]
    E --> F
```

See [artwork provenance](assets/cartoon/README.md), [sample story](examples/cartoon-story.json) and the [cartoon guide](CARTOON_PILOT.md). The cartoon enablement switch is independent of the retired fitness automation.

## Engineering decisions

| Decision | Reason and trade-off |
| --- | --- |
| Cloud orchestration | No always-on personal computer; external quotas and service availability constrain throughput |
| Human approval | Reduces accidental publication; introduces review latency |
| Permission gate before editing | Popularity does not establish reuse rights; fewer candidates may qualify |
| Destination-specific state | Partial delivery can be represented independently; recovery still needs testing |
| Original reusable art | Low-cost repeatable rendering; limited motion repertoire and visual variety |
| Offline regression tests | Exercise logic without social-account credentials; cannot validate live platform delivery |

## Repository map

| Path | Responsibility |
| --- | --- |
| cloudflare/worker.mjs | Workflow orchestration and publishing coordination |
| cloudflare/connect.mjs | Account connection logic |
| cloudflare/schema.sql | Persistent state schema |
| live_service.py, gta_live.py | Live discovery and processing |
| gta_batch.py, render.py | Batch and rendering paths |
| short_selection.py, short_candidates.py, short_render.py | Selection and short-form processing |
| cartoon_pilot.py, cartoon_cloud.py, cartoon_selfcheck.py | Cartoon rendering and checks |
| assets/cartoon/, examples/ | Original art and example inputs |
| tests/, cloudflare/*.test.mjs | Python and JavaScript regression tests |
| .github/workflows/ | Automation and engineering checks |
| third-party/ | Bundled upstream code and accompanying license notices |

## Getting started

### Run offline engineering checks

Use Python 3.11 and Node.js 22, matching the existing regression workflow. Clone the repository and use a virtual environment.

```sh
git clone https://github.com/kasanket64-prog/daily-video-bot.git
cd daily-video-bot
python -m venv .venv
# Activate the environment using your operating system's shell.
python -m pip install -r requirements-live.txt
python -m unittest discover -s tests -v
node --test cloudflare/worker.test.mjs cloudflare/connect.test.mjs
```

Do not configure live publishing credentials for these checks.

### Render a local cartoon

Use Python 3.12 or later in a separate environment. The speech endpoint requires internet access; Linux font prerequisites are documented in the cartoon guide.

```sh
python -m pip install -r requirements-cartoon.txt
python cartoon_pilot.py --output pilot-output
python cartoon_selfcheck.py pilot-output
python cartoon_pilot.py --story-json examples/cartoon-story.json --output episode-output
```

These are documented commands, not a newly performed render. Inspect the generated frames, captions and audio before sharing any output.

## Configuration and deployment

The production Worker is configured through Cloudflare Workers Builds from the main branch's cloudflare directory. Keep credentials in the relevant service's private secrets. Do not commit tokens or real authorization records.

| Nonsecret setting | Purpose |
| --- | --- |
| GTA_REELS_ENABLED | Enable GTA publishing workflow |
| LIVE_WATCH_ENABLED | Enable cloud source checks |
| LIVE_RENDER_URL | Live clip-service address |
| LIVE_CHANNEL_ID | Expected game channel identity |
| GTA_UPLOAD_GAP_SECONDS | Per-platform spacing, default 600 seconds |
| YOUTUBE_PRIVACY | Upload visibility; use private for initial authorized verification |
| INSTAGRAM_ENABLED | Keep disabled until account connection is ready |
| CARTOON_AUTOMATION_ENABLED | Separate cartoon workflow switch |

The full [GTA operating guide](GTA_SETUP.md) explains reviewed source entries, creator policies, health checks and first-run verification. Each candidate needs its own approval. GTA edits target at most 18 seconds; approved clips target the next 9 AM India-time slot, with independently paced platform uploads. Cloud delays can affect actual publication time.

## Testing and evidence

| Evidence | What it establishes |
| --- | --- |
| [Regression workflow](.github/workflows/check.yml) | Python tests, syntax checks and Node tests on supported runners |
| [Dependency audit](.github/workflows/dependency-audit.yml) | Dependency scanning within configured scope, not complete security certification |
| [Evaluation plan](docs/evaluation.md) | Proposed measurements for eligibility, editorial usefulness, reliability and recovery |
| [CPU music pilot](MUSIC_CPU_PILOT.md) | Historical feasibility result for ten seconds of audio; quality remains unreviewed |

The music pilot documents a [successful historical run](https://github.com/kasanket64-prog/daily-video-bot/actions/runs/41806600631) on November 4, 2026: 101.33 seconds including loading/downloads and 14,260 MiB peak resident memory. These are reported measurements from the existing guide, not a newly reproduced benchmark. The guide explicitly notes memory pressure, unpinned model weights and unverified singing quality.

For a live acceptance test, use authorized media and a private destination, verify the preview and approval, observe delivery status, and record the exact commit and outcome. No new publication was attempted for this README.

## Limitations and roadmap

The system cannot guarantee continuous coverage, clips per day, views or revenue. A public URL alone does not grant reuse permission. Instagram is paused in the documented operating setup; campaign enrollment and link submission remain manual. Automated inspections can miss issues. The content engine's broader roadmap is not proof of deployed autonomous multi-channel publishing.

Future engineering priorities are reproducible rendering measurements, stronger recovery tests, permission evidence review, improved original-cartoon motion and independently reviewed editorial quality. No completion dates are asserted.

## Further documentation

| Resource | Purpose |
| --- | --- |
| [Architecture](docs/portfolio-overview.md) | Component responsibilities and release gates |
| [Content engine](CONTENT_ENGINE.md) | Editorial and rights design, including proposed work |
| [Security](SECURITY.md) | Vulnerability reporting |
| [Privacy](PRIVACY.md) | Responsible data handling |
| [Contributing](CONTRIBUTING.md) | Development and review |
| [Changelog](CHANGELOG.md) | Recorded changes |

Bundled third-party code retains its accompanying licenses and notices in third-party/. A repository-wide license is not asserted here.
