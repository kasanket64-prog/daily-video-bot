# Reel Factory content engine

The daily-video-bot has three content lanes: reviewed/licensed clips from approved catalogs, original trend-inspired Shorts for teens/general audiences, and the optional original children's cartoon series. GTA VI live clipping remains a separate approved-source lane. The trend-inspired lane uses Google Trends only as a topic signal, generates fictional or hypothetical scripts, and uses Pixabay stock footage or original background cards; it never downloads arbitrary creator streams. A trending URL alone never grants reuse rights. No system can promise virality.

## Multi-category discovery

The scheduled non-live run reads the India YouTube popular chart for trend context, then matches videos against the reviewed source catalog. Catalog entries can cover games, comedy, science, film discussion, or other categories. The live-watch runs continue to use only the reviewed GTA source queue. This prevents GTA settings from blocking the general lane while keeping source rights enforced in both lanes. The system does not download or republish a newly discovered trending video unless that exact source is already in the reviewed rights catalog. If the catalog has no fresh approved match, the correct outcome is a hold and a Telegram status notice—not an unlicensed clip.

## Daily pipeline

```text
Cloudflare schedule -> SCOUT -> ANALYZE -> SELECT -> SCRIPT -> EDIT -> INSPECT
                                      -> Telegram owner approval
                                           -> Approve: publish -> LEARN -> optimize
                                           -> Reject/timeout: hold -> LEARN -> optimize
```

Cloudflare Workers + D1 handle scheduling, private state, approvals and credentials. GitHub Actions renders the media through short-lived OIDC identity. The owner's computer can stay off. Free service quotas and schedule delays apply; a quota/provider failure holds the draft and notifies the owner. These are logical roles in one scheduled workflow; a multi-agent framework is optional for the MVP.

| Role | Work | Output / gate |
|---|---|---|
| **SCOUT** | Find current topics, formats and source candidates from allowed trend feeds and approved catalogs. | URL, timestamp and available evidence. Finding a video does not grant permission to reuse it. |
| **ANALYZE** | Analyze the approved topic and factual notes for a fresh angle, audience, story arc, emotion, sound plan and CTA. | Editorial notes grounded in the fact pack. The current implementation does not inspect YouTube comments or derive retention metrics from YouTube API data. |
| **SELECT** | Apply rights, exclusions, duplicates, quality, trend context, safety, credibility and freshness checks. | Pass/hold decision with reasons. Popularity never overrides a failed hard gate. |
| **SCRIPT** | For a rights-cleared candidate with owner-reviewed factual notes and citations, Gemini writes an original English/Hindi voiceover script. | Original script constrained to supplied facts; if sources/context are absent or generation fails, hold. |
| **EDIT** | Gemini TTS generates the narration; FFmpeg mixes it with cleared source audio, crops to 9:16, and creates a hook plus timed captions. | Draft bound to a file digest. Any edit after inspection requires re-inspection. |
| **INSPECT** | Check rights, format, audio, caption spelling/timing, narration/script match, factual support, relevance, safety, duplicates, cover and attribution. | Explicit pass/fail/uncertain result. Any failed or uncertain critical check holds the draft. |
| **TELEGRAM REVIEW** | Send preview, selection rationale, source/rights notes, inspection results, and approve/reject actions. | Only the owner can decide. Approval binds to the exact file, destination and expiry; timeout means hold. |
| **PUBLISH** | Upload approved media to the owner's configured channels and track each platform separately. | Idempotent post record. Partial failures are held for recovery, not blindly retried. |
| **LEARN** | Start with Telegram approve/reject outcomes; later add owner-account analytics such as views, average watch time/retention, replays, shares, saves, comments and follows when account permissions are configured. | Dated minimal record used to improve editorial choices, without claiming a guaranteed viral score. |

## Validation and selection

### Rights: hard gate

Only use a source after the owner-reviewed catalog records the exact media, a rights-page or written-permission URL, the verified rights holder, permission to edit/create derivatives, commercial use (if desired), both intended platforms, audio/music clearance, people/likeness clearance, platform/territory limits and required credit. Accept only a verified CC0, CC BY 4.0, written-permission or public-domain record with evidence. A generic license label, public YouTube URL, trend rank or public creator account is not permission. Unknown, conflicting, NC/ND restrictions, unclear music rights or unverified public-domain claims mean **hold**. A short clip is not automatically fair use or copyright-safe. Prefer original assets or properly licensed footage/audio.

