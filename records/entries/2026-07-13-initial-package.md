# 2026-07-13 - Initial portable package

Date:
- 2026-07-13

Requested by:
- User

Reason:
- Reuse the custom local SQLite/FTS and Markdown continuity system on another Pi agent.

Summary:
- Extracted the custom implementation into a code-only Pi package.
- Replaced machine-specific paths with environment-configurable defaults.
- Kept generated memory and private source data outside Git.

Verification:
- See the matching worklog and Git commit verification.

Rollback:
- Remove the Pi package and optional CLI symlink; delete the generated index only if no longer wanted.
