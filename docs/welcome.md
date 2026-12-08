# NazoOS Welcome

NazoOS Welcome opens after the first login. It sets up everything that is not part of the base installation. You never need a terminal for it. Open it again any time from the application menu: **NazoOS Welcome**.

Whenever a step changes the system, a password dialog appears. Enter the password you chose during installation. It is remembered for a few minutes, except for trusting a repository key, installing the NazoOS kernel and preparing the Secure Boot key: those always ask again and say what they do.

## Pages

| Page | What you can do |
|---|---|
| Welcome | First steps, disclaimer, switch "Show this window at login" |
| Drivers & codecs | Install the NVIDIA driver, install multimedia codecs from Packman, firmware updates |
| Gaming & performance | sched_ext CPU scheduler (scx), AMD GPU overclocking, CPU mitigations, USB polling rate of controllers and mice (NazoOS kernel), Steam gaming mode and "Start in gaming mode" ([details](gaming-mode.md)), Steam Deck/handheld support, Steam launch options |
| Kernel | Optional NazoOS kernel with gaming patches, Secure Boot key, way back to the openSUSE kernel ([details](kernel.md)) |
| Apps | Install popular apps with one click (Discord, OBS Studio, Heroic, Bottles, …) |
| Drives | Mount internal drives automatically, e.g. for a Steam library |
| System | Updates, update channel (stable/beta), snapshots, services (Bluetooth, LACT, CoolerControl, SSH, profile-sync-daemon), maintenance, leaving NazoOS |
| Repair | Checks the system for known problems and fixes each with one button: package database, standard repositories, repository keys you have to trust, missing dependencies, mixed codec packages, the NVIDIA module, failed services, low disk space and Flathub. Also refreshes repositories, cleans caches, repairs Flatpak, rebuilds the boot files and saves a bug report (opened from **System**) |
| Help | Links and system information for bug reports |

## NVIDIA

Choose the driver that matches your card:

- **GeForce GTX 16, RTX 20 and newer**: open kernel module, works with Secure Boot.
- **GeForce GTX 750 to GTX 10 series**: older driver. It is not signed for Secure Boot. Turn Secure Boot off in the firmware settings, or the driver will not load.

Restart after the installation.

**Low screen resolution after an update** (e.g. 800x600, only one resolution to choose): the NVIDIA driver does not run. Usually the driver and its kernel module have different versions. Open **Repair**: it shows "NVIDIA driver does not match its kernel module" or "NVIDIA driver not active"; click the button and restart. Until then you can start the openSUSE kernel from the boot menu (**Advanced options**). If it stays, click **Create report** under **Bug report** on the Repair page and attach the file to a bug report: it contains the driver and module versions.

### Video acceleration in Firefox

On computers with only an NVIDIA card, the Drivers page offers **Video acceleration in Firefox** once the NVIDIA driver is installed. It installs `nvidia-vaapi-driver`, so Firefox decodes web videos on the graphics card instead of the CPU. Before you enable it, read the notice in the dialog:

- The sandbox of Firefox's video decoder process is switched off. This add-on driver does not work with it.
- The add-on driver uses an internal NVIDIA interface and may stop working after an NVIDIA driver update until it is updated too. Videos then play on the CPU as before.
- Three Firefox settings are set through a system policy (visible in `about:policies`). You can still change them in `about:config`.

Log out and in again afterwards. **Disable** removes the driver, the policy and the environment settings again. Other programs are not affected; video players like Haruna use the NVIDIA decoder directly.

## Codecs (Packman)

Packman is a community repository outside of NazoOS and openSUSE. It provides the full FFmpeg and GStreamer codecs. Read the notice in the dialog before you enable it. Installed multimedia packages are switched to Packman's versions.

## Kernel options

Kernel options take effect after a restart. The page shows "Restart the computer to apply the change" until then.

- **AMD GPU overclocking** unlocks clock and voltage controls in LACT.
- **Disable CPU mitigations** gives a little more performance on older CPUs, but removes protection against Spectre-type attacks. Leave it off unless you know the risk.

## USB polling rate

Only with the NazoOS kernel. Many controllers report their input only 125 or 250 times per second. Pick a higher rate (up to 1000 Hz) for each connected controller, mouse or keyboard. Then unplug the device and plug it in again; the setting stays after a restart. If a device stops working properly, set it back to "Device default".

## Drives

"Mount automatically" adds the drive to the system so it is mounted under `/mnt/<name>` at every start. Nothing on the drive is changed. If the drive is missing, the computer still starts. "Stop mounting" undoes it. For a Steam library, use ext4 or Btrfs. NTFS works, but some Proton games have problems on it.

## Something went wrong

If an action fails, a dialog explains what happened. **Show details** shows the full output, and **Copy** copies it for a bug report. **Try again** repeats the action, e.g. after a network problem.

If the system misbehaves after a change, roll back. Restart, choose **Start bootloader from a read-only snapshot** in the boot menu and pick the state before the change. NazoOS Update then offers to make that state permanent ([details](update.md)).
