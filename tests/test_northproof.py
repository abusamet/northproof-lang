# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Abu Samet Ibna Haque
import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from northproof_lang import (  # noqa: E402
    Interpreter, check_certificate, compile_to_python, make_certificate,
    parse, verify_program,
)
from northproof_lang.examples import EXAMPLES  # noqa: E402
from northproof_lang.interpreter import (  # noqa: E402
    ContractFault, DivisionByZeroFault, IndexFault, NorthProofError,
    OverflowFault,
)
from northproof_lang.lexer import LexError, tokenize  # noqa: E402
from northproof_lang.parser import ParseError, parse_expression  # noqa: E402
from northproof_lang.verifier import symbolic_paths  # noqa: E402


def run(source, fn, *args):
    return Interpreter(parse(source)).call(fn, list(args))


def verify_one(source, bound=8):
    return verify_program(parse(source), bound=bound)[0]


class LexerTests(unittest.TestCase):
    def test_tokens(self):
        toks = tokenize("fn f(x: int) -> int { return x + 1; }")
        values = [t.value for t in toks]
        self.assertIn("fn", values)
        self.assertIn("->", values)

    def test_keywords(self):
        toks = tokenize("requires ensures invariant decreases")
        self.assertTrue(all(t.kind == "KEYWORD" for t in toks[:-1]))

    def test_comment_hash(self):
        toks = tokenize("# hello\n42")
        self.assertEqual(toks[0].value, "42")

    def test_block_comment(self):
        toks = tokenize("/* multi\nline */ 7")
        self.assertEqual(toks[0].value, "7")

    def test_underscore_number(self):
        toks = tokenize("1_000_000")
        self.assertEqual(toks[0].value, "1000000")

    def test_bad_char(self):
        with self.assertRaises(LexError):
            tokenize("x @ y")

    def test_unterminated_comment(self):
        with self.assertRaises(LexError):
            tokenize("/* never ends")

    def test_line_tracking(self):
        toks = tokenize("a\n\nb")
        self.assertEqual(toks[1].line, 3)


class ParserTests(unittest.TestCase):
    def test_function(self):
        prog = parse("fn f(x: int) -> int { return x; }")
        self.assertEqual(prog.functions[0].name, "f")

    def test_contracts(self):
        prog = parse(
            "fn f(x: int) -> int requires x > 0 ensures result > 0 "
            "{ return x; }")
        fn = prog.functions[0]
        self.assertEqual(len(fn.requires), 1)
        self.assertEqual(len(fn.ensures), 1)

    def test_array_type(self):
        prog = parse("fn f(a: array[int]) -> int { return len(a); }")
        self.assertEqual(prog.functions[0].params[0].type_name, "array[int]")

    def test_precedence(self):
        node = parse_expression("1 + 2 * 3")
        self.assertEqual(node.op, "+")
        self.assertEqual(node.right.op, "*")

    def test_comparison_chain_parse(self):
        node = parse_expression("a < b and b < c")
        self.assertEqual(node.op, "and")

    def test_empty_program_rejected(self):
        with self.assertRaises(ParseError):
            parse("")

    def test_missing_brace(self):
        with self.assertRaises(ParseError):
            parse("fn f() -> int { return 1;")

    def test_while_invariant_decreases(self):
        prog = parse(
            "fn f(n: int) -> int { let i = 0; "
            "while i < n invariant i >= 0 decreases n - i "
            "{ i = i + 1; } return i; }")
        loop = prog.functions[0].body[1]
        self.assertEqual(len(loop.invariants), 1)
        self.assertIsNotNone(loop.decreases)

    def test_else_if(self):
        src = ("fn f(x: int) -> int { if x < 0 { return -1; } "
               "else if x == 0 { return 0; } else { return 1; } }")
        self.assertEqual(run(src, "f", 5), 1)
        self.assertEqual(run(src, "f", 0), 0)


