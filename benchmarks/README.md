# Measuring Visceral

Run `make bench` from the repository root for the native workloads below. For comparisons, reference measurements and regression investigations, follow the [benchmark skill](../.agents/skills/pdf-benchmark/SKILL.md).

## Workloads

The [byte benchmarks](features/byte_class.blood) time each predicate separately over bytes 0 through 255 in order. One iteration checks 256 inputs. `black_box` keeps the inputs opaque to the compiler. The timed work includes the loop and a check of the hit count.

`bench_byte_classes_hello` calls all three predicates on each of the 44 decoded bytes of the sample page. It counts 10 whitespace bytes, 3 delimiters and 31 regular bytes. The space inside `(Hello, Blood!)` counts too. Throughput counts each input byte once. This measures raw classification without tokenization or string handling.

[`bench_boundaries`](features/boundaries.blood) scans `BT/F1 18 Tf% choose a font\r\nET` through EOF. Throughput counts all 30 decoded bytes once, including the comment and CRLF. The timed loop checks the final cursor and a checksum of all six ranges and their kinds. Run it alone with `blood --frozen bench -k bench_boundaries`. It measures outer scanning without literal or operator handling.

The [number benchmark](features/number.blood) reads `+17`, `-98`, `34.5`, `+123.6`, `4.`, `-.002` and `0.0` as seven independent words. One iteration counts 26 token bytes and includes checking each object's kind and exact value. Token boundaries are supplied. There is no scanning, operator dispatch or whole-document parse.

[`bench_xref`](features/xref.blood) reads a synthetic three-subsection suffix with reordered numbers, a live address and two free links. Each iteration counts the 118 bytes from `xref` through the final LF, including the supplied trailer span. It checks footer discovery, table parsing, the dictionary handoff, row data and source positions. The benchmark supplies the dictionary end and hybrid flag. It excludes dictionary parsing, revision merging and dereferencing.

The [zlib benchmark](features/flate.blood) inflates 52 encoded bytes to 44 decoded bytes. Throughput counts **decoded** bytes. Fixture construction happens outside the loop. The [pypdf baseline](reference.py) measures parsing and converting instructions to the test representation. Full-file runs include opening the in-memory PDF, resolving its page and reading its content. They exclude disk I/O. These are different operations. No direct speed comparison between them is valid.

The [comparison script](compare.py) needs Python 3.12 or later. It exports the base using `git archive`, leaves the checkout alone, uses one Blood worker and samples each native benchmark 30 times. The report in `.benchmarks/comparison.json` includes sample times and revision information. A new benchmark or changed input size is listed separately.

Hosted CI checks benchmark execution only. The tiny fixtures establish repeatability, with no claim about throughput on a collection of real documents.

The [plain token benchmark](features/plain.blood) scans the same 44-byte greeting into a preallocated output buffer.
Each iteration starts between tokens, checks success and consumes the mark for the opening parenthesis.
The [browser race](../playground/README.md#live-race) measures two workers contending for CPU on one device.
Use the native comparison above for changes between commits.

[`bench_instructions`](features/instructions.blood) assembles ten typed greeting tokens and checks EOF,
the five operators and a checksum of keyword and operand offsets. Throughput counts only the ten
keyword bytes read by the assembler. Tokenization and operand validation happen outside this workload.

## Adding workloads

Add `bench_*` functions with a `mut b: std.perf.Bencher` parameter and a `u64` return value. Keep I/O and fixture setup outside `while b.step()`. Feed the result into the checksum and fail on unexpected errors. Record which bytes the throughput measures.

Once the parser exists, add a whole-document benchmark that produces all page operations from fixed in-memory file bytes. Check the results against the hand-written expectations before timing. Keep the microbenchmarks for detecting local cost changes. The comparison script discovers new workloads through `blood bench`.
