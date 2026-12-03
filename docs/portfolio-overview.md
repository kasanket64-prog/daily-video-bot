# System architecture

The current documented production workflow prepares eligible GTA clips and requires individual Telegram approval before publishing.

```mermaid
flowchart TD
    S[Cloudflare scheduled Worker] --> R[Render live clip service]
    S --> G[GitHub Actions rendering path]
    R --> C[Candidate clips]
    G --> C
    C --> I[Inspection]
    I --> A{Owner approval via Telegram}
    A -->|Approved| Q[Scheduled publishing]
    A -->|Rejected or absent| H[Hold]
    S --> D[(D1 workflow state)]
    Q --> Y[YouTube]
    Q --> M[Instagram when enabled]
```

## Components

| Component | Responsibility |
| --- | --- |
| cloudflare/worker.mjs | Scheduling, approval and publishing coordination |
| cloudflare/schema.sql | Workflow persistence schema |
| live_service.py and gta_live.py | Live clip service and discovery workflow |
| gta_batch.py and render.py | Batch and media-processing paths |
| short_selection.py and short_candidates.py | Candidate selection |
| .github/workflows/check.yml | Python and Node regression checks |
| GTA_SETUP.md | Current operational configuration |
| CONTENT_ENGINE.md | Broader content-engine design, including planned capabilities |

## Trust and deployment boundaries

Provider credentials must stay outside Git. A public stream URL is not reuse permission. Inspection and individual approval are required before the current workflow publishes. Platform-specific states and eligibility must be respected. Instagram is disabled in the checked configuration. Campaign enrollment and submission remain manual.

Cloudflare, Render and GitHub Actions are separate services with independent quotas and availability. Neither continuous coverage nor earnings are guaranteed.

## Verification and release gates

Run offline regression tests without publishing, verify permission records and deployment settings, and test provider integrations only with authorized accounts and media. Distinguish the current GTA workflow from the broader planned content engine. See [setup](../GTA_SETUP.md) and [content engine](../CONTENT_ENGINE.md). No new runtime or publishing test is claimed here.
