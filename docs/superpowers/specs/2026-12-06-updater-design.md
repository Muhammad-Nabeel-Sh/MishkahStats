# In-app updates and the About screen (0.9.0-beta.3)

## Why

People who install Mishkah Stats today never learn that a new version exists, and
updating means finding the download page again. Beta.3 should tell them when a new
version is out and, where the system allows it, install it with one click. The
clickable logo gives people one place to see what they are running (version, R,
Python, licence) and to check for updates themselves.

Beta.2 has no update check, so its users install beta.3 by hand once. Every release
after beta.3 can then update through the app.

## Goals

- **A quiet check at start-up.** A few seconds after the app is ready it asks
  whether a newer version exists. If none exists, nothing is shown.
- **A notice when one exists:** "Mishkah Stats \<version\> is available", with
  **Update** and **Later**. The logo carries a small dot until it is installed.
- **One-click update.** The new version downloads in the background with a
  progress bar (0.75–1 GB). Then **Restart to update** installs it and reopens the
  app.
- **The logo opens an About screen.** It reuses the start-up screen's look (lamp
  mark, name, tagline) and shows:
  - the app version, and the code revision it was built from;
  - the bundled R version with its CRAN snapshot date, and the Python version;
  - the licence (AGPL-3.0), and links to the website, source code and citation;
  - **Check for updates**, with the result ("You have the latest version" or the
    notice above);
  - a switch to turn off the start-up check.
- **Every update is signed.** The app refuses an update whose signature doesn't
  match the public key built into it.

## Non-goals

- Partial or delta updates. Each update is the whole app, because R and Python
  ship inside it.
- Release channels (stable versus beta) or skipping one version. "Later" hides the
  notice until the next start.
- Updating copies installed from the `.msi`. The MSI is for IT-managed installs,
  where the organisation decides when to update. Those copies get the notice with
  a link to the release page, never an automatic install. (My call.)
- An AppImage.

## Anti-goals

- **Never interrupt someone mid-analysis.** No dialog steals focus, nothing
  downloads without a click, and the app never restarts without a click.
- **No network contact beyond the check.** The app contacts the internet only to
  check for and download updates, and the switch turns even that off. Analysis
  data never leaves the computer.
- **No install that skips signature checks.** A download that fails its check is
  discarded and reported, never installed.

## Approaches

- **A. Tauri's updater plugin (chosen).** `tauri-plugin-updater` checks a
  `latest.json` file, downloads the installer for this system, verifies its
  signature against the public key built into the app, and installs it.
  `tauri-plugin-process` restarts the app. This needs:
  - a signing key;
  - every installer built in the GitHub workflow, Windows included;
  - `latest.json` kept at a fixed address.
- **B. Our own check through GitHub's API.** The app asks GitHub for the newest
  release, downloads the installer and runs it. That needs no signing key, and
  Windows could still be built locally. But nothing proves the download is ours
  beyond HTTPS, and on macOS the app could only open the disk image for the user
  to drag across. Rejected, because the Mac half would barely beat a notice.
- **C. A notice everywhere.** This was the earlier fallback. It was superseded
  when the user asked for a built-in updater.

The user picked A.

## How it works

### The app

- **Plugins.** Add `tauri-plugin-updater` (2.10 or later) and
  `tauri-plugin-process` to `desktop/src-tauri/Cargo.toml`, and
  `@tauri-apps/plugin-updater` and `@tauri-apps/plugin-process` to the frontend.
  Register both plugins in `lib.rs`. Add `updater:default` and
  `process:allow-restart` to `capabilities/default.json`.
- **`tauri.conf.json`:**
  - `bundle.createUpdaterArtifacts: true`;
  - `plugins.updater.pubkey` holds the public key;
  - `plugins.updater.endpoints` holds
    `https://github.com/Muhammad-Nabeel-Sh/MishkahStats/releases/download/updater/latest.json`;
  - `plugins.updater.windows.installMode: "passive"`, which shows a progress bar
    and needs no clicks.
- **Test address.** A `MISHKAH_UPDATE_URL` environment variable replaces the
  endpoint, so a build can be tested against a local `latest.json`. It is set
  through the Rust builder and ignored when empty.
- **Frontend.** A new `frontend/src/lib/updates.ts` holds the logic:
  - check;
  - download with progress;
  - install and restart;
  - the off switch, stored in `localStorage` and on by default;
  - the "update available" state that the notice and the logo dot read.

  The notice is a small panel in the bottom-right corner, not a modal.
  `SplashScreen.svelte` gains an "about" mode, used when the logo is clicked. It is
  closed with Esc, a close button or a click outside it, and keyboard focus is
  trapped inside it while it is open (`focus-trap.ts`). The start-up behaviour is
  unchanged.
- **Stop the engine before installing (Windows).** The updater starts the installer
  and then ends the app with `process::exit`, which skips the app's normal
  shutdown. The engine (`python.exe`) and its R workers run from the install
  folder, and Windows won't let the installer replace files that running programs
  have open. So `lib.rs` registers the updater's `on_before_exit` hook to stop the
  engine and everything it started before the installer runs. The end-to-end test
  checks that no program from the install folder is still running.
