# Forge -> Glimmer Handoff

**PRODUCT INCOMPLETE pending active-turn acceptance.** The standalone context
guard RC on `forge/standalone` implements measurement, identity validation,
thresholds, steering and durable reservations. See PROJECT_STATUS.md for
build provenance and README.md for configuration and rollback.

Source and installed CLI each passed 13 tests on Python 3.15 with disposable
HTTP and Unix WebSocket servers. Wheel installation and pip check passed.
The systemd unit validated with a temporary executable substitution only.
No live services were changed. Python 3.11 and live active-turn behavior are unverified.

## Live idle dry run

Installed RC from 35fcc3c5d7ac91b3b2f74a28c72db4dc1ddf442d with a temporary
configuration and resolved socket target. One idle thread, exact model match
and one idle slot retaining 79,004 of 131,072 tokens. The dry-run command
returned INFO idle slot, exit 0. No reservation or instruction. README updated.
No runtime edits, deployment or rollback needed. Active testing deferred.

Exclusive provider mapping is essential. Unconfirmed sends retain their
reservation to prevent duplicates. Inspect affected turns manually and
preserve state when disabling the watcher. No release or merge authorized.

Next action, subject to separate authorization, is a read-only dry-run on
a known active dedicated pair to verify target and counters.

## README update

Updated the About description and Astra 6.3 credit. The approved full
screenshot matches the supplied PNG by SHA-256 and illustrates a reference
guard. No runtime changes or new active-turn evidence. Reverting the README
change would leave the image in Git history. Next check the default README
and image on GitHub.
