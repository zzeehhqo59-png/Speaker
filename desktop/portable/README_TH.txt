SPEAKER / WINDOWS PORTABLE
==========================

Release: Windows alternative for Smart App Control blocking unsigned Speaker-Windows.exe.

HOW TO USE
1. Extract the entire ZIP to a folder, for example C:\Speaker-Portable.
2. Double-click START_SPEAKER.cmd. Do not double-click an EXE.
3. Allow a private-network firewall connection when prompted.
4. Connect your phone by USB; enable USB tethering in Android settings.
5. If the USB adapter's IP address is missing, restart START_SPEAKER.cmd.
6. Enter the Windows USB-network IP and six-digit PIN in the Android Speaker app.
7. Press Connect and play an audio clip on the PC.

WHAT IT IS
This folder contains an original embedded CPython interpreter from python.org, verified by an Authenticode-signature check during the GitHub build. It uses regular Python source files and bundled libraries, not the unsigned PyInstaller EXE.

NO GUARANTEES
Windows Smart App Control could still block the CMD launcher or unsigned third-party native DLL/PYD libraries. Do NOT disable Smart App Control to run Speaker. It is safer to stop and share the exact warning if blocked.

LIMITATIONS
Only private USB tethering or local Wi-Fi; not Bluetooth. Audio is not encrypted and the connection uses TCP port 48750. USB tethering can cause your PC to use mobile data. Only audio output from the default Windows speaker is captured, and may play on both PC and phone.

SOURCES
https://github.com/zzeehhqo59-png/Speaker
https://www.python.org/