- **Telling `.msi` copies apart.** Tauri's `bundle_type()`
  (`tauri::utils::platform`) reports how the running copy was installed. A small
  command passes it to the frontend, which shows `.msi` copies the notice and a
  link instead of **Update**.
- **When to check.** The first check runs 5 seconds after the engine answers, and
  only in the desktop app. A failure (offline, GitHub unreachable) is silent at
  start-up and shown only when the user clicked **Check for updates**.
- **Where the About details come from.**
  - Version: `getVersion()` from Tauri.
  - Revision: `build_info.json`, through the engine's provenance data.
  - R and Python versions and the snapshot date: the engine's existing health
    information. If something is missing, add one small read-only endpoint (left
    to the builder).

### Linux

Tauri's updater has installed `.deb` packages since 2.1.0. It runs `dpkg -i`, asking
for the password through the system's password prompt (pkexec), and falls back to
zenity, kdialog or `sudo`.

**Decided by the user: Linux gets the full updater.** Installing asks for the
user's password. This replaces the earlier "notice only" decision, which was made
before we knew `.deb` updates were possible.

One limit: `dpkg -i` does not install new dependencies. If a
release adds a system library to the `.deb`'s dependency list, the install fails
and the notice falls back to a link to the release page. The dependency list
rarely changes.

### Releases

- **Windows joins `installers.yml`.** A `windows-latest` job installs R 4.6.1, runs
  `scripts/build_r_bundle.ps1` against the locked CRAN snapshot, then runs
  `scripts/build_engine_bundle.ps1`. The installers stop being built on the
  developer's PC.
- **Signing.** The build jobs get the `TAURI_SIGNING_PRIVATE_KEY` and
  `TAURI_SIGNING_PRIVATE_KEY_PASSWORD` secrets. Tauri then writes a `.sig` file
  beside each updater package:
  - Windows: `setup.exe` and `.msi`;
  - macOS: `.app.tar.gz`, which is new and is uploaded alongside the `.dmg`;
  - Linux: `.deb`.
- **Pull requests** build without the secrets, which only skips the signatures.
  Builds stay testable from forks.
- **`latest.json` has a fixed address:** a permanent pre-release tagged `updater`,
  whose only asset is `latest.json`. GitHub's own "latest release" address can't
  be used, because it skips pre-releases.
- **When `latest.json` changes.** A workflow job runs when a release is
  **published** (`release: published`). It reads the release's `.sig` files and
  writes `latest.json`, then replaces the copy on the `updater` release. The file
  holds:
  - `version`, `notes` (a link to the release page) and `pub_date`;
  - `platforms` entries for `windows-x86_64-nsis`, `windows-x86_64-msi`,
    `darwin-aarch64`, `darwin-x86_64` and `linux-x86_64-deb`.

  Drafts never reach users, because the job runs only on publish.
- **Version numbers.**
  - The app's version is SemVer (`0.9.0-beta.3`), and the updater compares SemVer,
    so beta.3 is older than beta.4, which is older than 0.9.0.
  - The MSI's own version must also increase with each release, so that a manual
    MSI-over-MSI upgrade works. The betas use `0.9.<N>`; 0.9.0 final will use
    `0.9.100`; 1.0.0 will use `1.0.0`.
  - A test checks that the MSI version is higher than the previous release's.
    (My call.)

### The signing key (user steps)

The user creates the key and stores it; the private key never passes through Claude.

1. `npx tauri signer generate -w <a path outside the repository>`, with a password.
2. `gh secret set TAURI_SIGNING_PRIVATE_KEY < <that file>`, and
   `gh secret set TAURI_SIGNING_PRIVATE_KEY_PASSWORD`.
3. Keep a backup of the key file and the password, in a password manager for
   example. **If the key is lost, installed copies can never accept an update
   again;** users would have to reinstall by hand.
4. Give Claude the public key, the `.pub` file. It is not secret and goes into
   `tauri.conf.json`.

### Wording

The website's "Nothing leaves your machine" stays true for data. "Fully offline"
changes, for example to "Works offline. It only goes online to check for updates,
and you can turn that off." The About screen states the same.

## Testing

- **Unit tests** (vitest) for `updates.ts`: comparing versions; the off switch;
  a silent failure at start-up but a visible one on request; "Later" hiding the
  notice.
- **Engine and config tests:** `tauri.conf.json` has the public key, the endpoint
  and `createUpdaterArtifacts`; the workflow generates `latest.json` with every
  platform key; the MSI version increases.
- **End to end before release:**
  1. Build two local versions (`0.9.0-beta.3` and a fake `0.9.0-beta.3.1`), signed
     with the real key.
  2. Serve a `latest.json` from localhost through `MISHKAH_UPDATE_URL`.
  3. Install the older one, update through the app, and confirm the newer one
     starts with the user's data intact.

  Do this on Windows on this PC. On macOS and Linux, cover as much as the CI
  runners allow: the signatures are produced, and `latest.json` is complete.
- **First real update:** beta.3 to beta.4, checked after beta.4 is published.

## Left to the builder

- The exact look of the notice and the About screen, within the start-up
  screen's style.
- Whether the About details need a new engine endpoint.
- How long the Windows CI job takes, and any caching for the R package install.
- The wording of the error messages, in the app's existing voice.
