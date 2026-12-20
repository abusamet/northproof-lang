# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Abu Samet Ibna Haque
"""Bundled verified examples."""

SAFE_DIVISION = """\
# Safe division: the divisor can never be zero.
fn safe_div(a: int, b: int) -> int
    requires b >= 1
    requires b <= 100
    requires a >= 0
    requires a <= 10000
    ensures result >= 0
    ensures result <= a
{
    return a / b;
}
"""

ARRAY_SUM = """\
# Array sum with a loop invariant.
fn array_sum(arr: array[int]) -> int
    requires len(arr) <= 100
{
    let i = 0;
    let total = 0;
    while i < len(arr)
        invariant i >= 0
        invariant i <= len(arr)
        decreases len(arr) - i
    {
        total = total + arr[i];
        i = i + 1;
    }
    return total;
}
"""

BINARY_SEARCH = """\
# Binary search over a sorted array.
# Returns the index of target, or -1 when absent.
# (Sortedness itself is a caller obligation documented here;
#  the bounded checker explores sorted arrays.)
fn binary_search(arr: array[int], target: int) -> int
    requires len(arr) <= 1000
    ensures result >= -1
    ensures result < len(arr)
{
    let lo = 0;
    let hi = len(arr) - 1;
    while lo <= hi
        invariant lo >= 0
        invariant hi < len(arr)
        decreases hi - lo + 1
    {
        let mid = lo + (hi - lo) / 2;
        if arr[mid] == target {
            return mid;
        }
        if arr[mid] < target {
            lo = mid + 1;
        } else {
            hi = mid - 1;
        }
    }
    return -1;
}
"""

CLAMP = """\
fn clamp(x: int, lo: int, hi: int) -> int
    requires lo <= hi
    ensures result >= lo
    ensures result <= hi
{
    if x < lo {
        return lo;
    }
    if x > hi {
        return hi;
    }
    return x;
}
"""

BUGGY = """\
# Deliberately buggy: b can be zero. The verifier must reject this
# and produce a concrete counterexample.
fn buggy_div(a: int, b: int) -> int
    ensures result >= 0
{
    return a / b;
}
"""

EXAMPLES = {
    "safe_division": SAFE_DIVISION,
    "array_sum": ARRAY_SUM,
    "binary_search": BINARY_SEARCH,
    "clamp": CLAMP,
    "buggy": BUGGY,
}
