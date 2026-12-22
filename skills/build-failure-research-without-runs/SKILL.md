---
name: build-failure-research-without-runs
description: "Researching a flaky build-tool failure (compiler, lint, test runner) when no build run is allowed: local daemon logs as primary evidence, tracker REST APIs when web pages return empty or a login form, cross-linking between trackers, exact-signature search for live reproductions, and the 'still broken on newer versions' argument that closes the upgrade variant without a single run."
---

# Research a flaky build-tool failure without a single run

## What happens

You are given a short budget to justify fix variants for a flaky failure of a build tool (a compiler
infrastructure crash, a lint analysis failure, a test runner abort) and are not allowed to run the build: the failure
is rare, a run is expensive, or the environment must stay untouched. Opinions without evidence do not count;
every variant needs proof that survives review.

## What works

Go from local primary evidence outward to the trackers, and treat every external report as unverified until it
matches your exact signature.

1. **Primary evidence is local.** The full failure - message and compressed stack - survives in the build
   tool's own logs, not in the trimmed console tail. For Gradle lint this is the daemon log, see
   [gradle-lint-crash-daemon-log](../gradle-lint-crash-daemon-log/SKILL.md). The trimmed `tail` of a console
   log that reporters paste usually hides the root cause; never build a theory on a trimmed log alone.

2. **Tracker web pages fail silently; use their REST API.** A tracker front page fetched without an account
   may return only a login form (Google Issue Tracker) or an empty body (YouTube-rendered trackers such as
   YouTrack). The YouTrack REST API answers without rendering:
   `https://youtrack.jetbrains.com/api/issues/<id>?fields=summary,resolved,customFields(name,value(name))`,
   and search is `/api/issues?query=<text>`.

3. **Recover a walled-off issue through cross-links.** When tracker A hides behind a login form, find the
   sibling issue in tracker B that links to it: an open tracker issue (for example a Kotlin YouTrack issue
   marked Third Party Problem) often names the exact upstream issue id in the walled tracker, restoring its
   status and history indirectly.

4. **Search code hosts by the exact signature in quotes.** The precise exception string (for example the
   failing class name from the stack) in quotes finds issues and pull requests in unrelated projects that hit
   the same failure. Several independent reproductions are stronger than one vendor thread.

5. **The decisive argument: alive on newer versions.** Show the same signature failing on tool versions a year
   newer than yours. That closes the "just upgrade the plugin/tool" variant without a single local run. A
   version counts as "fixed" only when a primary report with the matching signature says so; otherwise "fixed
   in X" stays a hypothesis, and the report must say which it is.

## Evidence standard

- Every external link in the final report is marked verified or unverified; unverified links are context, not
  proof, and the recommendation rests on your own evidence.
- A reproduction counts when it carries the same signature (same exception, same infrastructure frames), not a
  vaguely similar symptom.
- Record the search queries and API calls you used, so a reviewer can re-run them.

## A language version in a library manifest does not prove a minimum

A dependency version in `dependencyManagement`, a module file or a lock file does not by itself set the minimum
language version. A stdlib version, for example, describes a dependency choice, not a compiler requirement. When
someone asks for the "minimum compatible version" and neither metadata nor documentation states one:

- say exactly what the manifest declares; if there is a build failure log, tie the failure to the tested version and
  environment;
- do not put a target number into the plan: there is no proven minimum;
- give options with cost and risk, and mark which one is confirmed and which is still a hypothesis.

Recognition: no source has a minimum field, yet the report names a specific version as "minimum compatible".

## How to recognise

- The work is research-only: "investigate fix variants", "no runs", a tight time budget.
- The failure is flaky and the visible log ends abruptly.
- Someone proposes "upgrade to the latest version" as the fix, with no evidence the newer version resolves
  this signature.
