from watchcompanion.preferences import DevicePreferenceStore


def test_store_returns_none_when_empty(tmp_path):
    store = DevicePreferenceStore(tmp_path / "settings.json")

    assert store.load_default() is None


def test_store_persists_default_address(tmp_path):
    store = DevicePreferenceStore(tmp_path / "settings.json")

    store.save_default("AA:BB:CC:DD:EE:FF")

    assert store.load_default() == "AA:BB:CC:DD:EE:FF"


def test_store_persists_default_name(tmp_path):
    store = DevicePreferenceStore(tmp_path / "settings.json")

    store.save_default_name("Pixel Watch")

    assert store.load_default_name() == "Pixel Watch"


def test_store_clears_default(tmp_path):
    path = tmp_path / "settings.json"
    store = DevicePreferenceStore(path)
    store.save_default("11:22:33:44:55:66")
    store.save_default_name("Pixel Watch")

    store.clear_default()

    assert not path.exists() or store.load_default() is None
    assert not path.exists() or store.load_default_name() is None


def test_store_persists_locate_sound_path(tmp_path):
    store = DevicePreferenceStore(tmp_path / "settings.json")

    store.save_locate_sound_path("/storage/emulated/0/Music/locate.mp3")

    assert store.load_locate_sound_path() == "/storage/emulated/0/Music/locate.mp3"


def test_store_clears_locate_sound_path(tmp_path):
    path = tmp_path / "settings.json"
    store = DevicePreferenceStore(path)
    store.save_locate_sound_path("/storage/emulated/0/Music/locate.mp3")

    store.clear_locate_sound_path()

    assert store.load_locate_sound_path() is None


def test_store_persists_wifi_credentials(tmp_path):
    store = DevicePreferenceStore(tmp_path / "settings.json")

    store.save_wifi_credentials("HomeNetwork", "secret123")

    assert store.load_wifi_ssid() == "HomeNetwork"
    assert store.load_wifi_password() == "secret123"

