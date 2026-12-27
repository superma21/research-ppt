# Page reconstruction

Use a private directory per page and draft revision. Keep the original draft, brief, source assets, approved region plan and renders together. Resolve the helper relative to this skill. It uses Python, Pillow, NumPy and OpenCV. If the runtime lacks these or a session cannot supply an image file, use the same region inventory and visual checks manually and disclose missing measurements.

## RapidOCR and native PowerPoint

Keep all raw measurements on disk. Start with `python <scripts>/inspect_fit.py <report>` for OCR plans, measurements, calibration rows or history. It shows counts and the first eight exceptions. Use `--offset 8` for subsequent exceptions, `--id NAME` for details or `--all --offset 0 --limit 12` for a slice including unflagged objects. Inspect all flags and the relevant actual images. Feed full data files directly to the builder and fitters. Summaries never filter the objects being fitted or replace review.

For accessible image drafts, first run the local RapidOCR detector with the same protected slots used below. Use a new output directory for each invocation. Requires rapidocr_onnxruntime plus the image libraries above. Native calibration also requires Windows, pywin32 and Microsoft PowerPoint.

```text
python scripts/native_fit.py draft.png ocr --slot 70 180 760 580
```

Copy ocr/plan.json to plan.json. Combine its text runs with the geometry scan below, avoiding duplicates. Check the exact copy and punctuation against the approved brief. Use reviewed object IDs as PowerPoint shape names. For isolated single-line, fixed-size, unrotated native text boxes set `"adjust":true`. Set `"fit_font":true` only for uniform runs that allow size changes and have wrapping disabled. Keep protected slots locked unless a same-sized standalone picture needs translation. Keep tables, formulas, charts and grouped objects under manual review. The plan is private working data.

## Measure before authoring

For panels or containers, follow [panel reconstruction](panels.md) after reviewing the OCR and slot plan. Keep the ink measurements below for the content. Detect the container separately from its text and review the actual outline. The panel pass precedes the existing calibration and edit checks.

1. Inspect the draft alongside the brief. Record the intended frames of original plots, logos, tables, formulas and replacement artwork as protected slots. Include internal labels, exclude external captions. Repeated `--slot` arguments use **left, top, right, bottom** in original pixels with exclusive right and bottom. Example for a 1280 × 720 draft:

   ```text
   python scripts/slide_fit.py draft.png scan --slot 70 180 760 580
   ```

2. Inspect `scan/regions.png`. If RapidOCR is unavailable, start plan.json from scan/candidates.json. Merge split runs, remove noise, add missed objects, and separate adjacent lines. Keep enough clear background on all sides to measure ink. The detector finds edges, not meaning. Cross-check every line, icon and exhibit against the brief. Map unique IDs to authoring objects and source assets. Use a single box per visible text line. Example:

   ```json
   {"canvas":[1280,720],"regions":[
     {"id":"title","kind":"text","box":[40,20,810,110],"text":"实验结果","group":"heading","adjust":true},
     {"id":"plot","kind":"slot","box":[70,180,760,580],"source":"Fig. 3"},
     {"id":"rule","kind":"shape","box":[40,120,1240,145]}
   ]}
   ```

3. Run `python scripts/slide_fit.py draft.png fit --regions plan.json --font C:/Windows/Fonts/msyh.ttc` with the actual font file. Override with per-line `font` for bold or alternate faces. Read `measurements.json`. Each target's **ink** is **x, y, width, height**, distinct from the padded search box. Use it for alignment. Sampled color is advisory for single-color objects. Use `figure` only for unchanged isolated art on a clean background. Treat gradients, photos with overlaid text, low contrast and touching boundaries as visual review cases.

4. Convert draft pixels with one uniform scale to the authoring canvas, including any centered padding. For point-based typography multiply pixel size by the placed draft height in points divided by draft pixel height. Use `group_font_px` for comparable lines with a shared role after checking outliers. When copy differs or a font is missing, fit the verified text anew. Set explicit text margins and line breaks. Check baseline, wrapping and group rhythm on the render. Use original data for charts, real assets for figures and native objects for editable layers.

## Layer separation

