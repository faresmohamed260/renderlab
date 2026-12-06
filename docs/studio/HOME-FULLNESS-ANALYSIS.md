# Home fullness analysis — Higgsfield vs RenderLab

[Current status](CURRENT-STATUS.md) | [Home record](stitch/home/README.md) | [D6 competitor review](D6-COMPETITOR-REVIEW.md) | [Artifact register](CHAT-ARTIFACT-REGISTER.md)

2026-12-06. Owner: "RenderLab's home screen is empty". This is an analysis and proposal, not an approved design and not a Stitch change. Higgsfield read live at `higgsfield.ai` (public page, cookie banner left undecided). Third-party content is summarised here, not saved.

## 1. Size at a glance

| | Higgsfield home | RenderLab Home (Stitch, 2026-12-06) |
|---|---|---|
| Page height | ≈19,400px | ≈930px of content (one screen) |
| Sections | 19 titled rows + hero + promo blocks | 5 (Create, Edit, Enhance, Specialized tools, Recent work) |
| Content kind | Mostly **media rows**: videos, projects, templates | Tool shortcuts + one row of 6 thumbnails |
| Scroll | Endless discovery | Ends after the first screen |

## 2. What Higgsfield shows, top to bottom

| # | Section | Type | Fits RenderLab? |
|---|---|---|---|
| 1 | Promo carousel (4 wide media cards: launches, workshop) | Featured media | 🟡 Only as **featured apps** with real media, no promos |
| 2 | "Which AI makes the best video?" blind vote + leaderboard | Engagement | 🔴 No (no ranking or social features) |
| 3 | Cashback / pricing banner with countdown | Sales | 🔴 No (no billing, prices or credits) |
| 4 | Product tiles grid (6 tools with one-line descriptions) | Tool shortcuts | 🟢 RenderLab already has this |
| 5 | Trending | Community media | 🔴 No (no community) |
| 6 | Recommended for you | Personal shortcuts | 🟢 Yes, as **Continue / recently used apps** |
| 7 | Explore community projects | Community | 🔴 No |
| 8 | Recreate trends with Genjutsu (template row) | **Templates** | 🟢 Yes, as **Start from a template** (A6 templates exist: product-photography, image-relighting, ghost-mannequin, faithful-upscale) |
| 9 | Learn from our blog | Content | 🟡 Later, as short **how-to guides** |
| 10–11 | Contests, Hackathon | Events | 🔴 No |
| 12 | Isekai (feature-specific template row) | Templates per app | 🟢 Yes, **one row per app family** |
| 13 | Originals | Showcase | 🟡 Only with real, approved example outputs |
| 14 | New on Higgsfield | Announcements | 🟡 Only as a neutral **"Recently added apps"** row (no "New" badges) |
| 15 | Shorts studio row | Templates per app | 🟢 Same pattern as 12 |
| 16 | Made by the community | Community | 🔴 No |
| 17–19 | Claude MCP, GPU for agents, music cards | Product cross-sell | 🔴 No |
| — | Built by creators, blog again, all projects, footer | Community and SEO | 🔴 No (a small footer is fine) |

## 3. Why RenderLab feels empty

1. **One screen and done.** Higgsfield is a feed; RenderLab Home stops after the tools and six thumbnails.
2. **Only shortcuts, little media.** Higgsfield's rows are mostly media to look at; RenderLab is mostly tool cards.
3. **No "what to do next".** No continue-where-you-left-off, no templates, no work in progress.
4. **Large empty area** below Recent work and at the sides.

## 4. Proposed additions (allowed by RenderLab rules)

Sections that would fill Home without social, sales or ranking features. Existing components stay unchanged.

| Priority | Section | What it shows | Backed by |
|---|---|---|---|
| 🟢 P1 | **In progress** | Running or saving jobs, with neutral status (icon + text) | Existing job and history state |
| 🟢 P1 | **Start from a template** | Template cards per app with example media | A6 `apps/creative/<id>/template.json` |
| 🟢 P1 | **Recent work, larger** | More rows, loads on scroll like the Library | Library outputs |
| 🟡 P2 | **Continue with** | The last 3–4 apps used, with their last settings | App run history |
| 🟡 P2 | **Per-app template rows** | "Product photography ideas", "Relighting looks" | A6 templates |
| 🟡 P2 | **Featured apps band** | 3–4 wide media cards at the top (like Higgsfield row 1) | App catalog |
| ⚪ P3 | **Guides** | Short how-to cards | Docs content (later) |

Never: votes, leaderboards, likes or view counts, prices, credits, countdowns, community feeds, "New" badges, colored tags.

## 5. Owner choice and Stitch prompt (2026-12-06)

Owner chose **P1 and P2**. The owner runs the following prompt in Stitch; Claude reviews the result only for consistency, missing sections and unchanged existing components.

```
Add sections to the RenderLab Home screen. Keep every existing section and component exactly as it is (same behavior, same overlays, same hover details); only add new sections and restore the three broken Recent work images (ceramic vase, navy jacket, sports car headlight). You have creative freedom for the new sections, consistent with the current style.

Add:
1. Featured apps (top, before Create): 3–4 wide media cards for RenderLab apps, no promotions.
2. In progress (after Featured): running or saving jobs with app name, small preview or placeholder, neutral grey status with icon + text (Running, Saving), and an Open action.
3. Continue with: the last 3–4 apps used, showing the last settings in short text, with a Continue action.
4. Start from a template: template cards with example image, template name and app name (Product Photography, Image Relighting, Ghost Mannequin, Faithful Upscale).
5. Template rows per app: e.g. "Product photography ideas" and "Relighting looks", each a horizontal row of template cards with See all.
6. Recent work: make it larger, several rows in a masonry/grid that keeps loading on scroll (no Load more button), with Open Library.

Rules: dark only, true black background, Inter, cyan #22D3EE only for primary actions, focus and selection. No colored tags or badges, no "New" badges, likes, view counts, votes, prices, credits, countdowns or community content.
```


## 6. Constraints

- Example media must be clearly illustrative until real RenderLab outputs replace them (D5: no fabricated outputs presented as real).
- Template rows need a catalog read path in the future studio; no production work is authorised now.
- Changes go to Stitch as an owner-run prompt; Claude does not hand-edit Stitch HTML.
