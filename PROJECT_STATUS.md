# AgentContextGuard — standalone release candidate

**PRODUCT INCOMPLETE pending active-turn acceptance.** Version 1.0.0rc3 on
`forge/standalone` builds on 2335fee528aa64d1bf77d9aca8cc568a78445621.
The goal is independent context monitoring and timely, targeted checkpoint
instructions without starting models or agents or executing project actions.

## Delivered

Python 3.11+ CLI, TOML configuration, read-only status and dry-run, single
check and watch modes, llama.cpp current slot measurement, Codex Unix
WebSocket discovery and guarded steering. Includes MIT license, installation
and removal guide, optional systemd user unit and fixture tests.

## Evidence

- Fedora 45, Python 3.15.3. Source and installed command each passed 13 tests
  with `python -m unittest discover -s tests -v` (use GUARD_CLI for installed
  integration tests). Tested websockets 15.0.1 and 16.1.1.
- Clean temporary venv installation from source, then final wheel installation
  and pip check passed. Local pip wheel --no-build-isolation --no-deps SHA-256
  `2a18c9ad01e9a6d7f16718d7cd9f09e969f41cb8dffb983d6f4a4585826e4bd0`.
- Disposable HTTP and Unix WebSocket servers verified targeted acceptance,
  contention, restart suppression and unconfirmed delivery. Initial sandbox
  DNS and socket restrictions resolved for isolated tests. The default unit
  executable was absent as expected. systemd-analyze --user verify passed
  with ExecStart redirected to the temporary CLI.
- No live deployment, service activation, agent/model launch or publication.
  Python 3.11 and live active-turn behavior remain untested.

## Live idle dry run

Installed RC from 35fcc3c5d7ac91b3b2f74a28c72db4dc1ddf442d with a temporary
configuration and resolved socket target. One idle thread, exact model match
and one idle slot retaining 79,004 of 131,072 tokens. The dry-run command
returned INFO idle slot, exit 0. No reservation or instruction. README updated.
No runtime edits, deployment or rollback needed. Active testing deferred.

## Limits and rollback

Use only a dedicated endpoint and provider. Slot ownership relies on this
operator guarantee. No universal cross-service turn ID exists. Reservations
prevent retries after uncertain delivery, so an interrupted send can be missed.
Stop the watcher and follow README removal instructions. Retain reservations
until all affected turns end. No monitored project changes require rollback.

## Next action

With separate authorization, run dry-run during a known active turn on a
dedicated pair and compare the reported usage and target with that session.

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

## 1.0.0rc3 AppImage user service

RC2 had no install-service command. RC3 refuses temporary and download
locations, including symlink targets, and suggests a permanent user bin
location. It writes a new user unit only. Activation remains explicit.

Five focused tests passed. All 24 unittest cases passed with GUARD_CLI set
to the locally assembled RC3 AppImage using the RC2 packaging recipe and
updated version. SHA-256
`2e150e5de89ef764d86e85ac76e66d09d836281e4352e4320da0366617253fdd`.
Native AppImage probes in disposable homes rejected temporary, Downloads
and symlink paths before unit creation. The permanent copy installed from
a temporary working directory, passed systemd-analyze --user verify and
refused a repeat install over the existing unit. No live service started.
No known test failures. Live activation and active-turn delivery untested.
To roll back an installation, disable the unit and remove the unit file as
documented. RC3 was promoted and published as Latest at tag v1.0.0rc3
(`6f66a0b46f867be5c33b598e94a49102849fc4d3`). All five Python modules
matched Git, the wheel, the AppImage and the packaging sources. Anonymous
downloads of all four assets matched the originals, including SHA256SUMS.
The downloaded AppImage listed install-service. No live activation performed.
Next action is to verify the RC3 download link on the default README.