1. Mark each illustration as a separate slot before OCR. Trace every arrow, rule, label and equation separately. Verify Greek symbols, decimal points and subscripts against the brief. For merged OCR labels, split symbols from words and set a tight, visually verified `reviewed_search` rectangle on the word region only. This overrides OCR matching, so use it only for a unique named native text box and inspect each pass.
2. Reuse the original empty background when available. Otherwise edit the draft with ImageGen to remove all foreground content, including symbols, lines, rays, shadows and reflections. Preserve dimensions and lighting. Inspect the clean plate for ghosts and compare exposed areas. If textures or gradients have shifted substantially, realign or regenerate it before extraction.
3. Mark each separable illustrative slot with `"extract":true`. All other regions exclude their boxes from extraction. Optional `polygon` is an array of [x,y] vertices in full draft pixels for touching objects. Run:

   ```text
   python scripts/layers.py draft.png plate.png plan.json assets
   ```

   Inspect each RGBA PNG and layers.json. Check soft edges, transparency, shadow cuts, arrow fragments, and leftover captions. Revise bounds for truncated edges or overlap. When text crosses an illustration, an exclusion mask leaves a hole. Recover the original illustration or isolate decorative art with ImageGen before placing it. Never synthesize missing research evidence. Preserve accurate plots, images and data from sources.
4. Use the plate as slide background, place individual PNGs at their recorded frames, and rebuild connectors, rules, labels and math as native objects. Clear all placeholder runs before inserting Office Math. Compare the rendered expression symbol by symbol. For isolated verified math, a padded slot with `"equation_ink":true,"adjust":true` measures ink and permits translation only. Keep its search area free of adjacent symbols.
5. Add `--plate plate.png` to native calibration to hide all foreground shapes temporarily in the reopened copy, render the background, re-run OCR and flag large pixel differences. Inspect verified/background.png and background.json. Check the composed slide too. Retain all source material and independent layers in the working folder.

## Compare and correct

For newly authored local PPTX files with eligible objects use this automatic loop first:

```text
python scripts/native_fit.py draft.png calibration --deck draft.pptx --plan plan.json --slide 1
```

The script exports a PowerPoint PNG, re-detects text, compares visible geometry, applies bounded adjustments to a private copy, and repeats for up to three correction passes. It retains an improved version and verifies the accepted measurements after reopening. Inspect history.json and verified/rows.json, overlay.png, diff.png and render.png. Review unmatched lines, font consistency, overflow, and neighbors visually. Compare the final text with the brief. For isolated page modules, use slide 1 and local evidence copies. Keep result.pptx in the page directory, carry it into any remaining hybrid fit, and hand off the accepted, reopened single-page version for serial assembly. For a legacy shared deck only, use result.pptx as input to the next page so prior improvements accumulate. Run final structural and exhibit checks on the last copy. If PowerPoint, matching objects or local files are unavailable, or a region is flagged, use the visual procedure below. Only report native verification for pages actually opened and checked.

1. Render the authored page. For a padded canvas, compare the occupied content area at the draft aspect ratio. Record actual slot frames from the layout in `actual_box` using draft pixel edges. Check that the real exhibit is visible and uncropped. For displaced objects use an optional `search` box around the rendered counterpart in draft coordinates. Keep nearby elements outside that box.
2. Run `python scripts/slide_fit.py draft.png pass1 --regions plan.json --render rendered.png`. Inspect `overlay.png`, `diff.png` and `measurements.json` together. Review missing ink, split lines, duplicate labels, clipping and unexpected overlaps. Check actual native text and IDs against the brief. A clean diff cannot establish editability.
3. For a confirmed match, add `move_px` to the current origin after scaling. Use `size_delta_px` to diagnose sizing. Correct the font and wrapping before moving text. Preserve image aspect ratios. Compare slots by frame and source fidelity, ignoring expected pixel differences inside replaced content. Inspect every review flag before applying offsets. If multiple objects drift together, correct the shared layout or scale first.
4. Re-render changed pages into a fresh pass directory. Compare again against the original draft. Keep the better version if a correction regresses neighboring content. Resolve persistent mismatches by refining the region or switching to a verified independent asset. Report remaining limitations. Never change correct science to reduce a visual difference.
