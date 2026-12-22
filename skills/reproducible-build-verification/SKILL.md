---
name: reproducible-build-verification
description: "Verify reproducible document or code builds when a successful dry-run or preview command never generated outputs. Use when designing build acceptance checks or reviewing claims of successful regeneration; covers isolated real builds, output manifests and SHA-256 comparisons without modifying a reference release."
---

# Reproducible build verification

A successful parameter preview is not a successful build. A preview can validate substitutions and exit before rendering, compilation, or file generation. Its exit status says nothing about those later stages.

## Establish what actually ran

1. Read the builder branch that handles the preview or dry-run flag. Follow its control flow to the generation call.
2. Record whether it returns before generation and exactly what it validates. Do not infer behavior from the flag name alone.
3. Keep preview validation as a separate check if useful. Do not label it a reproducibility check.

For example, `python tools/build.py --dry-run` may print correct parameters even when the real renderer cannot import a dependency. The preview bypasses the failing path.

## Run the real build in isolation

1. Snapshot the reference output inventory and SHA-256 hashes, using relative paths. Keep the manifest outside the files it hashes.
2. Copy the source inputs and build configuration into a separate work directory. Record the source revision, dependency versions and actual build command.
3. Ensure the copied output directory contains no pre-existing generated artifacts. Otherwise a no-op command can appear to have regenerated the release. Keep source assets separate from generated outputs.
4. Run the full builder without preview flags. Redirect its output destination to the isolated directory; check that configuration does not still point to the reference release.
5. Require successful completion and the expected output inventory. Compare each newly generated file against its reference by relative path and SHA-256. Missing and unexpected outputs are failures, not merely hash mismatches to ignore.
6. Repeat the real build in a second clean output directory when claiming repeat-build reproducibility. Compare both generated manifests and the reference.
7. Rehash the original reference release. Its inventory and bytes must remain unchanged. Isolation protects published releases from accidental overwrite.

Two details decide whether the isolation is real:

- Take the inputs from the commit, not from the working tree: `git archive HEAD | tar -x -C <work-dir>`. A dirty
  tree smuggles uncommitted edits into the build, and the hashes then describe something nobody can reproduce.
- The exit code that counts is the check's own, not the pipeline's. `build | tee log` returns the status of `tee`;
  capture the builder's code with `set -o pipefail` or a `$?` saved right after the command, and print it in the
  evidence line.

## A "nothing changes when the flag is off" claim, checked in bytes

Check it with two versions of the generator and two artefacts, not with arguments:

1. Extract the old generator and its data from history into a temporary directory: `git show <commit>^:<path>`.
2. Generate the artefact with the old and the new version from the same data and compare the bytes and the SHA-256.
3. Positive control: with the flag on, the artefact must change; otherwise the comparison is empty.
4. Try neighbouring values of the flag (`False`, `"true"`, `1`, `"yes"`) and confirm that only the documented value turns
   the feature on.

## Interpret differences honestly

- Matching bytes demonstrate byte reproducibility for the recorded inputs and environment, not every possible machine.
- Office archives, PDFs and compiled outputs can contain variable timestamps or generated identifiers. A mismatch requires diagnosis; it is not permission to skip the comparison.
- If a documented normalization is necessary, report raw hashes as different and normalized content as equivalent. State precisely which fields were excluded. Do not call semantic equivalence byte reproducibility.
- A zero exit status without fresh expected outputs proves neither regeneration nor reproducibility.
- Android APKs: compare unsigned outputs. Narrow a difference in this order: zip entries, then `dexdump` of the
  differing DEX, then the class checksums in the D8 marker. Generated code can come out in a different order from run to
  run (for example from an annotation processor), while the release after R8 can still be byte-identical.
  Report debug and release separately.
- A full clean Android build with Kotlin in-process can exhaust Metaspace while the same failed compile task passes
  in a fresh JVM. The client log shows only InvocationTargetException; read the daemon/JVM log and set a Metaspace
  limit for such runs before calling the build non-reproducible.
