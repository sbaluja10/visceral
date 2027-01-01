# Build and test a release wheel

Use a clean checkout and the [pinned Blood compiler](getting-started.md).
Install the complete compiler archive including its license files. Use
Python 3.12, uv and the host C toolchain. Build on each target host.
The build hook compiles the same worker as the [crawler](crawler.md).

```sh
blood pkg fetch
uv build --python 3.12 --wheel python -o "$PWD/build/wheels"
```

On Linux x86-64, install patchelf and check the libc requirement. Only
ship the repaired wheel if it satisfies the target. The initial release
targets glibc 2.36 or newer.

```sh
uv tool run auditwheel show build/wheels/*linux_x86_64.whl
uv tool run auditwheel repair --plat manylinux_2_36_x86_64 -w build/release build/wheels/*linux_x86_64.whl
```

On Apple Silicon, check the deployment target with
`otool -l build/crawler-worker`. The wheel tag uses the binary's minimum
macOS version. Use the wheel in `build/wheels` directly.

Install only the chosen wheel into a fresh environment. From the checkout
root, replace `WHEEL` with its path and exercise the installed entry point.

```sh
uv venv --python 3.12 build/wheel-test
uv pip install --python build/wheel-test/bin/python --no-index WHEEL
PATH="$PWD/build/wheel-test/bin:/usr/bin:/bin" build/wheel-test/bin/python -I python/test_installed.py -v
```

Keep the release commit, SHA-256 checksums and test logs with the build evidence.