class InterpreterTests(unittest.TestCase):
    def test_arithmetic(self):
        self.assertEqual(run("fn f() -> int { return 2 + 3 * 4; }", "f"), 14)

    def test_trunc_division_negative(self):
        self.assertEqual(run("fn f() -> int { return -7 / 2; }", "f"), -3)

    def test_modulo(self):
        self.assertEqual(run("fn f() -> int { return 7 % 3; }", "f"), 1)

    def test_div_zero(self):
        with self.assertRaises(DivisionByZeroFault):
            run("fn f() -> int { return 1 / 0; }", "f")

    def test_mod_zero(self):
        with self.assertRaises(DivisionByZeroFault):
            run("fn f() -> int { return 1 % 0; }", "f")

    def test_overflow_add(self):
        with self.assertRaises(OverflowFault):
            run("fn f() -> int { return 2147483647 + 1; }", "f")

    def test_overflow_mul(self):
        with self.assertRaises(OverflowFault):
            run("fn f() -> int { return 100000 * 100000; }", "f")

    def test_index_ok(self):
        self.assertEqual(
            run("fn f() -> int { let a = [10, 20, 30]; return a[1]; }", "f"),
            20)

    def test_index_oob(self):
        with self.assertRaises(IndexFault):
            run("fn f() -> int { let a = [1]; return a[5]; }", "f")

    def test_index_negative(self):
        with self.assertRaises(IndexFault):
            run("fn f() -> int { let a = [1]; return a[-1]; }", "f")

    def test_len(self):
        self.assertEqual(
            run("fn f(a: array[int]) -> int { return len(a); }", "f",
                [1, 2, 3]), 3)

    def test_recursion_factorial(self):
        src = ("fn fact(n: int) -> int requires n >= 0 "
               "{ if n <= 1 { return 1; } return n * fact(n - 1); }")
        self.assertEqual(run(src, "fact", 5), 120)

    def test_precondition_violation(self):
        src = "fn f(x: int) -> int requires x > 0 { return x; }"
        with self.assertRaises(ContractFault):
            run(src, "f", -1)

    def test_postcondition_violation(self):
        src = "fn f(x: int) -> int ensures result > 0 { return x; }"
        with self.assertRaises(ContractFault):
            run(src, "f", -1)

    def test_invariant_violation(self):
        src = ("fn f() -> int { let i = 0; "
               "while i < 3 invariant i < 2 { i = i + 1; } return i; }")
        with self.assertRaises(ContractFault):
            run(src, "f")

    def test_variant_not_decreasing(self):
        src = ("fn f() -> int { let i = 0; "
               "while i < 3 decreases i { i = i + 1; } return i; }")
        with self.assertRaises(ContractFault):
            run(src, "f")

    def test_undefined_variable(self):
        with self.assertRaises(NorthProofError):
            run("fn f() -> int { return y; }", "f")

    def test_unknown_function(self):
        with self.assertRaises(NorthProofError):
            run("fn f() -> int { return g(1); }", "f")

    def test_wrong_arg_count(self):
        with self.assertRaises(NorthProofError):
            run("fn f(x: int) -> int { return x; }", "f", 1, 2)

    def test_bool_logic(self):
        src = "fn f(x: int) -> bool { return x > 0 and x < 10; }"
        self.assertTrue(run(src, "f", 5))
        self.assertFalse(run(src, "f", 50))

    def test_short_circuit_or(self):
        src = "fn f(x: int) -> bool { return x == 0 or 10 / x > 1; }"
        self.assertTrue(run(src, "f", 0))

    def test_min_max_abs(self):
        self.assertEqual(run("fn f() -> int { return max(3, 9); }", "f"), 9)
        self.assertEqual(run("fn f() -> int { return abs(-4); }", "f"), 4)


class ExampleTests(unittest.TestCase):
    def test_safe_division_runs(self):
        self.assertEqual(run(EXAMPLES["safe_division"], "safe_div", 10, 3), 3)

    def test_array_sum_runs(self):
        self.assertEqual(
            run(EXAMPLES["array_sum"], "array_sum", [1, 2, 3, 4]), 10)

    def test_binary_search_found(self):
        self.assertEqual(
            run(EXAMPLES["binary_search"], "binary_search",
                [1, 3, 5, 7, 9], 7), 3)

    def test_binary_search_absent(self):
        self.assertEqual(
            run(EXAMPLES["binary_search"], "binary_search",
                [1, 3, 5], 4), -1)

    def test_binary_search_empty(self):
        self.assertEqual(
            run(EXAMPLES["binary_search"], "binary_search", [], 1), -1)

    def test_clamp(self):
        self.assertEqual(run(EXAMPLES["clamp"], "clamp", 99, 0, 10), 10)
        self.assertEqual(run(EXAMPLES["clamp"], "clamp", -5, 0, 10), 0)


