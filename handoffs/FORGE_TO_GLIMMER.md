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

## 1.0.0rc2 interactive setup

The setup command discovers profile socket and provider hints, verifies a
single loaded thread and llama.cpp slot, previews settings and writes a new
private TOML file only after explicit confirmation. No existing files replaced.

Source and installed wheel each passed 19 tests with Python 3.15.3 and
websockets 15.0.1 using disposable services. Ran unittest discover -s tests
and repeated outside the checkout with GUARD_CLI set to the installed command.
Local pip wheel --no-build-isolation --no-deps SHA-256
`d38e5d2fb98fc07d3de137fd48507e243798ecf2c06cef7f8cd4fe4b2690dcab`.
No known fixture failures. Live wizard and active steering remain unverified.
No deployment. To roll back, retain the previous installation and config.
RC2 was integrated at 734fdbea7f2d4da06c674b1b6fec2bf15a60c45f.
The v1.0.0rc2 release now appears as Latest with all four original assets.
The README links the AppImage and documents setup, dry-run and watch.
No binary or tag changes. The prerelease flag can be restored independently.
The previous packaged fixture run passed all 19 tests. Live active-turn
delivery remains unverified. Next check the public README download link.
