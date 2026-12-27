# Measuring Visceral

Run benchmarks from the repository root on a quiet machine with the same compiler and inputs. First run the [correctness and verification checks](../README.md#run-the-checks).

| Command | Workload |
| --- | --- |
| `make bench` | Blood byte classifiers, plain token scanner and standard library zlib decoder. |
| `make compare BASE=HEAD` | Native benchmarks from a trusted Git revision and the working tree. |
| `make bench-reference PYTHON=.venv/bin/python` | pypdf on the decoded stream and both complete PDF files. |

The [byte benchmarks](features/byte_class.blood) time each predicate separately over bytes 0 through 255 in order. One iteration checks 256 inputs. `black_box` keeps the inputs opaque to the compiler. The timed work includes the loop and a check of the hit count.

`bench_byte_classes_hello` calls all three predicates on each of the 44 decoded bytes of the sample page. It counts 10 whitespace bytes, 3 delimiters and 31 regular bytes. The space inside `(Hello, Blood!)` counts too. Throughput counts each input byte once. This measures raw classification without tokenization or string handling.

The [zlib benchmark](features/flate.blood) inflates 52 encoded bytes to 44 decoded bytes. Throughput counts **decoded** bytes. Fixture construction happens outside the loop. The [pypdf baseline](reference.py) measures parsing and converting instructions to the test representation. Full-file runs include opening the in-memory PDF, resolving its page and reading its content. They exclude disk I/O. These are different operations. No direct speed comparison between them is valid.

The [comparison script](compare.py) needs Python 3.12 or later. It exports the base using `git archive`, leaves the checkout alone, uses one Blood worker and samples each native benchmark 30 times. It reports changes in median time and allocations. The full report in `.benchmarks/comparison.json` also contains p95, throughput, heap traffic, peak memory, sample times and revision information. A new benchmark or changed input size is listed separately. Check that equal-sized inputs still describe the same work.

Treat 5% and 10% slowdowns as provisional thresholds for rerunning and investigating, respectively. Review sustained regressions and allocation increases. Hosted CI checks benchmark execution only. The tiny fixtures establish repeatability, with no claim about throughput on a collection of real documents.

The [plain token benchmark](features/plain.blood) scans the same 44-byte greeting into a preallocated output buffer.
Each iteration starts between tokens, checks success and consumes the mark for the opening parenthesis.
The [browser race](../playground/README.md#live-race) measures two workers contending for CPU on one device.
Use the native comparison above for changes between commits.

## Adding workloads

Add `bench_*` functions with a `mut b: std.perf.Bencher` parameter and a `u64` return value. Keep I/O and fixture setup outside `while b.step()`. Feed the result into the checksum and fail on unexpected errors. Record which bytes the throughput measures.

Once the parser exists, add a whole-document benchmark that produces all page operations from fixed in-memory file bytes. Check the results against the hand-written expectations before timing. Keep the microbenchmarks for detecting local cost changes. The comparison script discovers new workloads through `blood bench`.
