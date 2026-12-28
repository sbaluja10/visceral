# Optional ToUnicode integration

The [adapter and test](extraction_tounicode.blood.in) use two independently authored synthetic maps.
Run against a trusted local revision with the Blood ToUnicode reader. Only its two source files enter
the temporary package. The normal suite uses independent providers and needs no sibling branch.

From the repository root, with the reader commit available locally, run

```sh
(
  set -eu
  cmap=2805864619ceb254fa38f24c385b3f40969b1179
  tmp=$(mktemp -d)
  trap 'rm -rf "$tmp"' EXIT
  cp -R package.blood package.lock src "$tmp/"
  git archive "$cmap" src/cmap_syntax.blood src/tounicode.blood | tar -x -C "$tmp"
  cp tests/integration/extraction_tounicode.blood.in "$tmp/integration_tests.blood"
  cd "$tmp"
  for engine in native vm; do
    BLOOD_NO_VERDICT_CACHE=1 blood --frozen test --engine "$engine" -k 'extract with the real ToUnicode reader'
  done
)
```

The provider forwards the exact code bytes. Mapping-definition offsets belong to the CMap,
while the records returned by extraction preserve the source spans of the shown codes.
