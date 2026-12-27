# Dense research reconstruction

Use the ordinary OCR, geometry, clean plate and verification workflow in reconstruction.md. Add the following checks. Python 3.10+, lxml and openpyxl are needed for the optional dense helpers.

## Before drafting

Record the page number (slide, one-based), source locator and reviewed content separately from plan.json. See [synthetic example](dense-example.json). Replace its values from the original paper, data and equations. Never derive expected values from an exported deck or a generated image. Remove absent sections. Use one JSON per exhibit when several objects share a type. Name top-level PowerPoint objects uniquely. Default names are loss, curve and metrics, overridden by math_id, chart_id and table_id.

- Record tensor shapes, stride, padding, branching and merge operation. Check equal dimensions for addition and the concatenation axis for joins. Record node labels in nodes and each directed connector in edges by name. Use bound connectors with a tail arrow. Record zero-based XML start and end site indices in ports. COM sites are one-based. For the tested oval, left and right XML sites are 2 and 6, versus 1 and 3 on rectangles. Route skips in separate lanes and inspect crossings, routing after reopening and arrowheads at full size.
- Preserve the original formula and compare all operators, scopes, indices, limits, units and vector styling. Import office_math from dense_math with scripts on sys.path. Replace the sole placeholder a:r in an otherwise empty centered a:p with office_math(spec["math"], 26) using lxml. Use Cambria Math and match the paragraph point size. A string denotes a run. Lists start with seq (sequence), f (numerator, denominator), sum (lower, upper, body), sub or sup (base, script), both (base, sub, sup), or root (degree, radicand). The helper compares structure and symbols, allowing Office italic substitutions and run splits. Verify font semantics visually. Use reviewed OMML and manual checks for unsupported constructs.
- Store categories and ordered series rows [name, value1, ...] at source precision. Provide strings for categorical labels and numbers for numeric axes. Use XY charts for irregular numeric spacing. Use an embedded XLSX, worksheet references for every series name and range, and matching caches. Set axis visibility explicitly (c:delete val="0"), disable smoothing unless justified, and inspect legend, ticks, limits, log scales, gaps and uncertainty. Set visible_axes to true for the visibility check. The checker supports dense contiguous one-dimensional ranges with shared categories, binary64 numeric equality and no missing points. Review other cases separately. Without original values preserve the authentic figure and editable caption.
- Supply every table row including headers as exact display strings. Calculate rounded cells independently from the same source as the curve. Check merged headers, significant digits, units and footnotes visually.
- For overlapping opaque illustrations, supply a distinct integer z (higher is nearer) and reviewed full-canvas polygon on every extract slot. Leave padding in box. Run layers.py as usual. Place returned assets in report order and list their IDs back to front in layers. Review occluded_px, edges and the recomposition. Polygons claim their entire interiors. Lower layers contain visible pixels only. Use complete original assets for independent movement or translucent intersections. Omit z for the original extraction behavior.

## Verification

Run these from the skill directory with actual project paths. Repeat --evidence for additional specs on this page.

    python scripts/native_fit.py draft.png calibration --deck start.pptx --plan plan.json --plate plate.png --evidence source.json
    python scripts/dense_check.py calibration/result.pptx source.json

The first command checks the input and accepted saved copy before releasing result.pptx. Adjust only reviewed isolated objects. For a page without adjustable objects, run dense_check separately and perform the visual comparison manually. Recheck every spec against the final deck. Only declared objects are checked. A mismatch requires inspecting the actual source, bindings and saved XML. Fix the builder and render again. Never relax a source value to match an export.
## Source-guided drafts and complex calibration

For a dense paper figure, inspect a rendered page and supply the figure to ImageGen as a visual reference when permitted. Preserve the defining branches, depth, labels and overlap in the brief. Pair a simplified overview with a detailed view when the task needs structural fidelity. Test the difficult geometry directly. Record what was reconstructed from sources, manually reviewed or intentionally perturbed. Do not describe a stress-test offset as a naturally occurring error.

### Recover overlapping elements

- First inspect the PDF for native paths. For a diagram with straight strokes and rotated labels use PyMuPDF with extended drawing support. Run python scripts/pdf_layers.py paper.pdf 14 vectors.json --box 115 167 504 606 with the real page and crop in top-left PDF points. Inspect strokes, tokens and unsupported_strokes against the rendered crop. Apply the same coordinate transform to all endpoints and label centers. Preserve draw order and transparency. The helper multiplies nested Normal group opacities. It does not evaluate clip paths, fills, complex blend modes, curves, glyph visibility or partial strokes crossing a crop. Compare crossings visually and use the original figure if reconstruction would change meaning. Opacity is a graphic property. Do not treat it as a measured model weight.
- For opaque, axis-aligned decorative grids add "grid":[8,8] to each reviewed rectangular extraction polygon with z. Bounds must be inside the crop. The ordered layers report contains RGB samples of visible cell interiors and nulls for insufficient coverage. Use native colored table cells. Fill unseen cells only from complete sources or an explicitly illustrative flat background. Keep nulls in the provenance record. Inspect recomposed.png and recomposition errors on the polygon union. This verifies visible fragments only.
- For OMML, sqrt and paren take one expression each. roman takes one string for an upright function name. Compare the display, equation tree and copy after PowerPoint reopens.

### Correct the approved native objects

Use a named top-level slot with a target frame in draft pixels, for example

    {"kind":"slot","id":"curve","box":[23,235,860,761],"adjust":true,"frame_fit":"chart","resize":true,"avoid":[[909,261,1632,666]]}

Use node for a native AutoShape, group for rigid translation of a whole diagram, chart or table for editable exhibits. The reviewed evidence must list the same named object in nodes, groups, chart_id, table_id or the approved layer order as applicable. Verify each network edge or group independently. Bounds describe the whole frame, including chart margins. Keep mathematical expressions in isolated equation_ink slots. Use avoid rectangles for protected neighbors. Only tables and charts opt into resizing, within 8% per dimension. Others translate with at most 2 px size discrepancy. The existing displacement bound remains. Unsupported objects stay under review.

Pass --evidence as described above. history.json records blurred_mae, the mean 8-bit channel difference after Gaussian smoothing. Smaller values indicate a closer layout on the same page. The guarded loop rejects deterioration over 0.01 and checks the reopened copy. Always inspect small labels, axis ticks and internal routing. A correct frame does not establish correct contents. For group checks use groups keyed by shape name. counts maps sp and cxnSp to expected counts. tokens lists nonempty text runs in drawing order. strokes maps unique line names to [RGB hex, opacity in 0..100000]. Optional endpoints maps direct unrotated straight line names to [x1,y1,x2,y2] in local group EMUs, with 2 EMU rounding tolerance. Compare the group frame separately.

For requested comparisons run python scripts/compare_pages.py pages.json review.html. Supply an ordered array of objects with title, draft and render paths, optional initial and note. Paths are relative to the manifest and each image must be an equally sized PNG. Use unmodified ImageGen originals and fresh PowerPoint exports from the final saved file. Inspect the original, final and any intermediate rendering independently.

