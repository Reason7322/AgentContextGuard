# Forge -> Glimmer Handoff

**PRODUCT INCOMPLETE pending live acceptance.** The standalone context
guard RC on `forge/standalone` implements measurement, identity validation,
thresholds, steering and durable reservations. See PROJECT_STATUS.md for
build provenance and README.md for configuration and rollback.

Source and installed CLI each passed 13 tests on Python 3.15 with disposable
HTTP and Unix WebSocket servers. Wheel installation and pip check passed.
The systemd unit validated with a temporary executable substitution only.
No live services were changed. Python 3.11 and live compatibility are unverified.

Exclusive provider mapping is essential. Unconfirmed sends retain their
reservation to prevent duplicates. Inspect affected turns manually and
preserve state when disabling the watcher. No release or merge authorized.

Next action, subject to separate authorization, is a read-only dry-run on
a known active dedicated pair to verify target and counters.
