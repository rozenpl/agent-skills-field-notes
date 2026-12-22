---
name: unittest-lambda-class-attr-bound-method
description: "A lambda stored as a plain class attribute of a unittest.TestCase becomes a bound method when called through self and fails with TypeError 'takes 1 positional argument but 2 were given'. Use when a test errors with that TypeError deep inside product code far from the test, when a helper function is assigned as a class attribute in a test class, or when a broken test must be told apart from a red reproduction of a product bug."
---

# A lambda as a TestCase class attribute is a bound method

Functions are descriptors. A lambda assigned as a plain class attribute (`FS = lambda x: ...` in the class body)
is bound when accessed through an instance, so `self.FS(arg)` passes `self` as the first argument and raises
`TypeError: <lambda>() takes 1 positional argument but 2 were given`.

## Fix

- Wrap the assignment: `FS = staticmethod(make_helper(...))`, or
- call through the class: `type(self).FS(arg)` or `ClassName.FS(arg)`.

Both forms keep the helper usable as `self.FS(arg)` / via the class without the implicit `self`.

## The symptom points away from the cause

The TypeError surfaces inside the called helper, so the traceback shows product-code lines, not the test line
that made the bad call. A stack ending in product code does not mean the product code is wrong; read the call
chain back to the test.

## Broken test vs red run

A TypeError raised in the test's own call chain means the test itself is broken; it is not the red reproduction
of a product bug. Fix the test first, then capture the red run. Recording a broken test as a failing
reproduction cements a defect that never existed.
