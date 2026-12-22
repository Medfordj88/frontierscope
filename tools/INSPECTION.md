# Nissan 14-pin software inspection

The question was whether existing software contains a useful connection tool for a Frontier whose FT232R opens but gives no DDL1 engine reply. The packages came from public download links. Their contents were inspected on Linux without launching Windows code or connecting to a vehicle. The exact CD that came with this adapter was unavailable.

## What was useful

| Download | What the package contains | Use for FrontierScope |
| --- | --- | --- |
| [ECUTalk 1.5.0](https://www.ecutalk.com.au/ecutalk.aspx) | Standalone managed Windows executable | The initialization routine provided the timing values below. |
| [Nissan DataScan I 1.63](https://nisscan.com/download-nds-i/) | Setup ZIP with CAB containing 19 files, including English.lang, the application and Windows components | Find ECU, debug logging, an ECU ID selector and tyre-size speed correction appear in its user interface strings. The last label alone does not establish truck programming capability. |
| [ConZult Free](https://www.ecutalk.com.au/install/) | Inno Setup installer with conzult.exe and logo.cnt | No separate connection utility in this installer. |
| [ScanTech Nissan](https://www.ecutalk.com.au/install/) | A separate 1.51 executable plus a setup CAB with 43 files, including STNHistory.txt, SAMPLE.log, Windows controls and a 1993 300ZX database | The history mentions adjusting transmit delays and repeating initialization. The sample log is useful for studying old log formats. The database is for a different vehicle. |

No standalone Linux driver, vehicle-specific clock generator or verified Frontier tire programming tool was identified. The Windows serial controls in the CABs are unnecessary for pyserial. No Windows code was copied into FrontierScope.

## Why test timing

In the downloaded ECUTalk build, static inspection showed default waits of 280 ms after the first FF and 70 ms after the second FF, followed by the engine address. It also showed a separate stream stop. These values came from the executable, not a Nissan specification. FrontierScope 0.4 tests the gaps independently of the optional initial stop. It does not duplicate the entire ECUTalk session.

The older test waited longer after sending all three bytes. Moving the pauses between the bytes changes what the adapter transmits. It cannot create a missing hardware clock. The 14-pin socket and FTDI identifier alone do not establish compatibility.

Close other serial programs. With the truck securely parked and ignition on, engine off, run the paced handshake in the main README. An EF request expects 10 and ED expects 12. Save the full timestamped trace, including any unexpected reply. A single FF can be an echo. A successful handshake does not validate the sensor map.

## Optional local copies on Zorin

From the extracted FrontierScope-0.4 folder, run the commands below to repeat the download and extraction. Skip the first line if the three commands are installed.

    sudo apt install curl libarchive-tools innoextract
    python3 tools/get_tools.py

The helper downloads the four original packages over HTTPS to a new consult-packages directory. It compares SHA-256 fingerprints before unpacking, then checks every listed output against inventory.csv. If you want a different fresh destination use --directory PATH. Keep the script and CSV together. A changed download stops the process. If the command fails, earlier files may remain.

The original archives are retained. Two unrelated setup and registration text files in the outer ScanTech ZIP are skipped during extraction and omitted from the inventory. ECUTalk stays as one executable. The 77 inventory entries include the original downloads and extracted files. Fingerprints only verify a match to the inspected copies. They do not certify safety. Treat these legacy files as untrusted and respect each program's license. No Windows application, installer, driver or registration tool is launched by the script.