- A tool on your own PATH (for example `rg`) may be missing in another user's shell; repeatable scripts use
  `grep` or check for optional tools.

## Diagnose PDF differences inside embedded fonts

Equal file sizes do not imply equal bytes. If two fresh renders of the same inputs differ, locate the first
changed PDF object before editing the HTML. If it is an embedded TrueType stream (`/FontFile2` in its font
descriptor, `/Length1` in the stream dictionary), compare the decoded streams as well as the compressed bytes.
Equal `/Length1` values tell you only that the uncompressed lengths match, not that the font contents match.
If no dates differ, do not spend the next iteration changing document timestamps.

With WeasyPrint, try the same pair of renders with `--full-fonts`, which embeds unmodified font files when
possible. Verify that it changed the embedded stream and compare the two new PDFs byte for byte. This isolates
the subsetting path as a candidate; the option alone proves neither the original cause nor reproducibility.
Check output size and font embedding permissions before keeping full fonts.

A font table such as `pdffonts` can report `sub=yes` identically in both embedding modes: the tabular flag
does not change when the mode switches, so it is not evidence of what happened inside. Compare the unpacked
stream instead: the `/Length1` of the single TrueType stream grows by orders of magnitude when a full font
replaces a subset. Keep the two proofs apart - they are different checks. Full embedding is proven against
the *source font file*: the decoded `/FontFile2` stream must match it. Reproducibility is proven against a
second independent render: the two PDFs (or their differing objects) are compared with each other. A stream
that matches the font file says nothing about run-to-run stability, and two identical PDFs say nothing about
which embedding mode produced them.

Keep declared inputs stable across
both modes: renderer and font versions, assets, locale and time settings. If the build sets a PDF identifier,
derive the supplied identifier from stable content inputs rather than an unrelated wrapper commit. For
self-contained HTML a hash of its bytes can suffice; otherwise include the referenced inputs.

## Check whether PDF link annotations contain the build path

Identical HTML and a fixed `SOURCE_DATE_EPOCH` do not fix the base URL. When WeasyPrint reads an HTML file, it normally resolves relative links against that file's location. An annotation can then contain a `file:` URI tied to the scratch directory even when the rendered pages look identical. Run `pdfinfo -url` on both fresh PDFs and compare annotation targets; check the command exit status before filtering the output for `file:`.

Set an explicit stable `--base-url` that matches the intended link policy. For example, with self-contained HTML and an intentionally synthetic target root, `--base-url file:///document-root/` gives relative links a fixed base. Do not use a synthetic root if it would break links readers need or relative images, styles or fonts the renderer must load. Verify the actual annotation destinations and rendered resources after the change.

Build twice from the same inputs in distinct clean directories, compare each output by relative path and SHA-256, and compare old and new builds to check that only the intended outputs changed. Separately mutate one generated file and require the comparison to fail and name it. Capture the builder's exit status before shortening its log: `builder | tail` normally reports the status of `tail`, not of the builder.

## Trace every manifest field to the step that measured it

A release manifest mixes two kinds of fields: inputs fixed before the build (the source revision, the
expected toolchain) and facts that only a later step can measure (the hash of the produced artefact, the signing
certificate). Before accepting the manifest, walk each field back to the first step that is able to measure it.

- A hash that the manifest requires *before* the artefact exists is not a measurement of that artefact. If the
  signature check receives both the file and the expected hash from the person being checked, a green check proves
  only that the two agree with each other, not that the file was built from the declared tree.
- Keep fixing the input and filling in the fact as separate steps with separate evidence: the build log for the
  produced hash, and a second hash taken by the consumer after the transfer.

## Completion evidence

Report what the preview checks and what it bypasses, the real command and environment, isolated output inventories and hash results, and the unchanged reference manifest. A failed real build remains a failed build even if parameter preview succeeds.
