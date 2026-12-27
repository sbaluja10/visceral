# Measuring Visceral

Run `make bench` from the repository root for the native workloads below. For comparisons, reference measurements and regression investigations, follow the [benchmark skill](../.agents/skills/pdf-benchmark/SKILL.md).

## Workloads

The [byte benchmarks](features/byte_class.blood) time each predicate separately over bytes 0 through 255 in order. One iteration checks 256 inputs. `black_box` keeps the inputs opaque to the compiler. The timed work includes the loop and a check of the hit count.

`bench_byte_classes_hello` calls all three predicates on each of the 44 decoded bytes of the sample page. It counts 10 whitespace bytes, 3 delimiters and 31 regular bytes. The space inside `(Hello, Blood!)` counts too. Throughput counts each input byte once. This measures raw classification without tokenization or string handling.

[`bench_boundaries`](features/boundaries.blood) scans `BT/F1 18 Tf% choose a font\r\nET` through EOF. Throughput counts all 30 decoded bytes once, including the comment and CRLF. The timed loop checks the final cursor and a checksum of all six ranges and their kinds. Run it alone with `blood --frozen bench -k bench_boundaries`. It measures outer scanning without literal or operator handling.

[`bench_literal`](features/literal.blood) decodes one 23-byte literal with nested parentheses, an escaped close, three-digit and short octal escapes, a continuation and an unescaped CRLF. Throughput counts source bytes including both outer delimiters. Each iteration reuses a 12-byte output buffer and checks the exclusive end, count and every decoded byte. It excludes scanning and operator processing.

[`bench_content_tokens`](features/content.blood) scans all 20 bytes of `+2 -3 m .5 -1.25 l S` through EOF.
Each iteration checks the seven kinds and exact numbers, the span checksum and final cursor.
This isolates dispatch with whitespace, regular words and numeric conversion. No byte object reader runs.

The [number benchmark](features/number.blood) reads `+17`, `-98`, `34.5`, `+123.6`, `4.`, `-.002` and `0.0` as seven independent words. One iteration counts 26 token bytes and includes checking each object's kind and exact value. Token boundaries are supplied. There is no scanning, operator dispatch or whole-document parse.

The [hexadecimal string benchmark](features/hex_strings.blood) decodes `<00fF 41\n4>` with an actual LF.
Each iteration counts the 11 encoded bytes once, including brackets and whitespace. It checks the end offset, decoded length and four bytes
`00 ff 41 40` in a preallocated buffer. Run it alone with `blood --frozen bench -k bench_hex_strings`.

The [stream benchmarks](features/streams.blood) call the bounded PDF reader on the greeting with a resolved length of 44 (unfiltered) or 52 (FlateDecode).
Throughput counts 44 decoded bytes in both cases. Each iteration checks the framing, range, cursor and every output byte, including allocation and decoding.
Fixture setup and dictionary resolution are outside the timed work. Run both with `blood --frozen bench -k bench_stream`.

The [TJ benchmark](features/tj.blood) reads the 20 bytes of `[(A) -120 <42> -.25]` into preallocated element and byte buffers. It includes outer scanning, both exact adjustments, copying two prevalidated one-byte strings and checking the output. It excludes string decoding and operator processing. Run `blood --frozen bench -k bench_tj_array`.

The [ASCII85 benchmark](features/ascii85.blood) decodes 30 encoded bytes into 22 preallocated bytes.
Throughput counts encoded bytes including whitespace and `~>`. Each iteration checks success and both counts,
and consumes the last byte. This includes `z`, four full numeric groups and a partial tail.

The [object benchmark](features/objects.blood) reads a 57-byte dictionary with a decimal,
an array, an integer, a comment inside a reference, a nested dictionary, a boolean and a name.
Each iteration checks the end, output counts, reference, subtree boundary and boolean in preallocated
storage. Throughput counts each input byte once. Run `blood --frozen bench -k bench_objects`.
It uses unescaped names and excludes object resolution.

The [zlib benchmark](features/flate.blood) inflates 52 encoded bytes to 44 decoded bytes. Throughput counts **decoded** bytes. Fixture construction happens outside the loop. The [pypdf baseline](reference.py) measures parsing and converting instructions to the test representation. Full-file runs include opening the in-memory PDF, resolving its page and reading its content. They exclude disk I/O. These are different operations. No direct speed comparison between them is valid.

The [comparison script](compare.py) needs Python 3.12 or later. It exports the base using `git archive`, leaves the checkout alone, uses one Blood worker and samples each native benchmark 30 times. The report in `.benchmarks/comparison.json` includes sample times and revision information. A new benchmark or changed input size is listed separately.

Hosted CI checks benchmark execution only. The tiny fixtures establish repeatability, with no claim about throughput on a collection of real documents.

