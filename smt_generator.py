"""SMT-LIB program generator using LLM."""

import json
import logging
import re
import traceback
from dataclasses import dataclass
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class GenerationResult:
    """Result of program generation."""

    program: str | None  # SMT2 string
    raw_response: str
    success: bool
    error: str | None = None

    @property
    def smt2_program(self) -> str | None:
        """Get SMT2 program text."""
        if isinstance(self.program, str):
            return self.program
        return None


def wrap_callable_client(callable_fn: Any) -> Any:
    """Wrap a custom LLM inference callable into an OpenAI-compatible client."""
    class Message:
        def __init__(self, content: str) -> None:
            self.content = content

    class Choice:
        def __init__(self, content: str) -> None:
            self.message = Message(content)

    class Response:
        def __init__(self, content: str) -> None:
            self.choices = [Choice(content)]

    class Completions:
        def create(self, *args: Any, **kwargs: Any) -> Response:
            messages = kwargs.get("messages")
            if not messages and len(args) > 0:
                messages = args[0]

            prompt = ""
            if isinstance(messages, str):
                prompt = messages
            elif isinstance(messages, list) and len(messages) > 0:
                last_msg = messages[-1]
                if isinstance(last_msg, dict):
                    prompt = last_msg.get("content", "")
                else:
                    prompt = str(last_msg)

            max_tokens = kwargs.get("max_completion_tokens") or kwargs.get("max_tokens")

            if max_tokens is not None:
                try:
                    raw_response = callable_fn(prompt, max_new_tokens=max_tokens)
                except TypeError:
                    raw_response = callable_fn(prompt)
            else:
                raw_response = callable_fn(prompt)

            return Response(raw_response)

    class Chat:
        def __init__(self) -> None:
            self.completions = Completions()

    class WrappedClient:
        def __init__(self) -> None:
            self.chat = Chat()

    return WrappedClient()


