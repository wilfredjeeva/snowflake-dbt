#!/usr/bin/env bash
# List this feature's files that are on the tested TEST merge, still differ
# from main, and need to be included even when this merge's own patch is small.
#
# Case: PR1 merges into test (full model change), TEST fails, no promote.
#       PR2 on the same branch merges a tiny dummy edit. git diff M^1 M for
#       PR2 is only the dummy, so cherry-pick onto main would drop PR1.
#
# Happy path (first successful merge): every feature file is already in
# M^1...M, so after filtering "not already matching main" the caller still
# cherry-picks them; this script's extra checkouts are no-ops / same bytes.
#
# Usage:
#   ci_stranded_feature_files.sh <merge_sha> <main_ref> <sql|promote>
#     sql     -> models|snapshots|tests *.sql
#     promote -> those sql files + *.yml/*.yaml except _src_*
#
# On any uncertainty, prints nothing (fail open) so the existing cherry-pick
# remains the only promote path.
set -euo pipefail

MERGE_SHA="${1:-}"
MAIN_REF="${2:-origin/main}"
MODE="${3:-promote}"

if [ -z "$MERGE_SHA" ]; then
  exit 0
fi
if ! git rev-parse -q --verify "${MERGE_SHA}^{commit}" >/dev/null; then
  exit 0
fi
# Need a merge commit into test (parent1 = prior test, parent2 = feature tip).
if ! git rev-parse -q --verify "${MERGE_SHA}^2" >/dev/null; then
  exit 0
fi
if ! git rev-parse -q --verify "$MAIN_REF" >/dev/null; then
  echo "ci_stranded_feature_files: ${MAIN_REF} missing; skip" >&2
  exit 0
fi

SOURCE=$(git rev-parse "${MERGE_SHA}^2")

fp_list=$(mktemp)
merge_names=$(mktemp)
touched=$(mktemp)
trap 'rm -f "$fp_list" "$merge_names" "$touched"' EXIT

# First-parent history of test through this merge (includes PRIOR_TEST).
git rev-list --first-parent "$MERGE_SHA" > "$fp_list"
# Files this merge already introduces into test (happy-path cherry-pick set).
git diff --name-only "${MERGE_SHA}^1" "$MERGE_SHA" > "$merge_names"

# Walk the feature tip back along first-parent only until we hit test's
# first-parent history. Do NOT use "is-ancestor of PRIOR_TEST": an earlier
# failed merge of this same branch makes the previous feature tip an ancestor
# of test via parent2, and that would stop the walk at the dummy commit only.
walk=$SOURCE
branch_point=""
commits=()
for _ in $(seq 1 500); do
  if grep -qx "$walk" "$fp_list"; then
    branch_point=$walk
    break
  fi
  commits+=("$walk")
  if ! parent=$(git rev-parse --verify "${walk}^1" 2>/dev/null); then
    break
  fi
  walk=$parent
done

if [ -z "$branch_point" ] || [ "${#commits[@]}" -eq 0 ]; then
  exit 0
fi

for c in "${commits[@]}"; do
  # Skip merge commits on the feature line (they can pull unrelated trees).
  if git rev-parse -q --verify "${c}^2" >/dev/null; then
    continue
  fi
  git diff-tree --no-commit-id --name-only -r "$c" >> "$touched" || true
done

in_scope() {
  local path="$1"
  case "$path" in
    datahub_refinery/models/*|datahub_refinery/snapshots/*|datahub_refinery/tests/*) ;;
    *) return 1 ;;
  esac
  case "$path" in
    *.sql) return 0 ;;
    *.yml|*.yaml)
      [ "$MODE" = "promote" ] || return 1
      case "$(basename "$path")" in
        _src_*) return 1 ;;
      esac
      return 0
      ;;
    *) return 1 ;;
  esac
}

# Process substitution (not a pipe): git/grep must not consume the file list
# on stdin, which hangs the loop on some runners.
while IFS= read -r path; do
  [ -z "$path" ] && continue
  in_scope "$path" || continue
  # sql mode lists EXTRAS only (merge patch is already in CHANGED).
  # promote mode lists every feature file that still differs from main so we
  # can checkout the full tested blob. A dummy comma in the same file is in
  # the merge patch; cherry-pick would only apply that comma onto main's old
  # content, so promote must overwrite with the tested file.
  if [ "$MODE" = "sql" ] && grep -Fxq "$path" "$merge_names" </dev/null; then
    continue
  fi
  # Already identical on main and the tested merge - nothing to promote/build.
  if git diff --quiet "$MAIN_REF" "$MERGE_SHA" -- "$path" </dev/null 2>/dev/null; then
    continue
  fi
  printf '%s\n' "$path"
done < <(sort -u "$touched")
