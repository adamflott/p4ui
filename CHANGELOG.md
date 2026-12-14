# Changelog

## Unreleased

- Log previews and file lists now include files beyond the first 200 in a submitted change (#2).

## 0.4.0 — 2026-11-02

- Connection settings follow native Perforce precedence: a checkout's P4CONFIG file overrides P4PORT from the environment, while an explicit `--port` / `-p` still wins.
- Recent tab listings, previews, and connection metadata use bounded 10-second read caches; rapid tab selections coalesce, explicit refreshes bypass caches, and mutations verify current workspace identity.
- Status requests only required `fstat` fields, streams JSON records into file entries, and sorts/deduplicates without cloning path keys.
- Lists format only their visible rows, reuse filter/pane indices, and index diff lines sparsely to bound rendering work and temporary memory.
- The UI redraws only after state changes, with worker notifications and scheduled deadlines; external editors retain exclusive terminal input.
- Automatic refreshes no longer queue duplicate workspace scans while an existing load is busy; explicit refresh requests remain available.
- `t` on Status jumps directly between Opened and Offline / untracked, including from diff focus; filters are honored and the key is remappable.
- `C` edits the current workspace's full client specification in the configured editor, with save confirmation and recovery drafts on errors.
- Status restores its selected file, filter, and both pane viewports after tab switches and fresh reloads; workspace changes reset the bookmark.
- Help explains file action badges, depot history versus workspace changes, and navigation between Status panes.
- Brief executable-busy startup errors retry within a bounded, cancellable interval, without retrying any command that has started.

## 0.3.0 — 2026-11-01

- `./scripts/release.py VERSION` prepares version metadata, validates clean/current repository state, runs local and GitHub checks, verifies draft packages, and publishes only after all checks pass; `--check` and `--resume` support validation and recovery.
- Native packages preserve the documentation tree, screenshots and linked recipes for usable relative links.
- Contextual hints and help show effective remapped keys, including swapped bindings and fixed Space aliases.
- Release reruns verify existing public assets and their published checksums, and fail for incomplete releases without overwriting released files.
- Tagged package publication requires the full CI suite to pass for the exact validated source commit.
- Long input paragraphs scroll by their rendered lines, keeping the cursor visible after wrapping and resizing.
- Returning from changelist files restores the parent list's filter, selected change, viewport and history cursor.
- Lists retain their viewport while navigating, including independent offsets for the two Status panes.
- Depot previews check only the selected revision's size, avoiding historical scans and false size-limit errors.
- Successful submission or deletion of the active changelist resets the target to default; failed commands preserve it.
- Opening a file for deletion uses the active changelist and shows it in the confirmation.
- Workspace selection preserves the current server endpoint, user, and character set instead of adopting connection settings from the destination's `P4CONFIG` file.
- `--max-p4-processes N` caps concurrent P4 processes per instance (default 4; use 1 for serial requests). Independent Status and initial history reads run in parallel; mutations remain serialized.
- Cancelled background reads are discarded after rapid tab switches, and child processes are reaped before their concurrency slots are released.

## 0.2.0 — 2026-10-31

- Log and Shelves fill the visible terminal rows and load older changes as you scroll with the keyboard or mouse wheel. Enlarging the terminal fills the extra rows.
- History pages count actual changes and preserve selection and continuation cursors. Idle history does not poll the server; failed pages pause automatic loading without discarding cached changes.
- Tab switches cancel obsolete background reads while allowing active mutations to finish.
- `P4PORT` selects the Perforce server; an explicit `--port` takes precedence.
- `--tab log` opens history directly. `--log` emits a history page as JSON, and `--before-change` selects its inclusive upper bound.
- Launch paths containing redundant `.` components no longer cause spurious illegal-filename reconcile warnings. Nonfatal workspace warnings retain usable results and appear in help.
- Submitted-change and shelf summaries show up to 200 files; per-file revision diffs remain available through Enter.
- Tagged releases publish Debian/Ubuntu, Fedora RPM, and Arch Linux packages, vendored source, and SHA-256 checksums.

### Configuration

History now inherits the server's resource limits by default: `history_max_scan_rows = 0`. If an older configuration contains `50000`, change it to `0` to use normal server limits. Positive values remain available as optional stricter scan budgets.

`history_page_size` defaults to 100 and caps each batch; interactive loads use the visible row count. The legacy `history_change_window` key remains accepted but no longer affects paging.

## 0.1.0 — 2026-10-31

- Initial Perforce terminal interface with workspace status, diffs, changelists, shelves, submitted history, files, streams, workspaces, labels, and resolve workflows.
- MIT-licensed source, build instructions, native Linux package recipes, and isolated P4/P4D integration tests.