SMT2_INSTRUCTIONS = """
**Instructions for Generating SMT-LIB 2.0 Programs for Theorem Proving**

**Introduction**

This document provides comprehensive guidelines for generating SMT-LIB 2.0 programs to solve complex reasoning tasks using the Z3 theorem prover. You will translate reasoning problems into structured SMT2 programs that can be executed directly by Z3.

---

### **Important Guidelines**

1. **SMT-LIB 2.0 Syntax**
   - All commands must be S-expressions: `(command args...)`
   - Comments start with `;`
   - Whitespace is flexible but use consistent indentation

2. **Program Structure**
   ```smt2
   ; 1. Declare sorts
   (declare-sort SortName 0)

   ; 2. Declare functions
   (declare-fun function-name (ArgSort1 ArgSort2) ReturnSort)

   ; 3. Declare constants
   (declare-const constant-name Sort)

   ; 4. Assert knowledge base (facts)
   (assert fact1)
   (assert fact2)

   ; 5. Check satisfiability
   (check-sat)
   (get-model)
   ```

3. **Verification Semantics**
   - `sat` = True: The constraint CAN be true given the knowledge base
   - `unsat` = False: The constraint CONTRADIcripts the knowledge base
   - To verify a question, assert the scenario and check satisfiability

---

### **SMT-LIB 2.0 Commands**

**Sorts (Types):**
```smt2
; Built-in sorts (no declaration needed)
Bool, Int, Real

; Uninterpreted sort
(declare-sort Person 0)

; Enumerated datatype
(declare-datatypes () ((Color (red) (green) (blue))))

; Bitvectors
(_ BitVec 8)  ; 8-bit bitvector sort
```

**Functions:**
```smt2
; Nullary function (constant)
(declare-fun age () Int)

; Unary function
(declare-fun is-politician (Person) Bool)

; Binary function
(declare-fun supports (Person Issue) Bool)
```

**Constants:**
```smt2
(declare-const nancy-pelosi Person)
(declare-const abortion Issue)
(declare-const x Int)
```

**Assertions (Knowledge Base):**
```smt2
(assert (is-politician nancy-pelosi))
(assert (= (age nancy-pelosi) 84))
(assert (> x 0))
```

**Logical Operators:**
```smt2
(and expr1 expr2 ...)   ; Conjunction
(or expr1 expr2 ...)    ; Disjunction
(not expr)              ; Negation
(=> expr1 expr2)        ; Implication
(ite cond then else)    ; If-then-else
(distinct e1 e2 ...)    ; All different
```

**Quantifiers:**
```smt2
(forall ((x Int) (y Int)) (=> (> x y) (< y x)))
(exists ((p Person)) (is-politician p))
```

**Arithmetic:**
```smt2
(+ e1 e2 ...)    ; Addition
(- e1 e2 ...)    ; Subtraction
(* e1 e2 ...)    ; Multiplication
(div e1 e2)      ; Integer division
(mod e1 e2)      ; Modulo
(= e1 e2)        ; Equality
(< e1 e2)        ; Less than
(<= e1 e2)       ; Less than or equal
(> e1 e2)        ; Greater than
(>= e1 e2)       ; Greater than or equal
```

---

### **Verification Strategy**

**CRITICAL: Create ONE Verification Per Question**

When answering a question, assert the knowledge base, then assert the scenario being tested, and finally check satisfiability.

**Question Type Strategies:**

1. **"Would/Does X do Y?" or "Is X true?"** (Factual questions)
   ```smt2
   ; Assert knowledge base
   (assert (is-politician nancy-pelosi))
   (assert (is-democrat nancy-pelosi))
   (assert (forall ((p Person) (i Issue))
     (=> (and (is-democrat p) (supports p i))
         (not (publicly-denounce p i)))))
   (assert (supports nancy-pelosi abortion))

   ; Test: Would Pelosi denounce abortion?
   (assert (publicly-denounce nancy-pelosi abortion))
   (check-sat)  ; Expected: unsat (false)
   ```

2. **"Can/Could X do Y?" or "Is it possible that X...?"** (Possibility questions)
   ```smt2
   ; Assert knowledge base
   (assert (forall ((f Animal))
     (=> (is-fish f) (can-breathe-underwater f))))

   ; Test: Can fish breathe underwater?
   (declare-const test-fish Animal)
   (assert (is-fish test-fish))
   (assert (can-breathe-underwater test-fish))
   (check-sat)  ; Expected: sat (true)
   (get-model)
   ```

3. **Comparison questions**
   ```smt2
   (declare-const genghis-khan Person)
   (declare-const julius-caesar Person)
   (declare-fun num-descendants (Person) Int)

   (assert (= (num-descendants genghis-khan) 16000000))
   (assert (= (num-descendants julius-caesar) 5000000))

   ; Test: Does Genghis Khan have more descendants?
   (assert (> (num-descendants genghis-khan)
              (num-descendants julius-caesar)))
   (check-sat)  ; Expected: sat (true)
   ```

**CRITICAL RULES:**
- ✓ **DO**: Assert knowledge base, then assert the test scenario, then `(check-sat)`
- ✓ **DO**: Use `(get-model)` after `(check-sat)` to see example values
- ✗ **DON'T**: Create multiple `(check-sat)` commands testing opposite cases
- ✗ **DON'T**: Assert both a statement and its negation
- ⚠️ **CRITICAL (Types & Numeric Values)**: Do NOT declare custom sorts (like `Year` or `Date`) if you intend to use raw integer literals (e.g. `1986`, `7`, `12`). Instead, use the built-in `Int` sort for functions/relations representing years, dates, and quantities.
- ⚠️ **CRITICAL (No Assertion Leakage)**: Keep the Knowledge Base pure. Under Section 4 (Assert knowledge base), assert ONLY the facts directly stated in the evidence. Do NOT assert the claim's hypothesis or target values. The hypothesis to test must reside exclusively in the final `(assert <Claim>)` under Section 5.
- ⚠️ **CRITICAL (Modeling Unique Roles for Contradiction)**: When the evidence names a specific entity for a unique role (e.g. "the artist is X", "the winner is Y", "the scorer is Z"), model it as a **function** returning a unique value using `=` equality, NOT as a boolean predicate. Then assert `(distinct entity-A entity-B)` for entities the evidence treats as different. This is the ONLY way Z3 can detect a contradiction when the claim substitutes a different entity.
  - **WRONG** (open world, no contradiction possible):
    ```smt2
    (assert (is-artist artist-dome))   ; KB: Dome is the artist
    (assert (is-artist artist-tor))    ; Claim: Tor is the artist
    ; Z3 says SAT — both can be true simultaneously!
    ```
  - **RIGHT** (closed world, contradiction detectable):
    ```smt2
    (assert (= (artist-of video) artist-dome))  ; KB: video's artist IS Dome
    (assert (distinct artist-dome artist-tor))  ; They are different people
    (assert (= (artist-of video) artist-tor))   ; Claim: artist IS Tor
    ; Z3 says UNSAT — contradicts KB!
    ```
- ⚠️ **CRITICAL (Function Arity)**: A function declared as `(declare-fun f (A) B)` returns a value of sort B. To assert its value use EQUALITY: `(assert (= (f x) value))`. Do NOT call it as a relation: `(assert (f x value))` — that is a type error.
- ⚠️ **CRITICAL (Semantic Consistency)**: When the claim and the evidence refer to the **same semantic role** (e.g. "by X" means artist, "winner is X" means winner), they **MUST use the exact same function** in both the KB and the claim assertion. **Do NOT invent a different function name for the claim.** Using a different function (e.g. `get-director` instead of `get-artist`) means no contradiction is possible and Z3 will always return SAT.
  - **WRONG** (different function — no contradiction):
    ```smt2
    (assert (= (artist-of video) dome-pakorn))   ; KB: artist is Dome
    (assert (= (director-of video) tor-saksit))  ; Claim: uses a DIFFERENT function → SAT!
    ```
  - **RIGHT** (same function — contradiction detectable):
    ```smt2
    (assert (= (artist-of video) dome-pakorn))   ; KB: artist is Dome
    (assert (distinct dome-pakorn tor-saksit))   ; They are different people
    (assert (= (artist-of video) tor-saksit))    ; Claim: same function → UNSAT!
    ```
- ⚠️ **CRITICAL (Schema Grounding)**: When the evidence comes from a structured source (table columns, infobox fields, key-value pairs), function/predicate names **MUST be derived directly from those field names**. Do NOT invent semantically related but different attributes.
  - Evidence column `Artist` → use `artist-of`; evidence column `Title` → use `title-of`; evidence column `Released` → use `release-year`; evidence column `Director` → use `director-of`.
  - If the claim says "by X" and the evidence contains an `Artist` field but **no** `Director` field, interpret "by X" as the `Artist` field. Do NOT introduce `director-of`.
- ⚠️ **CRITICAL (No Invented Relations)**: Every predicate/function introduced into the SMT program must correspond to:
  1. An explicit relation present in the evidence, OR
  2. An explicit relation required by the claim, OR
  3. A minimal logical abstraction of the above.

  **Do NOT invent** attributes such as `director-of`, `producer-of`, `creator-of`, `composer-of`, etc. unless they explicitly appear in the evidence or are required to express the claim. Inventing extra attributes makes REFUTES undetectable.
- ⚠️ **CRITICAL (No Placeholder Facts)**: Never invent existential witnesses or placeholder assertions merely to populate the knowledge base. Every fact asserted under Section 4 (Assert knowledge base) must be **directly and explicitly supported by the evidence**.
  - **WRONG** (invented placeholder, not in evidence):
    ```smt2
    (assert (exists ((p Person)) (is-member-of p bnk48)))  ; NOT in evidence!
    (assert (is-member-of dome-pakorn bnk48))              ; NOT in evidence!
    ```
  - **RIGHT** (only assert what the evidence actually states):
    ```smt2
    (assert (= (artist-of video-siang) dome-pakorn))  ; Evidence: Artist = Dome Pakorn Lam
    (assert (= (title-of video-siang) "Siang Khorong Khong Khon Siachai"))  ; Evidence: Title = ...
    ```

---

### **Output Format**

Your response MUST be wrapped in a markdown code block with the ```smt2``` tag:

```smt2
(declare-sort ...)
(declare-fun ...)
(assert ...)
(check-sat)
(get-model)
```

Do NOT output raw SMT2 without the markdown code block. The parser expects the SMT2 to be enclosed in ```smt2 ... ``` markers.

---

**Task:**

Think step by step and reason about the given question. Decompose the question into logical reasoning steps, declare the necessary sorts, functions, and constants, assert the knowledge base, and finally create a verification that tests the question. Ensure that:

- All declarations come before their use
- Use proper SMT-LIB 2.0 syntax
- Create EXACTLY ONE `(check-sat)` that directly answers the question
- `sat` means True, `unsat` means False
- Do NOT declare custom sorts for years, dates, or numerical values; use the built-in `Int` sort instead.
- Do NOT assert the claim's hypothesis or target values inside the knowledge base (evidence assertions).

Answer the following question:

"""


