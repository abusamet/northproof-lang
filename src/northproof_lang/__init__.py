# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Abu Samet Ibna Haque
"""NorthProof Lang — a verified mini-language research prototype.

Author: Abu Samet Ibna Haque
"""
from .certificate import check_certificate, make_certificate
from .compiler import compile_to_python
from .interpreter import Interpreter, NorthProofError
from .parser import parse
from .verifier import verify_program

__version__ = "0.1.0"
__all__ = [
    "Interpreter", "NorthProofError", "check_certificate",
    "compile_to_python", "make_certificate", "parse", "verify_program",
    "__version__",
]
