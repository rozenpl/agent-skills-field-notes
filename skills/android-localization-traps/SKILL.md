---
name: android-localization-traps
description: Traps when adding translations to an Android app and when switching the app language at runtime - completeness checks that miss resources, batch machine translation that mixes up neighbouring strings, locale folders that hold the English source instead of a translation, reference terms taken from another module that went stale, and UI text cached in ViewModel state that survives the locale change. Use when adding values-xx resources, writing a script or test that checks translation completeness, machine-translating string resources, proofreading a translated batch by meaning, implementing an in-app language picker, testing languages on an emulator, or when lint starts failing after the source language moves out of `values/`.
---

# Android localization: traps

## Check completeness by keys across all values XML

Strings live not only in `strings.xml`: `plurals.xml`, `arrays.xml` and any other file under `values/` can hold `<string>`, `<plurals>` and `<string-array>`. A checker that only opens `strings.xml` reports a complete translation while whole files are missing. Scan every `values/*.xml` and every `values-xx/*.xml`, collect `string`, `plurals` and `string-array` by name (skip `translatable="false"`), and compare key sets. Never compare file counts. In the same pass compare placeholders (`%1$s`, `%d`) per key and the plural quantities the language needs.

## New strings: a green module check is not a finished translation

A small fix adds strings to the base and the source-language resources only. The module's own tests and static
analysis pass and the APK builds, then the full check fails on `MissingTranslation` in that module and on the
app-level locale-completeness test. The matrix of the old keys stays green and proves nothing about the new keys.

- A green module check (unit tests plus static analysis of that module) does not cover resource completeness, and a
  built APK is not evidence that lint and all unit tests ran.
- Check the new keys, not the old matrix: list the string keys added since the last verified revision (diff of key sets
  over the resource XML history) and verify every new key across all supported locales.
- Two failures with one cause (module lint plus the app completeness test) collapse into one fix; do not rerun
  the full pipeline before the locales are corrected.
- A change that adds UI text needs a resource-completeness pass over the new keys and an app-level test that
  pins the supported language set as its acceptance check.
- Recognition: the change notes say "other locales - fallback", a new `stringResource` branch appeared, and the
  change was checked with module tests and static analysis only.

## A locale folder can hold the English source instead of a translation

A batch of locales can be "green" and still contain no translation at all: the English source text was copied into
every `values-xx` folder. Every structural check passes - the key exists in all locales, the placeholders and the types
are correct. The defect is only visible in the values.

How to recognise it:

- A value in a locale that is identical to the English source value in `values/` is a hint, not a proof. Some English
  values are legitimate (a percentage in a decorative string). Judge every string by hand.
- The reliable way is history, not a full-file search: `git log -S"<key>"` finds the commit that introduced the key and
  the commit that laid the values out, and `git show` on that commit shows the same English text added to every locale
  folder. That is a defect, not a finished translation, even when every check is green.
- In any localisation task ask two questions: where did the key in the locales come from, and does the value match the
  English source.

Report such a batch as a matrix "key × language" with a mark per cell (English source / translation) and a separate
"not checked" section, so the reader sees the boundary of what is proven. A machine proofread is not a
proofread by a native speaker - say that in the report instead of implying native review happened.

## Batch machine translation glues neighbouring strings

Sending many short UI strings in one request with separators can come back with the separators and placeholders intact while the meaning has shifted between neighbours: a negation moves to the next line, a term is translated two ways. Correct-looking structure proves nothing. Prefer independent requests per short string with a cache; whatever was translated in batches, compare line by line against the source, with attention to negations and to the glossary terms. List machine-translated languages for human proofreading.

Short English source words are the other half of this. Taken alone, "left" can come back as "on the left side" instead
of "remaining", and "Off" as a word for disability. An XML check cannot see that. For bulk translation send an
unambiguous source phrase rather than the UI word, and give short buttons and dangerous warnings a separate review by
meaning.

Prefer a translation API that accepts several independent strings per request and returns one answer for each: it cuts
requests without gluing strings. Compare placeholders, URL schemes and file extensions with the source afterwards. This
does not replace proofreading.

Script conversion changes meaning too: some converters replace whole phrases, not only characters, and a general word
can become a more specific term. Review the result by meaning. Do not fix it with a global replacement, since one word
can have several right answers.

## Recreating the Activity does not re-translate state

After an in-app language change the Activity is recreated, but text already stored in a ViewModel's `StateFlow` (labels, messages built from `getString` earlier) keeps the old language. Store resource ids, or re-read labels from resources when the locale changes, without resetting user input or other state. Check `Application`-level strings and long-running services separately: they do not get the new configuration by themselves.

## Moving the source language out of `values/` wakes up lint rules

When the base `values/` becomes English and the former source language moves to `values-xx`, lint starts checking it as a
real locale, and baselines stop matching because their entries name the old file.

- `ImpliedQuantity` fires on a plural whose `one` form has no number, because in some languages `one` also covers other
  numbers. If every form of that plural is the same text with no number, the finding is
  harmless: mark the element with `tools:ignore="ImpliedQuantity"` and say why. If the forms differ, it is a real bug.
- Translations copied from the source carry the same typography, so `TypographyDashes` and `TypographyEllipsis` come
  back once per language. `TypographyDashes` also fires on identifiers such as a date-shaped version `2024-01-31`.
  Decide once: if the product style keeps the hyphen, disable the rule and delete its baseline entries, rather than
  adding one entry per language for every future language.