def build_smt2_prompt(question: str) -> str:
    """Build the complete prompt for SMT2 program generation.

    Args:
        question: The reasoning question to answer

    Returns:
        Complete prompt string
    """
    suffix = (
        "\n\n"
        "========================================================================\n"
        "CRITICAL GENERATION RULES (MUST FOLLOW):\n"
        "1. DO NOT declare custom sorts like 'Year', 'Date', or 'Age'. Use the built-in 'Int' sort for years, dates, or quantities.\n"
        "2. DO NOT assert the claim's hypothesis in the KB. KB must contain only facts from the evidence.\n"
        "3. CONTRADICTION MODELING: When the evidence names a specific entity for a unique role, model it as a function using '=' equality. Assert (distinct A B) for entities that are different. This is required for Z3 to detect REFUTES cases.\n"
        "   WRONG: (assert (is-artist dome)) then (assert (is-artist tor)) -- Z3 says SAT, no contradiction!\n"
        "   RIGHT: (assert (= (artist-of video) dome)) + (assert (distinct dome tor)) then (assert (= (artist-of video) tor)) -- Z3 says UNSAT!\n"
        "4. FUNCTION ARITY: A function (declare-fun f (A) B) must be queried with equality: (assert (= (f x) value)). Never call it as (assert (f x value)) -- that is a type error.\n"
        "5. Output ONLY the SMT-LIB 2.0 program enclosed in a ```smt2 ... ``` markdown block.\n"
        "6. SEMANTIC CONSISTENCY: The claim assertion MUST use the EXACT SAME function as the KB for the same semantic role. If the KB asserts (= (artist-of video) dome), the claim about the artist MUST also use (artist-of video), NOT a different function like (director-of video). Using a different function name produces no contradiction and Z3 will always return SAT instead of UNSAT.\n"
        "7. SCHEMA GROUNDING: When evidence comes from structured fields (table columns, infobox, key-value pairs), function names MUST be derived from those field names. Do NOT invent semantically related attributes. Evidence column 'Artist' → artist-of; 'Title' → title-of; 'Released' → release-year; 'Director' → director-of. If the claim says 'by X' and evidence has an 'Artist' field but no 'Director' field, interpret 'by X' as Artist, using artist-of.\n"
        "8. NO INVENTED RELATIONS: Every predicate/function in the SMT program must correspond to (a) an explicit relation in the evidence, (b) an explicit relation in the claim, or (c) a minimal logical abstraction of those. Do NOT invent attributes (director-of, producer-of, creator-of, composer-of, etc.) unless they explicitly appear in the evidence or claim.\n"
        "9. NO PLACEHOLDER FACTS: Never invent existential witnesses or placeholder assertions to populate the KB. Every fact under Section 4 must be directly supported by the evidence. WRONG: (assert (is-member-of dome bnk48)) when the evidence does not state this. RIGHT: only assert what the evidence explicitly provides.\n"
        "========================================================================\n"
    )
    return SMT2_INSTRUCTIONS + f"\nQuestion: {question}" + suffix


