# Fact-Checking System

This repository provides an automated fact-checking system designed to evaluate complex, multi-hop claims against structured information (text and tables) using a neuro-symbolic approach.

## What It Does

### Claim Decomposition
Automatically breaks down intricate, multi-layered human statements into separate, standalone atomic subclaims, each focusing on a single verifiable fact or relation.

### Structured Evidence Processing
Flattens and normalizes unstructured Wikipedia text alongside deep, multi-layered data tables (mapping column headers to values) into standardized contextual data blocks.

### Logic Generation
Translates natural language statements and their associated evidence into strict First-Order Logic (FOL) formulas represented in the SMT-LIB v2 (SMT2) format.

### Mathematical Verification
Executes the generated SMT2 programs using the Z3 Solver to perform formal logical reasoning and determine one of three verdicts:

- **SUPPORTS** – The evidence explicitly or logically entails the claim.
- **REFUTES** – The evidence directly contradicts or falsifies the claim.
- **NOT ENOUGH INFO (NEI)** – The evidence contains partial information but is insufficient to verify or refute the claim.

### Incremental Output Handling
Sequentially appends evaluation results to output files while automatically:

- Skipping previously processed records.
- Recovering from interrupted or corrupted output logs.
- Preventing duplicate evaluations during resumed executions.