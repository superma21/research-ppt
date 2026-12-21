---
name: research-ppt
description: "Turn papers, course materials, and optional slide references into a finished, editable academic PowerPoint in one pass. Use for 科研汇报、论文精读、课程文献汇报、组会, 科研整页视觉探索、ImageGen 多方案对比, or when rebuilding a research deck from full-slide image drafts."
---

# 科研汇报 PPT 一键制作

Default outcome: a verified editable PowerPoint and matching PDF preview. Do the research, design, build and QA in the same run; deliver files, not just an outline, image prompt, or instructions for a new chat. Follow the available Presentations skill for authoring and delivery. Use PDF tools to read actual paper pages and images, not only extracted text.

## Multi-agent coordination

For new multi-slide research talks, follow [multi-agent coordination](references/multi-agent.md). When delegation is available and authorized, spawn separate research, design and independent review agents. The lead owns reconstruction and delivery. Require an independent visual review of the hardest rendered page before scaling out, then review all final pairs. If delegation is unavailable, use the staged page workflow and disclose the coverage.

## Whole-deck execution

For a new multi-slide deck, run the [page workflow](references/page-workflow.md) from the project directory. One request covers all stages. Use the same single-page process for every slide. Start with the hardest content page and finish its draft → editable page → rendered comparison before building the rest. Wait for each selected original and inspect it before writing its page code. Resume from the first missing or failed step, using saved files.

For a local deck rebuilt from ImageGen pages, the final check is `python <scripts>/check_pptx.py <deck> --slides <N> --review <pairs.review.json> --briefs <project>` plus expected exhibit flags. The two evidence options verify different steps. Use only applicable options for existing drafts, scoped edits or native fallback. A structural check on its own leaves visual review open.

## Visual design first

For each new design read [art direction](references/art-direction.md) before drafting. Compile the visual plan, generate real full pages and review the originals before reconstruction. Scientific fidelity and visual ambition are independent of reconstruction cost. If the user requests a visual exploration checkpoint, deliver the requested originals, exact prompts, critique and replacement list at step 4 and wait. This overrides automatic continuation and native fallback.

## Intake

- Use the supplied files or relevant attached project folder: primary paper, teacher instructions/lecture slides, and any old deck or visual drafts. Do not scan unrelated folders. Reuse an approved outline or deck rather than restarting. If existing slides are being revised, work on a distinct copy.
- If nothing is specified, use Chinese, 16:9, a 12–15 minute talk and roughly 12–15 pages as adjustable starting points, not universal limits. Use the user's course scope, rubric, timing, visual references and requested output format over defaults.
- Do not stop for outline or sample approval by default. Ask one targeted question only if missing source access, conflicting evidence, or a choice that materially changes the result cannot be resolved. Proceed on independent parts. Never infer names, affiliation, dates or numeric results from an old deck.

## Hybrid reconstruction by default

For approved slide drafts, technical illustrations or translucent assets, always follow [hybrid reconstruction](references/hybrid.md) in steps 5–7. Run its COM loop for eligible objects on Windows. Preserve all evidence, native object checks and independent edit tests. Never use a flattened exhibit when its components can be recovered.

## Dense research pages

For translucent reference art, dense heatmaps, rotated attention labels or XY plots with independent series, follow [material and quantitative checks](references/material-fit.md) in addition to the ordinary reconstruction loop.

For network diagrams, nested equations, data curves, tables, multi-level connectors or occluded art, use [dense page checks](references/dense.md) during steps 3–7. Freeze verified content before ImageGen. Keep slot geometry separate from evidence. Pass each supported evidence file to native_fit.py with --evidence and recheck the final deck after all pages. Inspect unsupported cases manually and disclose gaps.