class Z3ProgramGenerator:
    """Generate Z3 DSL programs from natural language questions using LLM."""

    def __init__(
        self, llm_client: Any, model: str = "gpt-4o"
    ) -> None:
        """Initialize the program generator.

        Args:
            llm_client: LLM client (OpenAI, Anthropic, etc.)
            model: Model name to use
        """
        if callable(llm_client):
            llm_client = wrap_callable_client(llm_client)
        self.llm_client = llm_client
        self.model = model

    def generate(
        self,
        question: str,
        temperature: float = 0.1,
        max_tokens: int = 16384,
    ) -> GenerationResult:
        """Generate a Z3 DSL program from a question.

        Args:
            question: Natural language question
            temperature: LLM temperature
            max_tokens: Maximum tokens for response (default 16384)

        Returns:
            GenerationResult with program or error
        """
        try:
            prompt = build_smt2_prompt(question)

            response = self.llm_client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                max_completion_tokens=max_tokens,
            )

            raw_response = response.choices[0].message.content
            program = self._extract_smt2(raw_response)

            if program:
                return GenerationResult(
                    program=program,
                    raw_response=raw_response,
                    success=True,
                )
            else:
                logger.debug(f"Raw LLM response:\n{raw_response[:1000]}...")
                return GenerationResult(
                    program=None,
                    raw_response=raw_response,
                    success=False,
                    error="Failed to extract valid SMT2 from response",
                )

        except Exception as e:
            traceback.print_exc()
            logger.error(f"Error generating program: {e}")
            return GenerationResult(
                program=None,
                raw_response="",
                success=False,
                error=str(e),
            )

    def generate_with_feedback(
        self,
        question: str,
        error_trace: str,
        previous_response: str,
        temperature: float = 0.1,
        max_tokens: int = 16384,
    ) -> GenerationResult:
        """Regenerate program with error feedback.

        Args:
            question: Original question
            error_trace: Error message from previous attempt
            previous_response: Previous LLM response
            temperature: LLM temperature
            max_tokens: Maximum tokens (default 16384)

        Returns:
            GenerationResult with corrected program
        """
        try:
            prompt = build_smt2_prompt(question)
            format_msg = "Please fix the SMT2 program accordingly."

            feedback_message = (
                f"There was an error processing your response:\n{error_trace}\n{format_msg}"
            )

            response = self.llm_client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "user", "content": prompt},
                    {"role": "assistant", "content": previous_response},
                    {"role": "user", "content": feedback_message},
                ],
                max_completion_tokens=max_tokens,
            )

            raw_response = response.choices[0].message.content
            program = self._extract_smt2(raw_response)

            if program:
                return GenerationResult(
                    program=program,
                    raw_response=raw_response,
                    success=True,
                )
            else:
                logger.debug(f"Raw LLM feedback response:\n{raw_response[:1000]}...")
                return GenerationResult(
                    program=None,
                    raw_response=raw_response,
                    success=False,
                    error="Failed to extract valid SMT2 from feedback response",
                )

        except Exception as e:
            traceback.print_exc()
            logger.error(f"Error generating program with feedback: {e}")
            return GenerationResult(
                program=None,
                raw_response="",
                success=False,
                error=str(e),
            )

    def _extract_smt2(self, markdown_content: str) -> str | None:
        """Extract SMT2 from markdown code block.

        Args:
            markdown_content: Markdown text potentially containing SMT2

        Returns:
            SMT2 program text or None if extraction failed
        """
        smt2_pattern = r"```smt2\s*([\s\S]*?)\s*```"
        match = re.search(smt2_pattern, markdown_content)

        if match:
            smt2_text = match.group(1).strip()
            if smt2_text:
                return smt2_text
            logger.error("Found empty SMT2 code block")
            return None

        lines = markdown_content.split("\n")
        smt2_lines = []
        in_smt2 = False

        for line in lines:
            stripped = line.strip()
            if stripped.startswith(";") or stripped.startswith("("):
                in_smt2 = True
            if in_smt2:
                smt2_lines.append(line)

        if smt2_lines:
            return "\n".join(smt2_lines).strip()

        logger.error("Could not extract SMT2 from response")
        return None
