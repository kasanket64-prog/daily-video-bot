# Multi-category content expansion

This document scopes expansion beyond GTA VI. It is a product and implementation plan, not a claim that these sources are already enabled.

## Content lanes

| Lane | Discovery source | Reuse gate | Editorial treatment |
|---|---|---|---|
| Gaming | Twitch categories and creator feeds for multiple games | Creator/campaign permission must cover downloading, editing, and the destination platform | Rank for a clear unusual moment, understandable context, original audio, and complete payoff |
| Comedy | Original skits, or opted-in creators' public clips | Use original material, a license, or explicit creator permission | Preserve context; add original framing/commentary; reject demeaning, misleading, or unsafe edits |
| Movies | A catalog of public-domain or licensed footage | Verify the rights record, territory, commercial use, editing, music, and platform scope | Make an original review, explanation, or analysis; do not publish bare scene compilations |

A platform's clip button or public video URL does not by itself grant the rights needed to download, edit, and repost content elsewhere. Campaign enrollment can establish a limited permission only for the source, formats, platforms, and dates stated in that campaign.

## Shared pipeline

Every candidate should carry a lane, source ID, creator or rights owner, evidence URL, permitted platforms, attribution, and any restrictions. The system should:

1. Discover candidates only from configured lanes and cleared sources.
2. Deduplicate against the history for that lane and source.
3. Score freshness, hook, context, payoff, audio/visual quality, and audience fit with lane-specific rules.
4. Create original editorial framing and a truthful title, cover, and description.
5. Inspect the final export with lane-specific checks before asking for approval.
6. Send one Telegram approval message per video, showing its lane and source.
7. Publish only after approval, then track each platform result and performance by lane.

A lane with no cleared sources should report that state and continue searching; it must not silently fall back to unreviewed uploads.

## Rollout

1. Add the lane and rights fields to candidate metadata and history.
2. Expand gaming discovery to configured Twitch game categories while keeping creator-level permission checks.
3. Add a rights-cleared comedy source catalog and original-sketch option.
4. Add a separate public-domain/licensed movie catalog; require rights evidence before selection.
5. Add lane-aware scoring, inspection prompts, Telegram labeling, and per-lane analytics.
6. Start with a small number of cleared sources per lane. Compare retention, completion, shares, and follows before increasing volume.

Keep the existing approval and upload behavior shared. Do not claim virality or guaranteed reach. Copyright permission and YouTube monetization eligibility are separate checks; clips need substantial original commentary or analysis and must not be repetitive or minimally edited.
