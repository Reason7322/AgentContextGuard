> This application is 100% vibe coded by OpenAI Astra 6.3. Use it at your own discretion.

# AgentContextGuard

AgentContextGuard watches a running llama.cpp server and sends a checkpoint
instruction to one active Codex turn before its context fills. It runs locally
without inference. It never starts either service, types into a terminal,
executes Git, edits the monitored project or ends a session. The receiving
agent can act on the instruction using its own permissions.

**[Download the Linux x86-64 AppImage](https://github.com/Reason7322/AgentContextGuard/releases/download/v1.0.0rc3/AgentContextGuard-1.0.0rc3-x86_64.AppImage)** · 19.6 MiB · [Latest release](https://github.com/Reason7322/AgentContextGuard/releases/latest) · [MIT](LICENSE)

## Quick start with the AppImage

For background monitoring, see [Install the user service](#install-the-user-service).

Version 1.0.0rc3 bundles Python and websockets. Have one Codex thread open
and a dedicated single-slot llama.cpp server running. Check the
[connection requirements](#is-this-setup-supported) before confirming exclusive use.

From the directory where you downloaded the file, run

```sh
chmod +x AgentContextGuard-1.0.0rc3-x86_64.AppImage
./AgentContextGuard-1.0.0rc3-x86_64.AppImage setup
./AgentContextGuard-1.0.0rc3-x86_64.AppImage dry-run
```

[Setup](#interactive-setup) creates a configuration. Skip it if you already
have one. The dry run sends no instructions. When you're ready to enable
delivery, start monitoring with

```sh
./AgentContextGuard-1.0.0rc3-x86_64.AppImage watch
```

Use the AppImage path in place of `agent-context-guard` in the examples below.
If FUSE is unavailable, add `--appimage-extract-and-run` before the command,
for example `./AgentContextGuard-1.0.0rc3-x86_64.AppImage --appimage-extract-and-run dry-run`.

The [release page](https://github.com/Reason7322/AgentContextGuard/releases/tag/v1.0.0rc3)
also provides the Python wheel, packaging sources and [SHA-256 checksums](https://github.com/Reason7322/AgentContextGuard/releases/download/v1.0.0rc3/SHA256SUMS).

[![Glimmer receives a checkpoint instruction at 111,480 of 131,072 tokens and begins saving its work.](docs/checkpoint.png)](docs/checkpoint.png)

*Glimmer’s existing context guard in action. At 85% usage, the agent pauses
engineering work and begins a checkpoint. AgentContextGuard lets you customize
the instruction for your own workflow.*

## Is this setup supported?

Use a trusted, single-user host with an **exclusive pairing** of an existing
Codex App Server and an existing single-slot llama.cpp server.

- The configured Codex provider must route exclusively to this endpoint
  and model. No other clients, background inference, model switching,
  outstanding requests from previous turns or shared routers may use it.
  The socket must belong to your user and speak WebSocket over Unix.
- A llama.cpp task ID is **not** a Codex turn ID. No shared request identifier
  exists in these responses. The guard relies on your explicit confirmation
  of exclusivity plus runtime checks. If you cannot guarantee this topology,
  leave `dedicated = false`. All modes will refuse the configuration.
- Use a server exposing `GET /v1/models` with one exact `data[].id` and
  `meta.n_ctx`, and `GET /slots` with one slot reporting `n_ctx`,
  `is_processing`, `id_task` and current `n_prompt_tokens`.
  [llama.cpp server source](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/server-context.cpp)
  reports the running token buffer including decoded tokens. Adding
  `n_decoded` would double count. Builds with different counter semantics
  are unsupported. Idle slots can retain stale counters and are ignored.
- The [Codex App Server](https://developers.openai.com/codex/app-server/)
  must support initialization, `thread/loaded/list`, `thread/read`,
  `thread/turns/list` and `turn/steer`. The guard requires one active
  CLI, VS Code or appServer thread, an exact resolved working directory,
  matching modelProvider and an inProgress latest turn. It checks model
  IDs when exposed by Codex. Otherwise the dedicated provider mapping and
  exact server model ID establish identity. Multiple active threads, even
  outside the workspace, incomplete listings and unknown states block delivery.

## Install from a source checkout

Use Python 3.11+ with venv and pip. The sole runtime dependency,
`websockets`, supplies the Unix WebSocket transport.

```sh
venv="$HOME/.local/share/agentcontextguard/venv"
python3 -m venv "$venv"
"$venv/bin/python" -m pip install .
export PATH="$venv/bin:$PATH"
config_dir="${XDG_CONFIG_HOME:-$HOME/.config}/agentcontextguard"
agent-context-guard setup
agent-context-guard dry-run
```

## Interactive setup

Have one thread open on your existing Codex App Server. An idle thread is
fine. The wizard never launches services, starts monitoring or sends a message.

1. Choose a Unix socket or enter its path. Setup checks `app-server.sock`
   and `app-server-control/app-server-control.sock` under `CODEX_HOME`
   (default `~/.codex`). It resolves links and requires an explicit selection
   when multiple sockets are present.
2. Check the detected provider and workspace. For a discovered socket, the
   wizard reads the matching provider URL from the profile's `config.toml`
   when available. Otherwise supply the loopback origin without `/v1`.
   No ports are scanned. Verify the reported model and context capacity.
3. Press Enter for 85% and five seconds, or enter your own threshold and
   interval. Enter a one-line checkpoint message or accept the default.
4. Review the TOML preview. Confirm exclusive use only if the pairing above
   is guaranteed. Setup rechecks the services and asks before saving.

The default file is `~/.config/agentcontextguard/config.toml`. If you set
`XDG_CONFIG_HOME`, its directory replaces `~/.config`. For the examples below,
set `config_dir="${XDG_CONFIG_HOME:-$HOME/.config}/agentcontextguard"`. Setup creates a private file
and never replaces an existing path. To try another configuration, use
`agent-context-guard setup --config "$config_dir/alternate.toml"` and pass
the same option to dry-run and watch. For a different Codex profile, set
`CODEX_HOME` before running setup. Ctrl+C cancels the prompts.

## Manual setup

For manual configuration or multiline messages, use the example instead.

```sh
mkdir -p "$config_dir"
cp -n config.example.toml "$config_dir/config.toml"
```

Edit that TOML file. For example, for an existing provider named `local`
serving a model aliased to `local-code`, first inspect the server.

```sh
curl -fsS http://127.0.0.1:8080/v1/models
curl -fsS http://127.0.0.1:8080/slots
```

Use the Unix socket itself. The guard rejects a symbolic link as the final
path component. If your App Server exposes a link, resolve it first.

```sh
readlink -e "$HOME/.codex/app-server.sock"
```

Set `socket` to the printed path. If nothing prints, check the configured
path and whether the server is running. Recheck the target after a server
restart. Only the setup wizard discovers candidates.

Replace the first five settings below with your verified values.
The last four show the defaults.

```toml
dedicated = true
model = "local-code"
provider = "local"
workspace = "~/src/example"
socket = "~/.codex/app-server.sock"
endpoint = "http://127.0.0.1:8080"
threshold = "85%"
interval = 5
message = "Pause new work. Save progress and write a handoff, then stop."
```

Paths must be absolute or start with `~/`. Use a loopback HTTP origin with
an explicit port (127.0.0.1, localhost or [::1]). Redirects, proxies,
credentials and URL paths are unsupported. Set `interval` to 1–3600 seconds.
Use an integer percentage string from "1%" through "100%" (rounded up to a
whole token), or replace the threshold with e.g. `threshold = 28000`.
Equality triggers. Customize `message` with plain text up to 16384 characters,
for example "Save tests and document the failing case. Stop before committing."

## Operate

```sh
agent-context-guard status
agent-context-guard dry-run --config "$config_dir/config.toml"
agent-context-guard once
agent-context-guard watch
```

The first two commands perform the same read-only check, including duplicate
lookup. Neither writes state or steers. Run them during generation.
`once` can send immediately. `watch` polls until stopped and retries service
checks after errors. Restart it to reload settings. Logs go to stderr.
Exit codes are 0 for a completed check (including idle or below threshold),
1 for a refused or failed check and 2 for invalid configuration or arguments.

At threshold the guard repeats discovery and sampling, verifies stable task
and turn IDs and checks for decreasing usage. It sends with expectedTurnId and
requires the matching turnId in reply. Polling can miss short requests.
Leave headroom for polling, instruction processing and the checkpoint itself.
Acceptance confirms the server reply only. The agent may still fail to save work.

### Reading a dry run

A live read-only check of the installed 1.0.0rc1 CLI on Fedora 45 found one
idle Codex thread and one idle llama.cpp slot. The slot still reported
79,004 tokens out of 131,072 from earlier processing. The guard ignored
that retained count, exited with code 0 and created no delivery state.

```text
INFO idle slot
```

This confirms connectivity, loaded-thread discovery, model and capacity
checks, and idle handling. It does not establish active-turn ownership.
During generation, look for `used`, `capacity`, `threshold` and `turn_key`.
At the default 85% of 131,072 tokens the first qualifying count is 111,412.
`would steer` means the target passed the checks without sending a message.

### Duplicate protection and recovery

Before sending, the guard exclusively creates and syncs a reservation named
by a hash of the thread and turn IDs under
`${XDG_STATE_HOME:-$HOME/.local/state}/agentcontextguard`. Use one persistent
local state directory across all invocations. Each attempted turn keeps one
small file. A crash, rejection or lost reply leaves the reservation intact.
This guarantees at most one attempt per turn with intact state. Exactly-once
acceptance cannot be guaranteed across network failures. On an unconfirmed
result inspect the turn and checkpoint manually if needed. Never clear state
during active turns. A new turn gets a new reservation.

## Optional systemd user service

### Install the user service

RC3 includes `install-service`. Stop any foreground watcher first. For a new
installation, run these commands from the download directory. If the destination
already exists, review it before replacing it.

```sh
mkdir -p "$HOME/.local/bin"
app="$HOME/.local/bin/AgentContextGuard-x86_64.AppImage"
if [ ! -e "$app" ] && [ ! -L "$app" ]; then
    install -m 755 AgentContextGuard-1.0.0rc3-x86_64.AppImage "$app" &&
        "$app" install-service
else
    echo "Existing installation at $app. No changes made."
fi
```

The installer refuses temporary directories and Downloads, resolves symlinks,
and never moves the binary or overwrites a unit. Keep the executable at the installed path.
It uses the default guard configuration and writes only the systemd user
unit. After setup and a successful dry-run, start monitoring explicitly:

```sh
systemctl --user daemon-reload
systemctl --user enable --now agent-context-guard.service
```

### Source checkout

With the source checkout installation and the same XDG environment in your user manager,
run these commands from the checkout after validating dry-run.

```sh
units="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
mkdir -p "$units"
install -m 644 agent-context-guard.service "$units/"
systemctl --user daemon-reload
systemctl --user enable --now agent-context-guard.service
journalctl --user -u agent-context-guard.service -f
```

### Uninstall

If installed as a service, disable it first.

```sh
systemctl --user disable --now agent-context-guard.service
rm "${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user/agent-context-guard.service"
systemctl --user daemon-reload
```

Stop any foreground watcher with Ctrl+C. Remove only the dedicated environment
created above with `rm -r "$HOME/.local/share/agentcontextguard/venv"`.
Configuration and duplicate records remain available for reinstall. For a full
purge after all monitored turns end, remove the two application-specific
configuration and state directories described above.

## Build and test

```sh
"$venv/bin/python" -m pip wheel --no-deps . -w dist
"$venv/bin/python" -m unittest discover -s tests -v
```

Tests use disposable loopback HTTP and Unix WebSocket fixtures. Set
`GUARD_CLI="$venv/bin/agent-context-guard"` in the test environment to exercise
the installed command. Active-turn selection and delivery have
been tested with fixtures only. The live check covered an idle pair.
