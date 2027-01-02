# Bug Hunt Report — prefaces_gst

**Date:** 02-01-2027  
**Repo:** prefaces_gst  
**Reporter:** OpenCode agent  
**Elapsed:** ~25 minutes

---

## Executive Summary

Four bugs were identified in the `prefaces_gst` repository during a static code review of `prefaces/build_combined.py`. The most critical bug causes **data loss** — the YAML front matter metadata (source scan, page title, volume) is not parsed from individual page files, resulting in broken output with empty source links and missing page titles in the combined `gstpref_all.en.md` and `gstpref_all.ru.md` files.

---

## Findings

### Bug 1 — `split()` function fails to parse YAML front matter (HIGH)

**File:** `prefaces/build_combined.py`, lines 11–23  
**Impact:** Data loss — source metadata missing from combined output; YAML block appears in wrong position

**The Bug:** The `split()` function is designed to drop the YAML front matter block (between `---` delimiters) and the first H1 heading, returning `(meta, body)`. However, it checks `L[0].strip()=='---'` to detect the YAML block start. Individual page files all begin with a `_Created: DD-MM-YYYY · Last updated: DD-MM-YYYY` marker line **before** the `---` YAML delimiter:

```
_Created: 23-07-2026 · Last updated: 05-09-2026_
---
source_scan: gst_Page_001_Image_0001.png
source_page: Title
volume: 1
source_url: ...
---
```

Since `L[0]` is `_Created:...` (not `---`), the YAML parsing `if` block is **skipped entirely**. The function then returns `meta={}` and the entire file content as `txt`.

**Evidence:** After running `build_combined.py`, the generated `gstpref_all.en.md` shows:
- `[Page 01 —  (vol. ?)]` — title empty, volume defaulted to `?`
- `<sub>Source (scan): []()</sub>` — source link completely empty
- The original YAML block (`source_scan`, `source_page`, `volume`, `source_url`) appears verbatim in the output body, where it shouldn't appear at all

**Fix:** The `split()` function must first skip the `_Created:` marker line (if present), then parse the YAML block between `---` delimiters, then skip the first H1 heading.

---

### Bug 2 — `re.search` without None check in page number extraction (HIGH)

**File:** `prefaces/build_combined.py`, line 31  
**Impact:** Potential crash (`AttributeError`) if a page file doesn't match the expected naming pattern

**The Bug:** 
```python
nn=re.search(r'(\d\d)\.md$', de).group(1)
```

If `re.search` returns `None` (no match), calling `.group(1)` raises `AttributeError: 'NoneType' object has no attribute 'group'`. This would happen if a page file is named differently (e.g., `gstpref1.md` instead of `gstpref01.md`).

**Current state:** All 8 page files follow the `gstprefNN.md` pattern with exactly 2-digit numbers, so the bug has not triggered. However, it is a latent bug — adding a file with a different naming convention would cause a crash.

**Fix:** Add a None check, e.g.:
```python
m = re.search(r'(\d\d)\.md$', de)
nn = m.group(1) if m else '?'
```

---

### Bug 3 — Heading promotion regex accidentally promotes all headings by one level (MEDIUM)

**File:** `prefaces/build_combined.py`, line 37  
**Impact:** Alters heading structure in the combined output; may cause accessibility and formatting issues

**The Bug:**
```python
txt=re.sub(r'(?m)^(#{1,5})(\s)', r'#\1\2', txt)
```

This regex replaces `(?m)^(#{1,5})(\s)` with `#\1\2`. The replacement prepends a literal `#` before the captured heading markers. Tracing through:
- Input `# Heading` → `\1`=`#`, `\2`=` ` → replacement `#`+`#`+` ` = `## Heading`
- Input `## Heading` → `\1`=`##`, `\2`=` ` → replacement `#`+`##`+` ` = `### Heading`
- Input `### Heading` → `\1`=`###`, `\2`=` ` → replacement `#`+`###`+` ` = `#### Heading`

**Result:** Every heading level is promoted by one (e.g., `# ` becomes `## `, `## ` becomes `### `). This changes the document structure and could break the intended table of contents hierarchy.

**Note:** This bug may not be visible in the current output because the individual page files (`gstpref01.md` etc.) do not contain `# ` headings in their body text — the headings are at the top level of the file structure, not within the body that the regex operates on. However, if the regex were applied to text containing `# ` headings, it would promote them.

**Fix:** If the intention is to normalize heading formatting without changing levels, the regex should be removed or rewritten. If the intention is to strip existing `# ` prefixes (e.g., from OCR artifacts), a different approach is needed.

---

### Bug 4 — Assumptions about file naming patterns (LOW)

**File:** `prefaces/build_combined.py`, lines 26, 31  
**Impact:** May cause errors or missing files if the repo is extended with differently-named preface pages

**The Bugs:**
- **Line 26:** `pages = sorted(glob.glob(os.path.join(HERE, f'{CODE}pref[0-9][0-9].md')))` — the glob pattern requires exactly 2-digit numbers (`[0-9][0-9]`). Files like `gstpref1.md` or `gstpref100.md` would not be picked up.
- **Line 31:** `nn=re.search(r'(\d\d)\.md$', de).group(1)` — same 2-digit assumption for extracting the page number.

**Fix:** Broaden the pattern if single-digit or 3+ digit page numbers are possible, e.g., `f'{CODE}pref*.md'` and `re.search(r'(\d+)\.md$', de)`.

---

## Remediation Plan

| Priority | Bug | Fix Location | Estimated Effort |
|----------|-----|-------------|-----------------|
| 1 | `split()` YAML parsing failure | `prefaces/build_combined.py:11-23` | 5 min |
| 2 | `re.search` None check | `prefaces/build_combined.py:31` | 2 min |
| 3 | Heading promotion regex | `prefaces/build_combined.py:37` | 5 min |
| 4 | File naming pattern assumptions | `prefaces/build_combined.py:26,31` | 3 min |

**Total:** ~20 min

---

## Verification

After fixing, run:
```bash
python3 prefaces/build_combined.py
```

And verify:
- `gstpref_all.en.md` has proper page titles (e.g., "Page 01 — Title (vol. 1)") 
- Source links are correctly populated: `<sub>Source (scan): [gst_Page_001_Image_0001.png](https://...)</sub>`
- No YAML block appears in the body of each page entry
- Page numbers in the Contents section are correct
- Same for `gstpref_all.ru.md` with Russian content

---

## Changelog Entry

```diff
## [0.1.1] - 2027-01-02
### Fixed
- Fix split() YAML front-matter parsing: skip _Created: marker before --- delimiters
- Add None guard for re.search page-number extraction
- Fix heading promotion regex that was promoting all headings by one level
- Broaden file-naming glob patterns to accept single-digit and 3+ digit page numbers
```