- `AppBundleLocaleChanges` fires in a library module even when the app module sets `bundle.language.enableSplit =
  false`, because lint on the library cannot see it. Before suppressing it, prove the setting on the built bundle:
  `bundletool dump config --bundle=app.aab` must show `splitDimension` `LANGUAGE` with `negate: true`. Bundletool from
  the Gradle cache has no main manifest; run `com.android.tools.build.bundletool.BundleToolMain` with its dependencies
  on the classpath.
- XML rewritten by Python `ElementTree` may declare the tools namespace as `xmlns:ns0`. A new attribute in that file
  must use `ns0:ignore`; a blanket text replacement of `<resources>` fails or adds a second declaration.

Prove the completeness check once: remove one string from one translation in a throwaway copy and confirm lint fails
with `MissingTranslation` on that string. Green lint means little until this has been seen red.

## Apostrophes in resource XML: escape the ASCII one only

The resource compiler rejects a bare ASCII apostrophe in an XML string, so it has to be written escaped. The trap is
the opposite case: a typographic apostrophe (U+2019, used as a letter or punctuation in many languages) is **not** the
ASCII character and must not be escaped - escaping it changes the character that is stored and rendered.

A checker written as a negative look-behind for a backslash before an ASCII quote (`(?<!\\)'`) therefore has to match
the ASCII apostrophe only. If it matches any quote-like character, it reports the typographic apostrophes of a
translation as violations and the author "fixes" them by escaping them, which corrupts the text. Test the checker
against both characters before trusting a green run.

## A machine-translated batch is proofread word by word against the file's own glossary

A batch of short UI strings can be structurally perfect and still carry the opposite meaning. For
example, "Archiving is not available yet" comes back as "Hiding is not possible", or "not available" becomes "not
safe" - a claim the product never made.

- Proofread per language, and check that the action verb is present in the string itself. Take the right form from
  the glossary the file already uses (the button for the same action), not from a dictionary.
- The same pass catches the other systematic defects of machine-translated batches: the wrong aspect in a state
  heading, gender disagreement (the file itself shows the gender of the noun), variant-specific letters mixed between
  languages, the wrong case or dative form, and one key that drifts from the term the glossary uses everywhere
  around it.
- A green structural check proves nothing here. Compare every word against the source and against the earlier glossary
  of the same file, not the XML shape.

## A reference term from another module is a snapshot, not the truth

Taking a term from another module of the same product, or from another branch, gives a snapshot of that moment. If
the other module changes the term, or reverts a change, while your work is in progress, your strings diverge from the
accepted ones.

Procedure:

- Merge the base branch before submitting and re-check your translations against the current
  base, not against the version that was there when the work started.
- Compare all locales with a script, not selectively: take the reference strings from the merged module for every
  language and compare them with your own. That finds both the divergence and the extra edit made by mistake.
- Tell a term change from a case form. In some languages the term stands in the accusative before the verb; that is not
  a divergence from the reference. Substring comparison gives false positives there - a morphological assessment or a
  manual reading is needed.
- Two states of the same reference in one branch (a change and its revert) are visible only in the history: look at the
  commits for that exact line, not only at the current content of the file.

## A translation checker must not walk scratch copies

Name the locale directories one by one (`values-<lang>/...`) instead of globbing the whole resource tree of the
project (`**/src/main/res/...`). A glob also enters scratch worktrees and build output under the project, and it then
reports errors that do not exist in the sources.

Skip such directories explicitly, or name the locale directories one by one, and keep printing the number of files
checked, so an over-broad exclusion shows up as a falling count instead of a silent pass.

## Testing the language on an emulator

- Change the system locale with adb root: `settings put system system_locales TAG`, `setprop persist.sys.locale TAG`,
  `setprop ctl.restart zygote` (on Android 8 that drops the system into `CryptKeeper`, where packages disappear:
  reboot instead and repeat `adb root`; an image with a screen PIN asks for it in `CryptKeeper` after every reboot, and
  until then `/data` is a tmpfs, so `adb install` reports Success on nothing). Set both: the setting wins over the property. Wait until `am get-config` shows the
  language and `pm path android` answers, then a little longer, about a minute per locale. Restore both afterwards with
  an explicit value: an empty string through `adb shell setprop` is lost, the command fails, and the old locale stays.
- A debug or e2e variant with an application id suffix installs beside the release build and leaves its data alone.
- The first tap right after a window appears can be lost, and every later step then fails in a way that looks like a
  product defect. Tap and wait for the next screen in one retried step, and stop the scenario when a required step
  fails, so one lost tap does not produce dozens of red lines.
- Look for language leaks mechanically: load all string resources by language, and on every screenshot flag any text
  that exists in another language's resources but not in the current one. Exempt the language names in the picker,
  which are deliberately shown in their own languages. This finds leaks without knowing what each screen should say,
  but not hard-coded strings, so also scan for the wrong script. Screenshots remain necessary for clipping.
- Cover both storage paths of an in-app picker: `LocaleManager` on Android 13+ (`cmd locale get-app-locales PKG`) and
  the app's own storage on Android 8-12. Check an immediate language change, a process restart, and the return to the
  system mode followed by a system locale change.
