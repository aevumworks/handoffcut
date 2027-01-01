# Build and consume the local npm package

HandoffCut's research repository contains many experimental matrices,
tests, Python receipts and generated visuals. Those remain available in
the source archive. A JavaScript consumer does not need to install the
entire research repository or invoke model providers.

The explicit package file roster now includes the Node CLI runtime,
its transitive modules, three small fictional solver fixtures, license
and README plus this installation guide. It retains the existing package imports and exposes the
bounded cycle-origin record as `handoffcut/json-reference-tree-receipt`.
The other research utilities remain source-checkout tools, not
installed package exports.

## Verified local use

From a trusted source checkout with Node.js 20+ and npm:

```sh
npm pack --ignore-scripts
```

Then in a separate, empty project directory (replace the path with
the local tarball you just built):

```sh
npm install --offline --ignore-scripts --no-audit --no-fund /path/to/handoffcut-0.1.0.tgz
```

This does not publish to npm. For a Windows or Linux source-checkout
acceptance test use:

```sh
npm run test:package
```

The actual smoke test builds a tarball in a temporary directory, checks
the 20 exact declared members, then checks a second pack with a
fictional unrelated developer-local file (it must be excluded).
A clean offline consumer installs the first tarball, runs the installed
CLI entry point ten times across every command, and exercises three
package imports including the real cycle ledger.
No package registry, model provider, account or API key is needed.
All test files are created in and cleaned up from test-owned temporary
directories. No external release, signing, or cross-toolchain binary
equivalence is asserted.

## Local measurement

With npm 11.21.3 and Node 24.24.0 on Linux, the actual earlier
source snapshot package contained 993 entries, 851,578 compressed bytes
and 4,023,459 unpacked bytes. The new explicit roster produced 20
entries (about 30 KB compressed, about 82 KB unpacked) while all CLI and
public import tests passed. On Node 20.0.0/npm 9.6.4 the same ten CLI calls and three imports also passed.
Older npm automatically included nested README files; these two are now explicitly
listed so both tested npm generations have the same 20-member roster. Exact bytes depend on the source snapshot,
checkout and npm implementation. The full source archive and historical
HTML release stay separate from this local development package.
