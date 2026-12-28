#!/usr/bin/env bash
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
root="$(mktemp -d)"
trap 'rm -rf "$root"' EXIT
mkdir -p "$root/services" "$root/utils"
base=https://raw.githubusercontent.com/google-gemini/gemini-cli/65067659da4db7a7f354379b7aa118b3cf2b749a/packages/core/src/services
curl -fsSL --max-time 30 "$base/trackerService.ts" -o "$root/services/trackerService.ts"
curl -fsSL --max-time 30 "$base/trackerTypes.ts" -o "$root/services/trackerTypes.ts"
(cd "$root"; printf '%s\n' '21ee1d2ad5970c816063c45865d4cdc5dcb37b487c4c96d3651147c6c48a01b0  services/trackerService.ts' '3738102d5d96b5d7b669151ce8377061f0d8ed4422afeea43bf899568e12d0c0  services/trackerTypes.ts' | sha256sum -c - >&2)
printf 'export const debugLogger = { warn() {} };\n' > "$root/utils/debugLogger.ts"
printf 'export const coreEvents = { emitFeedback() {} };\n' > "$root/utils/events.ts"
printf 'export {TrackerService} from "./services/trackerService.js";\nexport {TaskStatus, TaskType} from "./services/trackerTypes.js";\n' > "$root/entry.ts"
npm install --prefix "$root" --cache "$root/npm-cache" --ignore-scripts --no-audit --no-fund --no-save zod@3.25.76 esbuild@0.25.12 >&2
(cd "$root"; ./node_modules/.bin/esbuild entry.ts --bundle --platform=node --format=esm --outfile=tracker.mjs)
timeout 50 node "$here/replay.mjs" "$root/tracker.mjs"
