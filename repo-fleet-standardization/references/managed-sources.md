# Managed sources

Identify the source, the files or sections it owns, and every consumer. Compare the destinations
with the requested targets in both directions. Check for missing entries, stale destinations, and
paths that resolve to the same copy. For shared blocks, distinguish older versions from unrelated
local instructions. Preserve local sections and formatter directives.

Change the source and use the existing sync mechanism only for authorized paths. If the source is
outside scope, report the needed change there. Edit managed copies directly only on request.

Check each affected variant after formatting. Verify that a source change reaches the output and
that a second sync produces no further changes. If a drift check exists, try a stale copy in
isolation. For release-time generation, render a sample and run the receiving project's checks on
it. Record variants you could not verify.
