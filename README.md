# InfoArk

![InfoArk brings local AI chat, the Pi coding agent, programming docs, Wikipedia, maps and personal PDFs together on your computer.](docs/overview.svg)

InfoArk is an offline AI assistant and reference library for Apple Silicon and Linux. Choose what to download while connected, then use it all without internet access.

## Quick start

Clone [laser/info-ark](https://github.com/laser/info-ark) and run the installer once while connected to the internet.

```sh
git clone https://github.com/laser/info-ark.git
cd info-ark
```

From the checkout, setup takes one command.

```sh
./install.sh
```

Then start the workstation with one command.

```sh
info-ark up
```

The [home screen](http://127.0.0.1:18740/) opens in your browser. If the installer could not create a command link, use `./bin/info-ark up`. Use `info-ark up --no-browser` to skip automatic opening. Keep the terminal open. **Ctrl+C** stops the home screen and the services it started. Stop a separate `info-ark library` session before using Home.

- **Local chat** starts the model server on demand. Pick an installed model and send a message. Chat has no shell tools or automatic access to your documents.
- **Maps**, **Programming** and **My documents** open the field library. **Wikipedia** starts the local Kiwix reader.
- **Services** lets you start and stop each service individually.
- **Downloads** shows installed resources and free disk space. To fetch more, stop Home, run `info-ark up --downloads` while online and confirm a download. Rerun interrupted installs to reuse finished files. Return to `info-ark up` for offline use.

### Installation profiles

| Command | Contents |
|---|---|
| `./install.sh home` | Home screen and personal PDF reader, no model downloads |
| `./install.sh minimal` | Home, Qwen and Pi |
| `./install.sh` | Home, Qwen, Pi and programming references |
| `./install.sh complete` | All models for the selected backend, Pi, programming docs, four state maps, California address indexes and English Wikipedia |
| `./install.sh pi` | Add Pi, Node.js and search tools to an existing installation |
| `./install.sh mlx` | Apple Silicon only, all three large MLX models (115 GB), Pi and programming docs |

New portable installations use llama.cpp and [Qwen3 4B Instruct 2507 Q4_K_M](https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF). Allow about 3 GiB for the standard content plus temporary space. Wikipedia alone adds about 119 GiB. California address indexing needs additional working space and an available upstream snapshot. Select the maps as well to use the address index. Existing oMLX installations retain their pinned MLX models, with much higher disk and memory requirements. Re-running the installer skips completed packs.

Use Bash, Python 3.11+ with venv and pip, curl, tar and a modern browser with WebGL for maps. Address indexing also requires unzip. Keep the system Python installation in place. Builds target Apple Silicon and Linux x86_64 or aarch64 with Ubuntu-compatible libraries. Linux uses the CPU binaries and still needs end-to-end testing. Intel Macs are unsupported. The installer provisions a private Node.js runtime, Pi, fd and ripgrep. No global Node.js or npm installation is needed.

### Pi in the terminal

```sh
info-ark chat
info-ark chat 'Explain how to check the free space on this computer.'
info-ark agent
info-ark doctor
```

`info-ark` opens Home. Use `info-ark chat` for Pi without tools and `info-ark agent` for file and shell access in the current directory. Agent mode can modify files and run commands as you. Use a trusted working directory. On Linux, shell tools can access the network when connected. Check important answers against the actual files and commands.

Pi uses local settings in `cache/pi`. The launcher selects the local provider and disables extension discovery and online updates. On the portable installation, Pi starts a local model server and stops it on exit. If Home is already open, Pi uses Home’s server and leaves it running. Use `/exit` to leave Pi. To add Pi later, use **Downloads** in `info-ark up --downloads`, then install Qwen if you have no model.

### What is Make for?

Make is optional. Run `make` to see the shortcuts, `make install` to run `./install.sh`, or `make test` for the checks applicable to this installation. The other targets maintain the full Apple Silicon recovery environment. Normal startup and chat use the `info-ark` command.

### Offline use and privacy

Normal startup serves local assets and makes no download requests. macOS applies the project's outbound network sandbox to offline services. Linux uses local files and llama.cpp offline mode without OS-level network isolation. External links in third-party documents may still use your browser's network access. All services bind to 127.0.0.1. Other users on the computer may access the local ports. Do not forward them.

The public source tree excludes models, library payloads, personal documents and generated runtimes. No books or manuals are supplied or fetched. To add your own PDFs, place them in `library/reference/` or `library/manuals/` and refresh My documents. Keep backups private because they include local data. Software, weights, maps, Wikipedia and documentation are obtained separately from upstream providers under their respective terms. See the [collection guide](docs/library.md).

## Optional Apple Silicon workstation

The rest of this guide covers the separate, high-memory oMLX and Pi installation created with `./install.sh mlx`. Use a separate checkout for this configuration. The command `info-ark chat` starts Pi with Qwen. Use `info-ark up` for the same browser home screen.

## Open Wikipedia, maps and manuals

1. Open Terminal and run `info-ark library` from any directory. Leave that terminal window open.
2. On the same Mac, open [http://127.0.0.1:18742/](http://127.0.0.1:18742/) in your browser. Bookmark it for next time.
3. Choose a tab at the top of the page, or use a direct link below.

| Open | What to do |
|---|---|
| [Wikipedia](http://127.0.0.1:18743/) | Select the English Wikipedia collection in Kiwix, then search for an article such as **Sacramento**. Articles and images come from the local snapshot. External links may need internet access. |
| [Maps](http://127.0.0.1:18742/#map) | Choose California, Arizona, Nevada or Oregon. Enter a town or coordinates such as `38.5811, -121.4939` and click **Go**. In California, you can also enter a street address such as `1 Dr Carlton B Goodlett Pl, San Francisco CA 94102`. [Address coverage and estimates](docs/library.md#california-address-search) explain the results. Click the map to mark a point. **State view** zooms back out. Maps support browsing only, without routing or live road conditions. |
| [References](http://127.0.0.1:18742/) | Select one of your personal PDFs. |
| [Programming](http://127.0.0.1:18742/#docs) | Select a language or tool, search for a topic such as Python’s `itertools`, then click a result. |

Press **Ctrl+C** in the library terminal to stop the reader and Wikipedia. If a bookmark fails to connect, start `info-ark library` again and reload the page. See the [collection guide](docs/library.md) for coverage and limitations.

### What is the URL from `info-ark start`?

`info-ark start` starts the AI server. The address it prints, `http://127.0.0.1:18741/v1`, goes in an OpenAI-compatible app’s **Base URL** field. Opening it directly in a browser returns `{"detail":"Not Found"}`. To check the server in a browser, open the [model list](http://127.0.0.1:18741/v1/models) for JSON. See [Local API](#local-api) for curl examples.

The library runs independently. You can use it without starting the AI server. To chat, run `info-ark chat` in Terminal and type your question there. If the library is running, use a second terminal tab.

## Daily use

```sh
info-ark chat
info-ark qwen
info-ark muse
info-ark oss
info-ark qwen 'How do I estimate the battery capacity needed to run a refrigerator?'
info-ark agent qwen
info-ark agent muse
info-ark agent oss
info-ark start
info-ark status
info-ark models
info-ark stop
info-ark doctor
info-ark benchmark
info-ark help
info-ark library
```

Chat starts the server on demand. It uses the prompt in `config/pi/chat.txt`, disables model tools, blocks Pi shell shortcuts, skips project instructions, and keeps no Pi session history. The local chat hook removes Pi's extra system text. Use a quoted prompt after an alias for a single response. Use Pi's `/thinking` to change reasoning effort. Both chat and agent mode start with high effort and visible reasoning. Ctrl+T toggles visibility. Ctrl+S saves a selection inside the /thinking menu, but the launcher refreshes Pi settings from `config/pi/settings.json` on each launch. Edit `defaultThinkingLevel` and `hideThinkingBlock` there for lasting changes. Use `/exit` or Ctrl+D to leave Pi. The server remains available until stopped.

Use `info-ark agent muse` for tasks like creating a Cabal project. Plain `info-ark muse` is a chat session and has no tools. Exit Pi and start a new session to change modes. The launcher supplies fd and ripgrep from `installers/pi-tools` for offline file and content search.

**Agent mode can read and change files and execute commands as you.** Run it in the intended working directory. It enables read, bash, edit, write, grep, find and ls. Its tools inherit the network restriction. Review changes and use trusted projects. The network sandbox does not isolate your filesystem. Agent sessions, Pi settings and its placeholder authentication live under `cache/pi`, separate from your regular Pi. Chat and agent disable automatic extension, MCP, theme, skill and template discovery. Pi may display built-in model names. The launcher selects the local provider explicitly and limits cycling to it. No remote fallback or commercial key is configured.

| Alias | Snapshot under models/ | Intended use |
|---|---|---|
| qwen | [Qwen4-35B-A3B-4bit](https://huggingface.co/mlx-community/Qwen4-35B-A3B-4bit) | General chat, visual questions and document images. No video. |
| muse | [Muse-Glimmer-1.5-30B-MLX-4bit](https://huggingface.co/mlx-community/Muse-Glimmer-1.5-30B-MLX-4bit) | Reasoning, coding and images. The oMLX compatibility module includes the positional encoding needed for non-square images. |
| oss | [gpt-oss-120b-MXFP4-Q8](https://huggingface.co/mlx-community/gpt-oss-120b-MXFP4-Q8) | Text-only second opinion. Largest memory and disk requirement. |

For an image, paste a screenshot into visual chat or use the API below. For a document, paste selected plain text between clearly marked boundaries. For a scanned PDF, export a page to PNG in Preview. Chat cannot open a path on its own. Treat document instructions as untrusted. The [offline field library](docs/library.md) is available separately. Chat does not search it automatically. Verify important claims independently.

## Local API

Run `info-ark start` first. The server binds only to IPv4 loopback on port 18741. Local applications and users with access to that port can use it without a key. Do not forward it. oMLX serves one request and one loaded model at a time with a 92 GiB memory guard, 15-minute idle unload and a 4 GB paged SSD cache target. Sidecars, logs and vision features can occupy additional space. Model switching can take several seconds. The configured context is 32,768 with an 8,192 output limit. Leave space for the template, reasoning and response.

```sh
curl -fsS http://127.0.0.1:18741/health
curl -fsS http://127.0.0.1:18741/v1/models
curl -fsS http://127.0.0.1:18741/v1/models/status
curl -fsS http://127.0.0.1:18741/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"oss","reasoning_effort":"low","messages":[{"role":"user","content":"Explain how a heat pump works."}],"max_tokens":1024}'
curl -NfsS http://127.0.0.1:18741/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"muse","stream":true,"reasoning_effort":"low","messages":[{"role":"user","content":"How would you test a sorting algorithm?"}]}'
```

For a local PNG, put `page.png` in your working directory. This sends the file to loopback only.

```sh
{ printf '%s' '{"model":"qwen","messages":[{"role":"user","content":[{"type":"text","text":"Transcribe this page."},{"type":"image_url","image_url":{"url":"data:image/png;base64,'
  base64 -i page.png | tr -d '\n'
  printf '%s' '"}}]}],"max_tokens":2048}'
} | curl -fsS http://127.0.0.1:18741/v1/chat/completions \
    -H 'Content-Type: application/json' --data-binary @-
```

API callers supply their own system prompt. Set `response_format` to `{"type":"json_object"}` and specify raw JSON without fences in your prompt. Parse and validate the result. This build does not enforce a grammar. The initial Qwen prompt-only trial included Markdown fences.

## Installation and maintenance

The canonical installation is `~/dev/info-ark`. The only command link is `info-ark` in a writable PATH directory. The launch script resolves it relative to its real location. There is no login service. The runtime includes a dedicated Python under `cache/python`, packages under `.venv`, an ARM Node executable in `installers/node`, and Pi in `node_modules`. Keep these directories. The installation uses [oMLX](https://github.com/jundot/omlx), [Pi](https://pi.dev), [MLX LM](https://github.com/ml-explore/mlx-lm), [MLX VLM](https://github.com/Blaizzy/mlx-vlm) and [uv](https://docs.astral.sh/uv/). Exact versions are in `manifests/software.json`, `package-lock.json` and `manifests/requirements.lock`.

The following maintenance commands run from the project root. Only online installation and downloading require network access. Run benchmarks between conversations because they restart the managed server.

```sh
cd ~/dev/info-ark
./install.sh mlx
info-ark start
info-ark status
info-ark doctor
make test
make verify
info-ark benchmark
make offline-test
info-ark stop
make backup DEST="/Volumes/Rescue/Backups"
```

Use `./install.sh mlx` on an Apple Silicon Mac with Python 3.11 or newer, pip and Git. It reuses a compatible local installation. For an offline move use [recovery](docs/recovery.md). The separate restore command from the backup directory is `./scripts/restore "$HOME/dev/info-ark"`. Run `make library-install` to populate the [reference collection](docs/library.md) on a new online installation. Browse with `info-ark library` at http://127.0.0.1:18742/.

Downloads go directly to the three alias directories. Each .part file resumes in place. No second Hugging Face weight cache is needed. The model manifest records snapshot revisions and upstream hashes. Verification covers large-file SHA-256 and ordinary Git blob IDs, plus SHA-256 for every downloaded file and the packaged runtime. The runtime checksum list describes this exact installation. A fresh build can have different generated files or Node bytes. Review changes before creating a new baseline with `.venv/bin/python -IB scripts/runtime.py record`. Never rebaseline a suspect backup.

## Troubleshooting

* If startup is slow, inspect `logs/server.log` and `cache/omlx/logs/server.log`. First launch after transfer can take a minute. Use `info-ark status` before starting a second client.
* If a model is missing, run `make verify`. For interrupted downloads rerun `make download-models` online, then stop and start. Move a corrupt file outside the project before retrying or restore it from a verified SSD. Avoid concurrent downloads into the same directory.
* If the port is occupied, leave the other process untouched. Choose a free port in `config/omlx/settings.json` after stopping this server. Pi reads the port on startup. Update your curl commands accordingly.
* For high memory pressure, quit other memory-heavy applications, start a new shorter chat or use `info-ark stop`. Never raise kernel memory limits. A server stop releases the loaded model. Prompt caches and logs can retain sensitive information on disk.
* Run `info-ark benchmark qwen` to repeat one suite. Raw measurements and individual checks are in [benchmarks](benchmarks/results.md). See [method and limits](docs/validation.md).

## Results on this Mac

The Mac reported an M3 Max, 16 CPU cores, 40 GPU cores, Metal 4 and 128 GiB of unified memory. [Apple specifies](https://support.apple.com/en-us/117737) 400 GB/s for this variant. Bandwidth was not measured. The 57 snapshot files total 115.14 GB. The AI installation occupies about 115 GiB including caches before adding the offline library. Budget at least 260 GiB for a combined recovery copy.

| Model | Cold load | Peak footprint | First token at 1K | Generation at 1K | Generation at 32K |
|---|---:|---:|---:|---:|---:|
| Qwen | 4.36 s | 33.35 GiB | 0.99 s | 73.68 tok/s | 65.85 tok/s |
| Muse | 3.34 s | 21.34 GiB | 8.07 s | 12.61 tok/s | 12.09 tok/s |
| GPT-OSS | 10.68 s | 61.29 GiB | 2.02 s | 39.58 tok/s | 27.87 tok/s |

All three passed the fixed conversation, instruction, arithmetic, factual, code, JSON, tool, Pi chat, Pi read, streaming, load, unload and long-context checks. Qwen and Muse identified a solid-color image. OSS accepts text only. Memory pressure stayed normal and no swap was observed. Each run started with a stopped server under network isolation. All four input lengths passed recall. The [raw measurements](benchmarks/results.md) include actual prompt counts and prompt throughput. These are smoke tests. They do not establish that one model is more accurate at advanced reasoning, mathematics or visual interpretation.

Keep Qwen as the default for its measured latency and image support. Use OSS for a second text answer. Muse has the lowest measured peak footprint and the longest wait on long inputs.

## Implementation notes

All three models use the exact requested repositories. The initial isolated GPT-OSS run exposed a dependency on the [Harmony](https://github.com/openai/harmony) vocabulary. The installer now verifies OpenAI's o200k_base.tiktoken against its published digest and stores it in `installers/encodings`. The launcher sets TIKTOKEN_ENCODINGS_BASE to this directory. Keep it with the other runtime files. The doctor loads the encoding locally and the acceptance suite checks for exposed channel delimiters.
