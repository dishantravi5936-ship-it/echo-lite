"""Interactive setup. Secrets remain in the isolated runtime configuration."""
from getpass import getpass
from ultron.core.paths import get_config_dir
from ultron.server import echo_settings

path = get_config_dir() / "cloud-keys.env"
path.parent.mkdir(parents=True, exist_ok=True)
try:
    lines = path.read_text(encoding="utf-8-sig").splitlines()
except OSError:
    lines = []
for name in ("GEMINI_API_KEY", "ELEVENLABS_API_KEY"):
    value = getpass(f"{name} (Enter to retain existing): ").strip()
    if value:
        if any(ord(char) < 33 or ord(char) > 126 for char in value):
            print("Key contains unsupported characters; skipped.")
            continue
        lines = [line for line in lines if not line.startswith(name + "=")]
        lines.append(f"{name}={value}")
if lines:
    temporary = path.with_suffix(".tmp")
    temporary.write_text("\n".join(lines) + "\n", encoding="utf-8")
    temporary.replace(path)
voice = input("Authorized stock ElevenLabs voice ID (Enter for existing George): ").strip()
if voice:
    echo_settings.update(voice_id=voice)
if input("Enable Hybrid mode and check available Gemini models? [y/N] ").strip().lower() == "y":
    echo_settings.update(mode="hybrid")
    try:
        models = echo_settings.discover_gemini()
        print("Available text models:", ", ".join(models))
        selected = input("Exact model ID (Enter for automatic Flash selection): ").strip()
        if selected in models:
            echo_settings.update(gemini_model=selected)
        elif selected:
            print("That model is not in the accessible model list; automatic selection will be used.")
    except Exception as exc:
        print(f"Model discovery was unavailable ({type(exc).__name__}). Local fallback remains available.")
print("Configuration saved locally. No keys were displayed.")
