---
name: public-signature-caller-search
description: "Find every caller of a public constructor or function before changing its signature, including calls with named arguments that span multiple lines. Use when renaming parameters, moving parameters into a wrapper class, adding or removing parameters, or changing parameter order in public API."
---

# Find every caller before changing a public signature

When you change the signature of a public constructor, function, or class — renaming parameters, moving parameters into a wrapper class, adding or removing parameters, or changing parameter order — a simple grep for the class or function name is not enough. Calls with named arguments may span 3–4 lines, and a truncated output hides them.

## The trap

A grep for the class name with output piped through `| head` or `| tail` cuts off the tail of the match list. A call with named arguments like:

```kotlin
Foo(
    arg1 = value1,
    arg2 = value2,
    arg3 = value3
)
```

matches a single-line grep for `Foo(` only on its first line, so the list shows the call without the arguments that have
to change. A missed caller then breaks the compilation of a neighbouring module during static analysis or test runs, and
the failure looks unrelated to the signature change.

Before committing any public signature change:

1. **Grep for each changed parameter name** across the entire repository or module tree, without truncating the output:

   ```bash
   grep -rn "argName\s*=" --include="*.kt" .
   ```

   Do not pipe through `head` or `tail`. A truncated list is an incomplete list.

2. **Grep for the class or function name** with a context window, to see the named arguments on the following lines:

   ```bash
   grep -rn -A8 --include='*.kt' 'Foo(' .
   ```

   Each line carries its file name and number. `grep -r` does not follow symbolic links it meets during the walk
   (`-R` does): keep it that way on an untrusted tree, where a link can point outside the chosen root.

3. **Compile every module that mentions the class**, not only the module where the change was made:

   ```bash
   ./gradlew :moduleA:compileDebugKotlin :moduleB:compileDebugKotlin
   ```

   A call in a test module or a neighbouring feature module will not fail the compilation of your own module.

4. **Run the full test suite of touched modules** before calling the change complete. A missed caller fails at runtime or during test compilation, not during the compilation of the changed module.

Include the application module that assembles the dependency-injection graph, not only the modules that
mention the class: a library-module test run stays green while the change breaks a DI binding that is only
assembled in the app module (a moved constructor, a changed provider). The check command must build and test
both; report the actual command and its result, not the intended one.

## How to recognise the symptom

- Compilation of a neighbouring module fails with "no value passed for parameter" or "too many arguments" after a signature change in a different module.
- Static analysis or test runs fail on code you did not touch.
- A grep for the class name returned a short list, but the list was piped through `head`.

## The general rule

Any public signature change — before committing — requires:

- A grep for each changed named parameter across the entire repository.
- A grep with context lines for the class or function name.
- Compilation of every module that mentions the class.
- The app module that assembles the DI graph is built and tested too: wiring errors surface only there.
- Test runs of every touched module.

An incomplete search is an incomplete change.

## A shared destructive worker: compare the arguments at every call, not only at the changed one

A change to a shared deletion or cleanup function reaches every caller, and the signature may stay identical. For
example, a shorter minimum age becomes the default for an old scheduled job that never passed an exclusion list.

- Find all callers, including the scheduled ones, and record what each passes; a caller added later is not in the
  diff under review.
- Stub the deletion itself, call both paths, then compare the **actual** arguments each path produces, not the
  source line that was changed.
- Run the real candidate selection in a no-delete mode on the same synthetic tree twice: with the exclusion and
  without it. The difference is the effect; a green run of the new path alone says nothing about the old one.
- Keep "in use", "not in use" and "could not check" apart. Collapsing the last one into "not in use" is how live data
  gets deleted.