class VerifierTests(unittest.TestCase):
    def test_safe_division_proved_interval(self):
        result = verify_one(EXAMPLES["safe_division"])
        self.assertEqual(result.status, "proved_interval")

    def test_array_sum_proved_bounded(self):
        result = verify_one(EXAMPLES["array_sum"])
        self.assertEqual(result.status, "proved_bounded")

    def test_binary_search_proved_bounded(self):
        result = verify_program(parse(EXAMPLES["binary_search"]))[0]
        self.assertEqual(result.status, "proved_bounded")
        self.assertGreater(result.inputs_tested, 1000)

    def test_clamp_proved(self):
        result = verify_one(EXAMPLES["clamp"])
        self.assertTrue(result.status.startswith("proved"))

    def test_buggy_counterexample(self):
        result = verify_one(EXAMPLES["buggy"])
        self.assertEqual(result.status, "counterexample")
        self.assertEqual(result.counterexample["inputs"]["b"], 0)

    def test_counterexample_index(self):
        src = ("fn f(a: array[int], i: int) -> int "
               "requires i >= 0 { return a[i]; }")
        result = verify_one(src)
        self.assertEqual(result.status, "counterexample")
        self.assertIn("IndexFault", result.counterexample["error"])

    def test_counterexample_overflow(self):
        src = ("fn f(x: int) -> int requires x >= 0 requires x <= 100000 "
               "{ return x * x; }")
        # bounded domain caps x, so use a direct large constant instead
        src2 = "fn f(x: int) -> int { return x + 2147483647; }"
        self.assertEqual(verify_one(src).status, "proved_bounded")
        self.assertEqual(verify_one(src2).status, "counterexample")

    def test_counterexample_postcondition(self):
        src = "fn f(x: int) -> int ensures result >= 0 { return x; }"
        result = verify_one(src)
        self.assertEqual(result.status, "counterexample")

    def test_unknown_no_admissible_inputs(self):
        src = ("fn f(x: int) -> int requires x > 1000 requires x < 0 "
               "{ return x; }")
        result = verify_one(src)
        self.assertEqual(result.status, "unknown")

    def test_obligations_recorded(self):
        result = verify_one(EXAMPLES["safe_division"])
        kinds = [o.kind for o in result.obligations]
        self.assertIn("div-zero", kinds)
        self.assertTrue(all(o.discharged for o in result.obligations))

    def test_domain_reported(self):
        result = verify_one(EXAMPLES["clamp"])
        self.assertIn("x", result.domain)

    def test_symbolic_paths_branch(self):
        prog = parse(EXAMPLES["clamp"])
        paths = symbolic_paths(prog.functions[0])
        self.assertGreaterEqual(len(paths), 3)

    def test_symbolic_paths_loop_bounded(self):
        prog = parse(EXAMPLES["binary_search"])
        paths = symbolic_paths(prog.functions[0])
        self.assertLessEqual(len(paths), 256)
        self.assertGreater(len(paths), 1)

    def test_result_to_dict_json(self):
        result = verify_one(EXAMPLES["clamp"])
        payload = json.dumps(result.to_dict())
        self.assertIn("proved", payload)


class CertificateTests(unittest.TestCase):
    def test_certificate_roundtrip(self):
        cert = make_certificate(EXAMPLES["safe_division"], bound=8)
        ok, problems = check_certificate(EXAMPLES["safe_division"], cert)
        self.assertTrue(ok, problems)
        self.assertTrue(cert["all_proved"])

    def test_certificate_tampered_status(self):
        cert = make_certificate(EXAMPLES["buggy"], bound=8)
        cert["functions"][0]["status"] = "proved_bounded"
        cert["all_proved"] = True
        ok, problems = check_certificate(EXAMPLES["buggy"], cert)
        self.assertFalse(ok)
        self.assertTrue(problems)

    def test_certificate_wrong_source(self):
        cert = make_certificate(EXAMPLES["clamp"], bound=8)
        ok, _ = check_certificate(EXAMPLES["safe_division"], cert)
        self.assertFalse(ok)

    def test_certificate_hash_present(self):
        cert = make_certificate(EXAMPLES["clamp"], bound=4)
        self.assertEqual(len(cert["source_sha256"]), 64)


class CompilerTests(unittest.TestCase):
    def _exec_compiled(self, source):
        code = compile_to_python(parse(source))
        namespace: dict = {}
        exec(code, namespace)  # noqa: S102 - testing our own codegen
        return namespace

    def test_compile_safe_division(self):
        ns = self._exec_compiled(EXAMPLES["safe_division"])
        self.assertEqual(ns["safe_div"](10, 3), 3)

    def test_compile_contract_assert(self):
        ns = self._exec_compiled(EXAMPLES["safe_division"])
        with self.assertRaises(AssertionError):
            ns["safe_div"](10, 0)

    def test_compile_binary_search(self):
        ns = self._exec_compiled(EXAMPLES["binary_search"])
        self.assertEqual(ns["binary_search"]([1, 3, 5, 7], 5), 2)
        self.assertEqual(ns["binary_search"]([1, 3, 5, 7], 4), -1)

    def test_compile_array_sum(self):
        ns = self._exec_compiled(EXAMPLES["array_sum"])
        self.assertEqual(ns["array_sum"]([4, 5, 6]), 15)

    def test_compile_overflow_guard(self):
        ns = self._exec_compiled(
            "fn f(x: int) -> int { return x + 1; }")
        with self.assertRaises(OverflowError):
            ns["f"](2147483647)

    def test_compile_index_guard(self):
        ns = self._exec_compiled(
            "fn f(a: array[int]) -> int { return a[0]; }")
        with self.assertRaises(IndexError):
            ns["f"]([])


class CliTests(unittest.TestCase):
    def _cli(self, *argv):
        root = Path(__file__).resolve().parents[1]
        env = {"PYTHONPATH": str(root / "src"), "PATH": "/usr/bin:/bin"}
        return subprocess.run(
            [sys.executable, "-m", "northproof_lang", *argv],
            capture_output=True, text=True, env=env, timeout=120)

    def test_cli_demo(self):
        proc = self._cli("demo")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("counterexample", proc.stdout)

    def test_cli_examples(self):
        proc = self._cli("examples")
        self.assertIn("binary_search", proc.stdout)

    def test_cli_version(self):
        proc = self._cli("--version")
        self.assertIn("0.1.0", proc.stdout)


if __name__ == "__main__":
    unittest.main()
