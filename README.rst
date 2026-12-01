Watch Companion
===============

Watch Companion is a BeeWare/Toga application that sends the current time and
date to an ESP32-S3 smartwatch over Bluetooth. When the "Send Time Update"
button connects to a bonded device, the watch receives an ISO-8601 timestamp so
it can adjust its internal RTC.

Used to connect to the `Arcane Watch <https://github.com/d3fstyle/arcane-watch>`_

Current feature set
-------------------

* Detects the first paired Bluetooth Classic device (or one whose name/address
  contains ``WATCHCOMPANION_DEVICE_HINT``) and opens an RFCOMM channel using the
  Serial Port Profile UUID.
* Lists every bonded smartwatch so you can pick it directly in the UI, syncs as
  soon as you choose it, remembers the selection for the next launch, and offers
  a reset option to pick a different device later.
* Sends the local time as ``YYYY-mm-ddTHH:MM:SS±zzzz`` followed by a newline as
  soon as the connection succeeds.
* Provides immediate UI feedback for successful syncs or common error cases
  (adapter unavailable, device missing, connection failure).
* Falls back to a disabled UI when the app is run outside the Android build so
  you can still work on layout/logic via ``briefcase dev``.
* Includes a locate-phone workflow: the app remembers a selected MP3 path for a
  looping alarm and exposes a fixed BLE command contract for the watch to
  trigger the phone-locate alarm.

Locate protocol
---------------

The watch should act as a BLE client and write a single byte to the phone:

* Service UUID: ``19B10010-E8F2-537E-4F6C-D104768A1214``
* Characteristic UUID: ``19B10011-E8F2-537E-4F6C-D104768A1214``
* Start locate command: ``0x01``

The Android app side now uses these constants as the contract for the upcoming
watch firmware implementation.

Local development
-----------------

1. Create a virtual environment and install the Briefcase tooling::

       python -m venv .venv
       source .venv/bin/activate
       python -m pip install --upgrade pip briefcase

2. Install the project dependencies, run the test suite, and launch the desktop
   preview::

       cd watchcompanion
       python -m pip install -e .
       python -m pytest
       briefcase dev

   The desktop preview shows the UI but Bluetooth stays disabled because the
   Android stack is not available.

Android packaging
-----------------

Follow the `BeeWare Android prerequisites <https://docs.beeware.org/en/latest/tutorial/tutorial-3/android.html>`_
(JDK, Android SDK/NDK, device/emulator, USB debugging). Then package and run::

    briefcase create android
    briefcase build android
    briefcase run android

The template declares the ``BLUETOOTH``, ``BLUETOOTH_ADMIN`` and
``BLUETOOTH_CONNECT`` permissions so the packaged app can talk to bonded devices
on Android 12+.

Configuration
-------------

``WATCHCOMPANION_DEVICE_HINT``
    Optional substring that must appear in the bonded device's name or MAC
    address. If not provided, the first paired device is used.

``WATCHCOMPANION_SERVICE_UUID``
    UUID of the Serial Port Profile exposed by the watch. Defaults to the
    standard ``00001101-0000-1000-8000-00805F9B34FB`` RFCOMM UUID.

Firmware expectations
---------------------

The ESP32 firmware should listen on the configured RFCOMM UUID, read UTF-8
payloads, and parse ISO timestamps that end with a newline. Update
``watchcompanion/bluetooth.py`` if your watch needs a different payload format.
