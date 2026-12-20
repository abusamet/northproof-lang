# NorthProof language reference

## Functions and contracts

```text
fn safe_div(a: int, b: int) -> int
    requires b >= 1
    ensures result >= 0
{
    return a / b;
}
```

- `requires` — precondition. The caller must establish it; the bounded
  checker only explores inputs that satisfy it.
- `ensures` — postcondition over `result` and the parameters.
- `invariant` — loop invariant, checked on entry and every iteration.
- `decreases` — loop variant; must strictly decrease each iteration.

## Types

`int` (signed 32-bit, overflow is a fault), `bool`, `array[int]`.
Types annotate parameters and `let` bindings; they drive the checker's
input domains.

## Statements

`let x = expr;` · `x = expr;` · `return expr;` ·
`if expr { ... } else { ... }` ·
`while expr invariant ... decreases ... { ... }`

## Expressions

Integer/bool literals, array literals `[1, 2, 3]`, indexing `a[i]`,
`len(a)`, `abs`, `min`, `max`, calls to other functions,
`+ - * / %` (truncating division), comparisons, `and` / `or` / `not`
(short-circuiting). `#` and `/* ... */` comments.

## Safety faults

Overflow outside int32, division/modulo by zero, out-of-bounds index,
contract violation, variant not decreasing, step limit exceeded.
All are hard errors in the interpreter and hunted by the verifier.

## বাংলা সংক্ষেপ (Bangla summary)

NorthProof একটি ছোট্ট verified language। প্রতিটি function-এর সাথে
`requires` (আগে কী সত্য থাকতে হবে) আর `ensures` (পরে কী guarantee
দেবে) লেখা যায়। Checker interval analysis আর bounded exhaustive
checking দিয়ে প্রমাণ করার চেষ্টা করে যে overflow, zero দিয়ে ভাগ,
বা array-র বাইরে index কখনো হবে না। প্রমাণ না মিললে সে concrete
counterexample দেয় — কোন input-এ ভাঙবে সেটা দেখিয়ে দেয়। এটা
research prototype: bounded domain-এর বাইরে guarantee নেই, certificate-এ
domain লেখা থাকে।