The active selector expects owner-reviewed catalog entries with `rights_type`, `license_url` (CC BY), `permission_evidence_url` (written permission), or `public_domain_evidence_url`, plus true values for `rights_owner_verified`, `editing_allowed`, `commercial_use_allowed`, `audio_cleared`, and `people_cleared`. It also requires `rights_url`, `credit`, `platforms`, 1–5 `editorial` ratings for `hook`, `payoff`, `audience_fit`, `freshness`, and `visual_quality`, `source_facts` (30–4000 characters), and 1–4 HTTPS `fact_sources`. The default destination is YouTube; set the GitHub Actions variable `SHORT_DESTINATIONS` to `youtube`, `instagram`, or `youtube,instagram` only when those destinations are actually configured. The weighted editorial score must be at least 60/100; YouTube chart position only breaks equal scores. After three recorded owner decisions in a category, approvals/rejections can adjust that category score by up to 10 points. Set the nonsecret `SHORT_BLOCKED_CREATORS` variable to a comma-separated list to extend the default Nikhil Kamath exclusion. Missing evidence fails closed. The run artifact explains the selection or why it was held.

For a selected cleared clip, the Cloudflare Worker generates a new short voiceover script using only the catalog's owner-reviewed facts and citations, then requests Gemini text-to-speech audio. GitHub receives only that generated script/audio, not the Gemini credential. The current Gemini TTS model has a free tier, but quotas/model availability can change and Google states free-tier content may be used to improve its products. Keep Gemini billing disabled for this project; on quota errors, the run should stop rather than fall back to a paid service. The TTS integration uses the documented Generate Content audio response format: [Gemini speech generation](https://ai.google.dev/gemini-api/docs/generate-content/speech-generation).

### Other checks

1. Exclude the owner's blocked creators/channels (including Nikhil Kamath), then remove exact source/media duplicates.
2. Flag similar recent hooks, story angles, categories and formats; text similarity alone cannot prove originality.
3. Check file playability, resolution, aspect ratio, duration, audio clarity, caption legibility and visual/story relevance.
4. Record trend source and date. Use chart order/raw provider fields only as allowed context; do not turn API data into unsupported derived metrics.
5. Score editorial qualities such as hook clarity, payoff, novelty, audience fit, factual support, source transparency and craft. Explain selection reasons. Comments can be disabled or manipulated; summarize only as human context and never paste them into a script.
6. Require credible sources for factual claims. Remove or hold uncertain medical, financial, political, safety and other consequential claims. Screen for hateful, sexual, violent, exploitative, misleading, privacy-invasive and child-unsafe material.
7. If no item passes, generate original alternative angles from verified facts, or hold when rights/facts are insufficient.

Save a compact private decision record: date, selected topic/source, evidence links, rights result, exclusion and duplicate results, editorial reasons, claim sources, inspection result, owner decision, platform IDs and dated analytics. YouTube API-derived source IDs used for repeat prevention are retained for at most 30 days, then removed; keep other provider data only as permitted by its current terms and retention rules.

## YouTube API constraint

YouTube API Developer Policies restrict creating new or derived data or metrics from YouTube API Data. The scout therefore keeps chart position as context and does not calculate a custom views-per-hour/virality score. Recheck current policy before expanding API use: [YouTube API Services Developer Policies](https://developers.google.com/youtube/terms/developer-policies).

## Build order

1. Keep Telegram approval and per-platform publication safeguards.
2. Require owner-reviewed rights evidence before selecting reusable footage.
3. Remove custom growth-rate ranking from YouTube API chart data.
4. Add selection rationale and a clear hold/no-candidate notification.
5. Add deeper pattern analysis only for owner-authorized material, without deriving metrics from YouTube API data or copying protected expression.
6. Expand inspection and bind approval to the inspected file digest.
7. Add optional platform analytics after the owner grants the required account permissions.

Scheduled publishing stays disabled until catalog review, a successful preview inspection, owner approval and separate YouTube/Instagram authorization checks pass.
