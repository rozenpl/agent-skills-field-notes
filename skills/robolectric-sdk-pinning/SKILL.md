---
name: robolectric-sdk-pinning
description: Fix Robolectric JVM tests that fail with an unsupported-SDK error when an Android module's targetSdk (or compileSdk) exceeds the maximum SDK the installed Robolectric version supports. Pin sdk=34 in the module's test-resources robolectric.properties instead of lowering targetSdk. Use when a unit-test run dies with a Robolectric SDK-version error, when targetSdk was raised above what Robolectric supports, or when tests fail immediately with a version complaint while the app itself still compiles.
---

# Robolectric: pinning the test SDK without touching targetSdk

Robolectric ships with a maximum supported SDK per release, and it lags the current Android SDK. Robolectric 4.13 supports up to SDK 34 (maxSdkVersion=34). An Android module whose targetSdk (or compileSdk) is 35 or higher compiles and runs fine on a device or emulator, but its Robolectric unit tests die before any test logic runs, with an error naming the unsupported SDK version.

## The trap: targetSdk and the test SDK are different decisions

targetSdk is a property of the app and its production build: it declares which Android behaviour the app was tested against, and it must move forward as the platform moves. Robolectric's supported SDK ceiling is a property of the test runtime - a separate library with its own release cadence. Conflating the two produces the wrong fix: lowering targetSdk to satisfy the test framework. That changes the app's platform behaviour to please a test library. The relationship is the other way around: the test runtime must bend to the app, not the app to the test runtime.

## The fix: pin sdk=34 in robolectric.properties

The module-wide setting lives in robolectric.properties at the root of the module's test resources. For a module :app that is app/src/test/resources/robolectric.properties containing:

```properties
sdk=34
```

A file at the root of the test resources applies to the whole module. Robolectric also reads package-level files (the same name in a directory that matches the package) and `@Config` on a class; both override the root file. In a multi-module project the file goes in each affected module, not once at the project root.

Why this works: sdk here is the API level the test runtime emulates, independent of compileSdk/targetSdk in the Gradle build file. Setting it to the highest SDK Robolectric supports (34) restores test execution while the app keeps building and targeting a newer SDK.

## Steps

1. Create robolectric.properties with sdk=34 in the failing module's test resources. Success criterion: the file exists at that path and contains sdk=34.
2. Verify by running, not by the file's presence. Run the module's tests (or the full build). Success criterion: the tests that died with the SDK error now pass.
3. Do not lower targetSdk for the tests' sake. The SDK ceiling belongs only to Robolectric; the app's targetSdk stays as it was. Success criterion: targetSdk in the build file is untouched.

## Completion

- robolectric.properties with sdk=34 sits in the failing module's test resources
- tests pass after adding the file
- the Robolectric SDK-version error no longer appears
- targetSdk was not changed

Upgrading Robolectric to a release that supports the newer SDK is the other option; then raise or remove the pin.
