---
name: keystore-getkey-null-not-exception
description: "KeyStore.getKey returns null for a missing alias instead of throwing, on Android and on any JVM. Use when writing or reviewing Kotlin code that reads a key by alias, when choosing between as SecretKey and as? SecretKey, or when a test for a missing alias expects KeyStoreException and gets NullPointerException."
---

# Missing Keystore alias: null, not an exception

The `java.security.KeyStore` contract says that `getKey(alias, password)` returns `null` when the alias does not exist or
does not name a key entry. It does not throw for a missing alias. The declared exceptions cover other failures, such as
an uninitialized keystore or an unrecoverable key.

## What the two casts do

A hypothetical example in Kotlin:

```kotlin
val a = keyStore.getKey("example", null) as SecretKey      // missing alias: NullPointerException
val b = keyStore.getKey("example", null) as? SecretKey
    ?: throw KeyStoreException("no key for this alias")    // missing alias: a typed failure
```

The first form compiles and works as long as the alias exists. A caller that handles only `KeyStoreException` does not
see the failure of the first form, because `NullPointerException` is a different type.

## What to do

- Decide in one place what a missing alias means: a nullable result or one typed exception. Convert `null` there,
  before any cast.
- In review, search for `getKey` and check each call against that decision.
- Test it: read an alias that was never created and assert the agreed result. As a negative control, put the unsafe
  cast back and see the test fail.

## Not the Robolectric store

A JVM PKCS12 keystore under Robolectric can also make `getKey` return nothing when the entry was stored with
`PasswordProtection` and read with a null password. That is a test-store mismatch, not this API contract. See
[robolectric-test-boundaries](../robolectric-test-boundaries/SKILL.md).
