#!/usr/bin/env bash
set -euo pipefail
tag=${RELEASE_TAG:?}
[[ "$tag" =~ ^v[0-9]+\.[0-9]+\.[0-9]+(-[a-zA-Z0-9.-]+)?$ ]] || exit 1
gh api "repos/$GITHUB_REPOSITORY/git/ref/tags/$tag" >/dev/null
if gh release view "$tag" --json isDraft > "$RUNNER_TEMP/release.json"; then
  jq -e '.isDraft' "$RUNNER_TEMP/release.json" >/dev/null || { echo 'Refusing to overwrite a published release'; exit 1; }
else
  notes=".github/releases/$tag.md"
  args=(--generate-notes)
  if [[ -f "$notes" ]]; then args=(--notes-file "$notes"); fi
  if [[ "$tag" == *-* ]]; then args+=(--prerelease); fi
  gh release create "$tag" --verify-tag --draft --title "SpireTerminal $tag" "${args[@]}"
fi
cd dist
files=(SpireTerminal-win-x64.zip)
if gh release view "$tag" --json assets --jq '.assets[].name' | grep -Fxq 'SpireNet-win-x64.zip'; then
  gh release download "$tag" --pattern SpireNet-win-x64.zip
  sha256sum SpireTerminal-win-x64.zip SpireNet-win-x64.zip >SHA256SUMS.txt
else
  sha256sum SpireTerminal-win-x64.zip >SHA256SUMS.txt
fi
files+=(SHA256SUMS.txt)
gh release upload "$tag" --clobber "${files[@]}"
gh release view "$tag" --json assets > "$RUNNER_TEMP/assets.json"
for f in "${files[@]}"; do
  digest="sha256:$(sha256sum "$f" | cut -d' ' -f1)"
  jq -e --arg n "$f" --arg d "$digest" '.assets[] | select(.name==$n and .digest==$d and .state=="uploaded")' "$RUNNER_TEMP/assets.json" >/dev/null
done
gh release edit "$tag" --draft=false
