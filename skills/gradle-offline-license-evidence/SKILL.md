---
name: gradle-offline-license-evidence
description: "Offline Gradle license and NOTICE evidence from releaseRuntimeClasspath, cached POMs, parent POMs and JAR notices; use when network access is unavailable and license coverage must be stated precisely. Also use when adding SPDX headers and running reuse lint, when reuse reports a missing header on files with non-ASCII text although the header is there, when reuse scans a whole parent repository, or when a Gradle header check is mistaken for reuse lint."
---

# Scoped offline Gradle license evidence

A dependency license list describes a resolved configuration, not automatically every file shipped with an application. Test libraries, build plugins, native libraries and bundled assets may lie outside that configuration.

## Establish the boundary first

1. Record the source revision and run:

   ```bash
   ./gradlew :app:dependencies --configuration releaseRuntimeClasspath --offline
   ```

2. Preserve the report and resolved versions. State explicitly that the scope is the application's release runtime configuration.
3. If resolution fails because a dependency is absent from the cache, record the gap. A partial report is not a complete inventory.
4. Do not infer that test configurations, Gradle plugins or distribution assets were audited. Expand coverage only with separate inventories and evidence.

## Trace each license to a local source

Inspect the resolved artifact's POM under the Gradle modules-2 cache, using the configured Gradle user home rather than assuming a machine path. Read its licenses section and relevant parent POMs; a child's missing license element does not establish that no license exists.

For each coordinate and version, retain the POM or JAR entry that supports the attribution. If a parent or POM is unavailable offline, mark the result unresolved rather than guessing from a familiar library name. Record conflicting declarations for review.

Inspect JAR entries for LICENSE, NOTICE and copyright text. If unzip is unavailable, Python's zipfile can read the archive without installing another tool. Preserve actual upstream notices; do not invent author attributions. A locally installed canonical Apache-2.0 text can supply the license body when its provenance and contents are checked, but cannot supply a dependency's missing attribution or NOTICE.

## Align the deliverables

Keep LICENSE, NOTICE and the report consistent about coverage. Separate license bodies, upstream notices and inventory evidence: they answer different questions. A canonical license text does not prove which dependencies use it.

For a wider inventory, an init script that resolves every configuration of every module covers release, other variants, tests, plugins and build tools. Keep "in the release" apart from "only in tests and tools" in the summary, since a copyleft license in the second group does not ship. Expect entries without a license: Gradle plugin marker artifacts have no description of their own. Name each one instead of hiding it in a total.

## SPDX headers and reuse lint

- **Encoding.** `reuse` with its default encoding detection can fail to read the header in files with non-ASCII text and report them as lacking it although it is there. Try `REUSE_ENCODING_MODULE=chardet`.
- **Root.** Inside a larger repository, run `reuse --root . lint` from the project folder. Without `--root .` the tool takes the whole parent repository.
- **Prove the insertion only added.** After a bulk header commit, `git diff HEAD~1 --numstat -- . | awk '$2!=0'` must print nothing. Keep third-party files with their original header and license, and describe binary files, data and generated evidence in `REUSE.toml` rather than editing them.
- **A build task is not reuse lint.** A custom Gradle task that checks source headers is fast and fails the build, but does not check `REUSE.toml` or license texts. Prove the task with a file lacking the header (exit 1 and the file named), and run `reuse lint` by hand before a release.

Done when every attributed license has a local source, unresolved entries are visible, and no releaseRuntimeClasspath result is presented as a distribution-wide or build-tool audit.
