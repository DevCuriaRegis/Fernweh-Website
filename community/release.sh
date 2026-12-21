#!/usr/bin/env bash
# Run from a fresh checkout at the intended commit using an authorized GitHub CLI session.
set -euo pipefail
repo=DevCuriaRegis/Fernweh-Website
tag=v0.3.0
sha=$(git rev-parse HEAD)
test "$(git ls-remote "https://github.com/$repo.git" refs/heads/main | cut -f1)" = "$sha"
base=Fernweh-Website-$tag
out=$(mktemp -d)
git archive --prefix="$base/" -o "$out/$base.zip" "$sha"
git archive --prefix="$base/" "$sha" | gzip -n > "$out/$base.tar.gz"
git show "$sha:community/RELEASE.md" > "$out/notes"
cd "$out"
sha256sum "$base.zip" "$base.tar.gz" > SHA256SUMS
sha256sum -c SHA256SUMS
gh api --method POST "repos/$repo/git/refs" -f ref="refs/tags/$tag" -f sha="$sha" --silent
gh release create "$tag" --repo "$repo" --verify-tag --title "Fernweh Website $tag · The Community Release" --notes-file notes "$base.zip" "$base.tar.gz" SHA256SUMS