The [plain token benchmark](features/plain.blood) scans the same 44-byte greeting into a preallocated output buffer.
Each iteration starts between tokens, checks success and consumes the mark for the opening parenthesis.
The [browser race](../playground/README.md#live-race) measures two workers contending for CPU on one device.
Use the native comparison above for changes between commits.

The [name benchmark](features/name.blood) reads the three adjacent names in `/F2+0/F#31/#2F#20#ff`.
Each iteration counts 20 encoded bytes including the slashes, reuses a four-byte destination and checks
all three end offsets and all nine decoded bytes. Run it alone with `blood --frozen bench -k bench_names`.

[`bench_instructions`](features/instructions.blood) assembles ten typed greeting tokens and checks EOF,
the five operators and a checksum of keyword and operand offsets. Throughput counts only the ten
keyword bytes read by the assembler. Tokenization and operand validation happen outside this workload.

[`bench_tounicode`](features/tounicode.blood) parses a 180-byte synthetic decoded CMap and checks
three hits and a miss per iteration. It includes allocation, sorting and disposal. The sequential
entry covers 256 codes. Throughput counts the stream once, excluding query bytes. There is no
font selection, filter decoding or whole-document traversal.

[`bench_resolver`](features/resolver.blood) resolves a numeric object by its sparse index entry,
checks identity, value and both spans and adds the exclusive end to the checksum.
Count the 28 bytes from the first header digit through `endobj`, including the comment.
File setup, index construction, xref parsing and traversal are outside the loop.

[`bench_page_tree`](features/page_tree.blood) walks a five-node typed graph with
three leaves. Each iteration includes the example callback, vector construction,
inheritance, identity and count checks, descriptor allocation and a result checksum.
The input has no byte cursor. Report time per tree or trees per second, with no
byte throughput. It excludes dictionary parsing, file lookup and stream decoding.

[`bench_page_objects`](features/page_objects.blood) starts at a catalog with seven
pre-parsed objects. Each iteration includes eight synthetic index lookups with node
and decoded byte copies, validation, inheritance, two pages, an indirect array,
one reused stream and a checksum. Report time per tree or trees per second.
Setup, object parsing, file access, decoding and whole-document work are excluded.

[`bench_indexed_stream`](features/loader.blood) loads an eight-node dictionary and
its indirect length, checks the decoded strings, encoded range and object end,
and consumes a source offset. Allocation and disposal are included. Count 89
bytes per iteration across both objects, excluding the 18 skipped payload bytes,
inter-object LF and trailing percent. Index construction and filtering are outside
the timed loop. Run `blood --frozen bench -k bench_indexed_stream`.

## Whole-file Wasm classification

Build the full offline playground with `make playground`. Use the
[browser test environment](../playground/README.md#test-the-page) to run
`.venv/bin/python playground/benchmark_classify.py`. To compare revisions,
save each generated HTML file and pass both paths to the same script.
Use trusted builds with the same compiler, worker interface and JS reference.
Repeat in reverse order on a quiet device.

The [driver](../playground/benchmark_classify.py) calls the embedded `classify`
export on 1 MiB + 13 bytes of cycling byte values, repeated ASCII syntax and
seeded binary data. Each call produces one mark per byte. After a correctness
check and 16 warmup calls per workload, it measures 21 batches of eight calls.
The median and nearest-rank p95 are per-call times from the batch averages.
Decimal MB/s counts input once. Timing includes calls and accumulating return
counts. Allocation, setup and checks against the JS classifier are outside it.
This isolates one worker without a competing race lane or page processing.

`make test-playground` runs the same checks without benchmark batches or a
speed threshold. It covers short output, input preservation, output guards,
short inputs and all 16 tail lengths above a 64 KiB block. Correct output
alone cannot detect lost vectorization. With Blood 0.0.25, inspect the
release `classify` loop for vector loads, comparisons and stores alongside
the timings. For example, with LLVM's Wasm disassembler on macOS, run

```sh
python3 -c 'from pathlib import Path; from playground.build import build_wasm; Path("build/playground.wasm").write_bytes(build_wasm())'
/usr/bin/objdump -d build/playground.wasm | sed -n '/<classify>:/,/^$/p'
```

## Adding workloads

Add `bench_*` functions with a `mut b: std.perf.Bencher` parameter and a `u64` return value. Keep I/O and fixture setup outside `while b.step()`. Feed the result into the checksum and fail on unexpected errors. Record which bytes the throughput measures.

Once the parser exists, add a whole-document benchmark that produces all page operations from fixed in-memory file bytes. Check the results against the hand-written expectations before timing. Keep the microbenchmarks for detecting local cost changes. The comparison script discovers new workloads through `blood bench`.