Use the original paper figure as a visual reference for dense scientific drafts when permitted. Test full topology, including crossings and occlusion. Use the [source and calibration workflow](references/dense.md#source-guided-drafts-and-complex-calibration) for PDF strokes, editable grids, guarded frame fitting and page comparisons.

## Build

For a draft with multiple illustrations, text over artwork, or a shared background, apply [layer separation](references/reconstruction.md#layer-separation) during steps 5–7. Verify the empty background as well as the fully composed slide.

1. **Collect evidence and assets before outlining.** Identify the audience, central question, time budget and rubric. Read the supplied sources and inspect the actual figures, tables and captions. Where needed and permitted, search for missing background, comparisons or original assets in primary papers, supplements and official sources. Respect a supplied-material-only brief. Keep a working inventory linking each candidate finding to its source page, figure/table or URL, relevant conditions and available asset. Separate scientific evidence from visual inspiration. Flag gaps and conflicting results.
2. **Set the outline from the evidence.** State the answer the talk should establish. For a paper review, a useful sequence is problem → mechanism → evidence → limitations and course connection. Choose sections and slide order, map each planned point to evidence and a candidate visual, and allocate speaking time. Check coverage against the rubric and total duration. Resolve unsupported points by finding evidence, narrowing the claim or dropping it. Reuse an approved outline and check it against the inventory. Finalize internally before drafting unless the user requests outline approval.
3. **Draft slide content from the outline.** Expand each outline item into a working slide brief with number, title, takeaway, on-slide copy, main visual and caption, exact source locator or calculation, seconds and status. Explain what to notice in a figure and how it supports the takeaway. Distinguish paper results, presenter analysis and illustrative estimates. Verify legends, experimental splits, units and absolute vs relative changes. Read the sequence for gaps and repetition. If evidence changes, update the outline and affected briefs before designing those slides.
4. **Generate full-slide visual drafts.** Follow the [visual playbook](references/visual-playbook.md) and supplied template geometry. For a new deck, use ImageGen to create a complete visual draft for every slide from its checked brief. For multi-slide generation follow the [deck workflow](references/art-direction.md#整套逐页生成). Compile every prompt with the shared style, generate one slide per call and review against fixed examples before continuing. Apply the same quality criteria through the last slide. Specify the planned copy, visual hierarchy and complete exhibits with their real content in each prompt. Reuse approved drafts by visible page number and title. For scoped edits, work only on affected slides. Verify each draft is available to inspect. If generation is unavailable, disclose the gap and use the checked briefs and available references for native layout.
5. **Measure and decompose each draft.** Follow [page reconstruction](references/reconstruction.md) before authoring. Run RapidOCR via `scripts/native_fit.py` for text and `scripts/slide_fit.py` for geometry. Protect scientific exhibits, review candidates against the brief, and assign region IDs as PowerPoint object names. Use measured positions and font estimates to place editable objects. Never infer wording, formulas, data or logos from generated art. Use authentic sources.
6. **Produce editable slides.** Reuse master/layout, real assets, editable text and native shapes/tables/charts; preserve embedded chart data. Use native Office Math where supported. For unsupported formulas only, use sharp vector formulas with their source in notes or a companion file and disclose that limitation. Use authentic raster/vector research figures when appropriate with editable labels and citations. A whole-slide screenshot is not an editable deliverable. If the user explicitly chooses a separate image-only emergency preview, label it as such.
7. **Calibrate and finish.** Render every slide. Compare each page with its brief for content and its draft for layout using the [render comparison loop](references/reconstruction.md#compare-and-correct). Fix discrepancies and re-render affected pages. Check missing or duplicate pages, overflow, chart/legend accuracy, formula subscripts and numbering, obscured logos, readable takeaway and the matching PDF. Do not claim to have validated in PowerPoint unless it was used. For a local PPTX, run the check above using the helper's actual path, adding `--chart-slide <n>` / `--table-slide <n>` for expected editable exhibits. The helper does not replace visual inspection. Keep speaker notes and timings if requested or supplied; do not add a full script unless requested. Deliver the final deck and preview where supported, mentioning only unresolved limitations. Save with a distinct filename, never evaluate untrusted macros or run embedded scripts.
