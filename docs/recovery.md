# Backup and recovery

The working directory includes the serving environment. Keep it intact, including hidden files. The bundled interpreter lives under `cache/python`. Never purge the whole cache. The executable Node copy is in `installers/node`. The locked Python environment is in `.venv` and Pi in `node_modules`.

## Before an outage

Use a trusted APFS SSD with room for the complete installation. FAT32 will fail on large shards. exFAT cannot preserve the required symlinks and permissions. Allow at least 260 GiB for the combined library and models. Stop other installation jobs and finish active conversations before proceeding.

```sh
cd ~/dev/info-ark
make stop
make verify
make backup DEST="/Volumes/Rescue/Backups"
```

The script creates and prints a new directory for each snapshot. It uses local rsync and verifies the destination before marking it complete. It never prunes previous backups. Keep the printed path. The copy includes models, Python, the Python environment, Node, Pi, configuration, documentation, benchmarks, manifests and source. The copy includes the complete field library and a Git bundle of committed history. Logs, Pi sessions, authentication and temporary caches are omitted. To retain the exact maintenance caches as well, copy the entire stopped project separately with Finder, including hidden files. That raw copy may contain private session data.

Keep a second copy if the installation is important. Checksums detect accidental changes. They do not authenticate a backup obtained from another party.

## On a compatible Mac

Use an Apple Silicon Mac with comparable RAM, Metal support, current macOS and sufficient disk space. The tested configuration is in `manifests/software.json`. The copy must retain executable permissions. From the printed backup directory run

```sh
./scripts/restore "$HOME/dev/info-ark"
cd ~/dev/info-ark
make offline-test
info-ark status
```

Restore refuses an existing destination. For a raw Finder copy already in place, run `scripts/relocate`, `scripts/verify` and `scripts/link` from the project instead. Relocation rebuilds the Python interpreter link and environment home. Always use the launcher, which invokes the environment interpreter explicitly. Some third-party maintenance scripts retain original shebangs.

If there is no writable directory on PATH, or an existing info-ark command, use `~/dev/info-ark/bin/info-ark` directly. To add it temporarily, run `export PATH="$HOME/dev/info-ark/bin:$PATH"`. The launcher leaves other commands alone. Run `info-ark library` to open the [field library](library.md) after recovery.

Runtime recovery uses macOS utilities including Bash, rsync, sandbox-exec, sysctl and the OS Metal drivers. These are not bundled. Apple may remove sandbox-exec in a future release. The launcher fails closed if isolation cannot start. A clean Mac may need Apple software updates or approval to run transferred binaries. Never disable system security to work around this. Git and make require Apple's command line tools. Without those, run `scripts/offline-test` directly and skip Git initialization. Rebuilding from source with make install requires host Python with pip, Git, npm, ARM Node and access to the pinned online distributions. Use the verified runtime copy for offline recovery. No subscription or cloud key is part of the runtime.

## Tested recovery scope

A full backup and restore on the same APFS volume verified the runtime and all 57 snapshot files in both copies. The restored path contained a space. With the live server stopped, the restored launcher started its own isolated server from a different working directory. Pi returned the requested test phrase for Qwen, Muse and GPT-OSS in succession. Only the selected model remained loaded after each switch. The test used AI_SKIP_LINK=1 to preserve the original PATH link. Temporary test copies were removed. An external drive, a clean operating system and a different Mac have not been tested.

The subsequent combined test included the complete offline field library. The approximately 232 GiB backup and restore both passed model, runtime and library verification on the same Mac. The restored Git revision matched the source, and the isolated browser tested maps in all four states, developer topic searches, Wikipedia search, article text and an image from the restored path. See [library limitations](library.md) for the missing MediaWiki scripts. No copy was left on an external disk.
