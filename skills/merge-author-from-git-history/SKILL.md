---
name: merge-author-from-git-history
description: "Find who really changed a file when the history is a merge graph: read the merge subject instead of the git author field, use --full-history so the merge is not simplified away, and treat an unknown author as unestablished rather than a guess. Use when a file's last author looks unknown although merges exist, or when a check needs the author of a change that only exists in a merge."
---

# The author of a change that lives in a merge

## Why the plain log hides it

After a merge that keeps the merge commit, a path-limited log can omit the merge entirely: the file is identical to one of the parents, so history simplification drops the merge as redundant. The author then looks unknown although the merge is right there.

```
git log --full-history --format='%H %s' -- <path>
```

The same applies to a search over content (`git log -S<text> --full-history -- <path>`).

## Take the name from the subject, not from the author field

On a merge commit the git author field belongs to whoever created the commit - a merge bot, a CI job, a service account - not to the person who did the work. Many hosting services and team conventions name the source branch or the contributor in the merge subject. If yours does, read the name from there and keep the exact hash next to it: the pair (subject, hash) is the evidence.

A merge subject that names someone does not by itself prove that person wrote the file's content. For content authorship use the path's `--no-merges` history. Use this approach when the change exists only as a merge that history simplification would drop.

## Unknown author is a gap to report, not to fill

When the author cannot be established:

- do not guess from the shape of the name, and do not infer a team or role from the name;
- do not let the unknown author block the substantive conclusion - the content can still be judged and reported honestly;
- report the gap as its own outcome, separately from the verdict, so the reader sees what was established and what was not.

## Keep the two apart in the report

List changes without an established author in a separate section ("author not established"), so that nobody reads them
as confirmed.

A directory pathspec on a partial clone is a different failure: the log can abort with code 128 after a plausible prefix, and a pipe hides the status. That is not merge simplification. See [git-log-directory-partial-clone](../git-log-directory-partial-clone/SKILL.md).

## Why

When a decision depends on who the author is, a name inferred from a commit field is a name that was never established, and it silently hands the decision to the wrong person.
