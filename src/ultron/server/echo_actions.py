"""Deterministic desktop commands on the existing Windows and browser tools."""
from __future__ import annotations

import re
import subprocess
import time
from pathlib import Path
from urllib.parse import parse_qs, quote_plus, urlparse
from uuid import uuid4

from ultron.core.paths import get_config_dir
from ultron.server import echo_settings

_DOCUMENTS: dict[str, Path] = {}
_WORKSPACE = get_config_dir() / "demo-workspace"
_SITE = {"youtube": "https://www.youtube.com/", "google": "https://www.google.com/", "github": "https://github.com/", "wikipedia": "https://www.wikipedia.org/", "stackoverflow": "https://stackoverflow.com/"}
_APPS = {"chrome": "Chrome", "edge": "Edge", "notepad": "Notepad", "calculator": "Calculator", "explorer": "Explorer", "file explorer": "Explorer", "vs code": "VS Code", "visual studio code": "VS Code", "vscode": "VS Code"}


def _browser_job(action: str, query: str = "", browser: str | None = None) -> str:
    from ultron.server import browser_control, echo_resources
    if echo_settings.get()["mode"] != "hybrid":
        return "Online browsing requires Hybrid mode. Say enable hybrid mode to continue."
    selected = browser or echo_settings.get()["browser"]
    if browser_control.installed_browser(selected) is None:
        return f"{selected.title()} is not installed."
    if browser_control._worker is None or browser_control._worker._ctx is None:
        allowed, reason = echo_resources.can_admit("browser")
        if not allowed:
            return f"{reason} Close an unused application and try again."
    if browser:
        echo_settings.update(browser=selected)

    def youtube_host(host: str) -> bool:
        return host == "youtube.com" or host.endswith(".youtube.com")

    def playback_advances(page, video) -> None:
        # Ads may start playing before the requested video. Wait for the actual
        # media, then independently check that its playback position advances.
        page.wait_for_function(
            "() => {const v=document.querySelector('video'); return v && !v.paused && v.readyState >= 2 && !document.querySelector('#movie_player.ad-showing')}",
            timeout=12000,
        )
        start_time = video.evaluate("v => v.currentTime")
        page.wait_for_function(
            "start => {const v=document.querySelector('video'); return v && !v.paused && v.currentTime > start + 0.25}",
            arg=start_time,
            timeout=6000,
        )

    def work(worker, operation=action):
        page = worker._page(browser=selected)
        host = (urlparse(page.url).hostname or "").lower()
        if operation == "tab":
            page = worker._ctx.new_page()
            worker._active = page
            worker._echo_last_host = ""
            page.bring_to_front()
            return f"Opened a new tab in {selected.title()}."
        if operation == "list_tabs":
            pages = list(worker._ctx.pages)
            if not pages:
                return f"No open tabs in {selected.title()}."
            items = [f"{i + 1}: {(p.title() or urlparse(p.url).hostname or 'blank')[:45]}" for i, p in enumerate(pages[:8])]
            return f"Open tabs in {selected.title()}: " + " | ".join(items)
        if operation == "switch_tab":
            pages = list(worker._ctx.pages)
            if not pages:
                return f"No open tabs in {selected.title()}."
            if query == "next":
                cur = pages.index(page) if page in pages else -1
                target_page = pages[(cur + 1) % len(pages)]
            else:
                idx = int(query) - 1 if query.isdigit() else -1
                if not 0 <= idx < len(pages):
                    return f"Tab number must be between 1 and {len(pages)}."
                target_page = pages[idx]
            worker._active = target_page
            worker._echo_last_host = (urlparse(target_page.url).hostname or "").lower()
            target_page.bring_to_front()
            return f"Switched to tab: {(target_page.title() or target_page.url)[:60]}."
        if operation == "list_results":
            if not youtube_host(host) or urlparse(page.url).path != "/results":
                return "Search YouTube first to list visible results."
            links = page.locator('ytd-video-renderer a#video-title[href*="watch?v="]')
            found = []
            for i in range(min(links.count(), 5)):
                item = links.nth(i)
                title = (item.get_attribute("title") or item.inner_text()).strip()
                if title:
                    found.append(f"{i + 1}. {title[:65]}")
            return "YouTube results: " + " | ".join(found) if found else "No visible YouTube results found."
        if operation in {"open", "google", "youtube", "search"}:
            youtube = operation == "youtube" or (operation == "search" and youtube_host(host))
            url = query if operation == "open" else (f"https://www.youtube.com/results?search_query={quote_plus(query)}" if youtube else f"https://www.google.com/search?q={quote_plus(query)}")
            page.goto(url, wait_until="domcontentloaded", timeout=22000)
            page.bring_to_front()
            actual = urlparse(page.url)
            worker._echo_last_host = actual.hostname or ""
            expected = urlparse(url)
            if actual.hostname != expected.hostname and (actual.hostname or "").removeprefix("www.") != (expected.hostname or "").removeprefix("www."):
                return f"{selected.title()} reached {actual.hostname or 'a different page'}; please check the visible browser."
            if operation == "open":
                return f"Opened {actual.hostname} in {selected.title()}."
            if youtube:
                try:
                    page.locator('ytd-video-renderer a#video-title[href*="watch?v="]').first.wait_for(state="visible", timeout=12000)
                except Exception:
                    return f"Opened the YouTube search in {selected.title()}, but its results are not visible yet. Check the browser for a consent or network prompt."
                return f"YouTube results for {query} are visible in {selected.title()}. Choose a result by number or title."
            return f"Google search for {query} is open in {selected.title()}."
        if operation == "play":
            if not youtube_host(host) or urlparse(page.url).path != "/results":
                if query in {"first", "first video", "first result", "second", "second video", "second result"}:
                    return "Search YouTube first, then select a visible result."
                page.goto(f"https://www.youtube.com/results?search_query={quote_plus(query)}", wait_until="domcontentloaded", timeout=22000)
                page.locator('ytd-video-renderer a#video-title[href*="watch?v="]').first.wait_for(state="visible", timeout=12000)
            links = page.locator('ytd-video-renderer a#video-title[href*="watch?v="]')
            candidates = []
            for i in range(min(links.count(), 12)):
                item = links.nth(i)
                title = (item.get_attribute("title") or item.inner_text()).strip()
                href = item.get_attribute("href") or ""
                if title and href.startswith("/watch?v="):
                    candidates.append((title, href, item))
            if not candidates:
                return "No matching visible YouTube videos were found."
            if query in ("first", "first video", "first result", "first youtube video", "1st", "1st video", "1st result"):
                chosen = candidates[0]
            elif query in ("second", "second video", "second result", "second youtube video", "2nd", "2nd video", "2nd result") and len(candidates) > 1:
                chosen = candidates[1]
            else:
                matches = [item for item in candidates if query.casefold() == item[0].casefold() or query.casefold() in item[0].casefold()]
                if len(matches) != 1:
                    return "Which video should I play? " + " | ".join(title for title, _, _ in candidates[:4])
                chosen = matches[0]
            title, href, item = chosen
            item.click(timeout=10000)
            page.wait_for_url(re.compile(r"https://(?:www\.)?youtube\.com/watch\?"), timeout=15000)
            if parse_qs(urlparse(page.url).query).get("v") != parse_qs(urlparse(href).query).get("v"):
                return "The actual video differs from the selected result. Please check the browser."
            video = page.locator("video").first
            try:
                video.wait_for(state="attached", timeout=12000)
                if video.evaluate("v => v.paused"):
                    play = page.locator("button.ytp-play-button").first
                    if play.is_visible():
                        play.click(timeout=5000)
                playback_advances(page, video)
                return f"Playing {title} in {selected.title()}."
            except Exception:
                return f"Opened the selected video, {title}, in {selected.title()}. Playback is not verified."
        if operation in {"pause", "resume"}:
            if not youtube_host(host) or urlparse(page.url).path != "/watch":
                return "I don't have an active selected YouTube video."
            page.bring_to_front()
            video = page.locator("video").first
            if not video.count():
                return "The selected video player is unavailable."
            paused = bool(video.evaluate("v => v.paused"))
            wanted = operation == "pause"
            if paused != wanted:
                button = page.locator("button.ytp-play-button").first
                if not button.is_visible():
                    return "The video playback control isn't visible."
                button.click(timeout=5000)
                page.wait_for_function("paused => document.querySelector('video')?.paused === paused", arg=wanted, timeout=5000)
            if not wanted:
                try:
                    playback_advances(page, video)
                except Exception:
                    return "The player was resumed, but the requested video has not started advancing yet."
            return "Paused the selected video." if wanted else "Resumed the selected video."
        return "Unknown browser operation."

    def recover(worker):
        try:
            return work(worker)
        except Exception as exc:
            if type(exc).__name__ != "TargetClosedError":
                raise
            previous_host = getattr(worker, "_echo_last_host", "")
            worker.close_browser()
            # Reopen explicit navigation once if the user closed the controlled
            # target. Never replay a click or a playback command on a new page.
            if action in {"open", "google", "youtube", "search", "tab"}:
                return work(worker, "youtube" if action == "search" and youtube_host(previous_host) else action)
            return "The controlled browser was closed. Open or search YouTube again."

    try:
        return browser_control._w().call(recover, timeout=85)
    except Exception as exc:
        return f"{selected.title()} operation could not be verified ({type(exc).__name__}). Check the visible browser and network."


def observe_window(read_text: bool = False) -> str:
    """Read only the active visible window, excluding other tabs and password fields."""
    from ultron.server import desktop_control as desktop
    from ultron.server.ultron_safety import redact, looks_secret
    import uiautomation as auto

    with auto.UIAutomationInitializerInThread():
        win = desktop._window("")
        if win is None or not win.NativeWindowHandle:
            return "I cannot find an active desktop window."
        title = redact(win.Name or "Untitled window")
        controls = [entry for entry in desktop._snapshot(win, fresh=True) if not entry.password]
        names = list(dict.fromkeys(redact(entry.name) for entry in controls
            if entry.name and not looks_secret(entry.name)
            and entry.type in {"Button", "MenuItem", "Hyperlink", "ComboBox"}))[:35 if title.casefold() == "calculator" else 20]
        result = f"Active-window observation: {title}."
        if names:
            result += " Visible controls: " + ", ".join(names) + "."
        if value := desktop.calculator_display(win):
            result += " " + value + "."
        if not read_text:
            return result if names else result + " Windows did not expose named visible controls."
        # Browser accessibility exposes element labels, and Notepad exposes the
        # selected document as a TextPattern. Never traverse inactive tab text.
        bounds = win.BoundingRectangle
        documents = []
        for n, (control, _) in enumerate(auto.WalkControl(win, maxDepth=12)):
            if n > 350:
                break
            try:
                if control.ControlTypeName != "DocumentControl" or control.IsOffscreen or control.IsPassword:
                    continue
                box = control.BoundingRectangle
                if box.right <= box.left or box.bottom <= box.top or box.right <= bounds.left or box.left >= bounds.right or box.bottom <= bounds.top or box.top >= bounds.bottom:
                    continue
                pattern = control.GetTextPattern()
                if pattern:
                    documents.append(pattern)
            except Exception:
                continue
        if len(documents) != 1:
            return result + " A single visible readable document could not be isolated."
        try:
            ranges = documents[0].GetVisibleRanges()
            visible = " ".join(r.GetText(1000) for r in ranges).strip()[:1000]
            if visible and not looks_secret(visible):
                result += " Visible text: " + redact(visible)
            elif visible:
                result += " The visible text may contain sensitive data."
            else:
                result += " No readable visible text was exposed."
        except Exception:
            result += " Windows did not expose the visible text range."
        return result


def visual_window() -> str:
    """Opt-in, local image interpretation of just the active, visible window."""
    import os
    import base64
    import ctypes
    import ctypes.wintypes as wintypes
    import io
    import httpx
    import psutil
    import uiautomation as auto
    from PIL import ImageGrab
    from ultron.server import desktop_control as desktop, ultron_brain
    from ultron.server.ultron_safety import redact
    if os.environ.get("ECHO_QUALIFIED_VISION") != "1" or psutil.virtual_memory().available < 2100 * 2**20:
        return "Local image interpretation requires more available memory. " + observe_window()
    if not ultron_brain._LOCAL_INFERENCE_LOCK.acquire(blocking=False):
        return "A local inference is already running. " + observe_window()
    try:
        with auto.UIAutomationInitializerInThread():
            win = desktop._window("")
            if win is None or not desktop.focus(win.NativeWindowHandle):
                return "I couldn't isolate a visible active window."
            if any(control.password for control in desktop._snapshot(win, fresh=True)):
                return "A password field is visible, so I will use only accessibility information."
            rect = wintypes.RECT()
            if not ctypes.windll.user32.GetWindowRect(win.NativeWindowHandle, ctypes.byref(rect)):
                return "Could not determine the active window capture area."
            title = redact(win.Name or "Untitled window")
            image = ImageGrab.grab(bbox=(rect.left, rect.top, rect.right, rect.bottom), all_screens=True)
        image.thumbnail((768, 768))
        encoded = io.BytesIO()
        image.convert("RGB").save(encoded, format="JPEG", quality=75)
        with httpx.Client(timeout=75, trust_env=False) as client:
            response = client.post("http://127.0.0.1:11434/api/chat", json={
                "model": ultron_brain.LOCAL_MODEL, "messages": [{"role": "user", "content": "Describe just this window and its visible controls briefly. Do not reproduce secret or credential data.", "images": [base64.b64encode(encoded.getvalue()).decode()]}],
                "stream": False, "think": False, "keep_alive": 0, "options": {"num_ctx": 2048, "num_predict": 150}})
            response.raise_for_status()
        description = redact(response.json().get("message", {}).get("content", "").strip())
        return f"Active-window local image observation: {title}. {description or 'The model returned no description.'}"
    except Exception:
        return "Image interpretation was unavailable. " + observe_window()
    finally:
        ultron_brain._LOCAL_INFERENCE_LOCK.release()


def _open_document(path: Path) -> str:
    from ultron.server import desktop_control as desktop
    subprocess.Popen(["notepad.exe", str(path)], shell=False)
    for _ in range(20):
        try:
            hwnd = desktop._find_hwnd(path.stem.lower(), "notepad", min_rank=2)
            if hwnd:
                import ctypes
                title = ctypes.create_unicode_buffer(512)
                ctypes.windll.user32.GetWindowTextW(hwnd, title, 512)
                if path.stem.casefold() in title.value.casefold():
                    desktop.focus(hwnd)
                    return f"Opened {path.name} visibly in Notepad."
        except Exception:
            pass
        time.sleep(0.15)
    return f"Saved {path.name}, but I could not verify the Notepad window."


def _write(conv: str, content: str) -> str:
    _WORKSPACE.mkdir(parents=True, exist_ok=True)
    draft = _WORKSPACE / f"draft-{uuid4().hex[:8]}.txt"
    with draft.open("x", encoding="utf-8") as file:
        file.write(content.strip() + "\n")
    _DOCUMENTS[conv] = draft
    return _open_document(draft) + " Say save it as a filename to create the final copy in the approved demo workspace."


def _save(conv: str, filename: str) -> str:
    source = _DOCUMENTS.get(conv)
    if source is None or not source.is_file():
        return "Create a scoped Notepad draft first."
    filename = filename.strip().strip('"') or f"AI-introduction-{uuid4().hex[:6]}.txt"
    if not re.fullmatch(r"[\w .-]{1,100}", filename) or filename in {".", ".."}:
        return "Use a simple filename inside the approved demo workspace."
    if not filename.lower().endswith(".txt"):
        filename += ".txt"
    dest = (_WORKSPACE / filename).resolve()
    if dest.parent != _WORKSPACE.resolve():
        return "Choose a filename inside the approved demo workspace."
    try:
        with dest.open("x", encoding="utf-8") as file:
            file.write(source.read_text(encoding="utf-8"))
    except FileExistsError:
        return "That filename already exists. Choose another name."
    _DOCUMENTS[conv] = dest
    return _open_document(dest) + f" Saved at {dest}."


def handle(conv: str, text: str, said: str, run_tool) -> str | None:
    """Handle explicit, bounded commands before asking the local model to plan."""
    text = text.strip().rstrip(".?!")
    low = text.casefold()
    if m := re.fullmatch(r"(?:enable |switch to |turn on )?(offline|hybrid)(?: mode)?", low):
        echo_settings.update(mode=m[1])
        return f"{m[1].title()} mode enabled."
    if low in {"stop listening", "turn off microphone", "turn off the microphone", "mute microphone", "mute mic", "microphone off", "mic off"}:
        echo_settings.update(mic_enabled=False)
        return "Microphone is now off. Re-enable it in settings or HUD when you want voice input."
    if low in {"start listening", "turn on microphone", "turn on the microphone", "unmute microphone", "unmute mic", "microphone on", "mic on"}:
        echo_settings.update(mic_enabled=True)
        return "Microphone is now on."
    if low in {"be quiet", "do not disturb", "enable do not disturb", "turn on do not disturb", "quiet mode", "enable quiet mode"}:
        echo_settings.update(dnd=True)
        return "Do Not Disturb enabled. Text chat remains available."
    if low in {"disable do not disturb", "turn off do not disturb", "exit quiet mode", "disable quiet mode", "end do not disturb"}:
        echo_settings.update(dnd=False)
        return "Do Not Disturb disabled."
    if low in {"mute voice", "disable speaking", "turn off speech", "stop speaking mode"}:
        echo_settings.update(speaking_enabled=False)
        return "Spoken responses muted."
    if low in {"unmute voice", "enable speaking", "turn on speech"}:
        echo_settings.update(speaking_enabled=True)
        return "Spoken responses enabled."
    if low in {"system status", "resource status", "gpu status", "memory status", "ram status"}:
        from ultron.server import echo_resources
        snap = echo_resources.snapshot()
        gpu_part = f" GPU: {snap['gpu_name']}, {snap['vram_used_mb']}/{snap['vram_total_mb']} MiB VRAM, {snap['gpu_util_percent']}% util." if snap["gpu_name"] else " GPU: not detected."
        return f"RAM: {snap['ram_available_mb']} MiB free of {snap['ram_total_mb']} MiB ({snap['pressure_level']}).{gpu_part} Recommended backend: {snap['recommended_backend']}."
    if m := re.fullmatch(r"create (?:a )?(?:test )?folder (?:called |named )?([\w .-]{1,80})", text, re.I):
        folder_name = m[1].strip().strip(".")
        if not folder_name:
            return "Provide a valid folder name."
        dest = (_WORKSPACE / folder_name).resolve()
        if dest.parent != _WORKSPACE.resolve():
            return "Choose a simple folder name inside the demo workspace."
        dest.mkdir(parents=True, exist_ok=True)
        return f"Created folder {dest.name} in the demo workspace."
    if m := re.fullmatch(r"find (?:the )?file (.+)", text, re.I):
        needle = m[1].strip().strip('"').casefold()
        if not needle:
            return "Tell me which filename to search for."
        matches = []
        for root in (_WORKSPACE, Path.home() / "Documents"):
            if not root.exists():
                continue
            for item in root.rglob("*"):
                if item.is_file() and needle in item.name.casefold():
                    matches.append(str(item))
                    if len(matches) >= 5:
                        break
            if len(matches) >= 5:
                break
        if not matches:
            return f"No files matching {m[1].strip()} were found in the demo workspace or Documents."
        return "Found: " + "; ".join(matches)
    if m := re.fullmatch(r"read (?:the )?file ([\w .-]{1,100})", text, re.I):
        from ultron.server.ultron_safety import looks_secret, redact
        target_file = (_WORKSPACE / m[1].strip()).resolve()
        if target_file.parent != _WORKSPACE.resolve() or not target_file.is_file():
            return f"File {m[1].strip()} was not found in the demo workspace."
        if target_file.suffix.lower() not in {".txt", ".md", ".json", ".csv", ".log"}:
            return "Only plain text files (.txt, .md, .json, .csv, .log) can be read directly."
        content = target_file.read_text(encoding="utf-8", errors="replace")[:1500].strip()
        if not content:
            return f"{target_file.name} is empty."
        if looks_secret(content):
            return f"{target_file.name} may contain sensitive data, so I did not display it."
        return f"Contents of {target_file.name}: {redact(content)}"
    if m := re.fullmatch(r"rename (?:the )?file ([\w .-]{1,100}) to ([\w .-]{1,100})", text, re.I):
        src = (_WORKSPACE / m[1].strip()).resolve()
        dst = (_WORKSPACE / m[2].strip()).resolve()
        if src.parent != _WORKSPACE.resolve() or dst.parent != _WORKSPACE.resolve():
            return "Rename is restricted to simple filenames inside the demo workspace."
        if not src.is_file():
            return f"File {m[1].strip()} was not found in the demo workspace."
        if dst.exists():
            return f"{dst.name} already exists. Choose a different name."
        src.rename(dst)
        return f"Renamed {src.name} to {dst.name}."
    if m := re.fullmatch(r"move (?:the )?file ([\w .-]{1,100}) to (?:folder )?([\w .-]{1,80})", text, re.I):
        src = (_WORKSPACE / m[1].strip()).resolve()
        folder = (_WORKSPACE / m[2].strip()).resolve()
        if src.parent != _WORKSPACE.resolve() or folder.parent != _WORKSPACE.resolve():
            return "Move is restricted to the demo workspace."
        if not src.is_file():
            return f"File {m[1].strip()} was not found in the demo workspace."
        folder.mkdir(parents=True, exist_ok=True)
        dst = folder / src.name
        if dst.exists():
            return f"{dst.name} already exists in {folder.name}."
        src.rename(dst)
        return f"Moved {src.name} to {folder.name}."
    if re.match(r"^(?:delete|remove)\s+(?:the\s+)?(?:file|folder)\s+", low):
        return "Deleting files or folders requires explicit owner confirmation. No changes were made."
    if low in {"list tabs", "list open tabs", "show tabs", "which tabs are open"}:
        return _browser_job("list_tabs")
    if low in {"next tab", "switch to next tab"}:
        return _browser_job("switch_tab", "next")
    if m := re.fullmatch(r"switch (?:to )?tab (\d+)", low):
        return _browser_job("switch_tab", m[1])
    if low in {"list youtube results", "read youtube results", "list search results", "read search results"}:
        return _browser_job("list_results")
    # Whisper may omit the colon in a spoken "Ask Gemini ...".
    if m := re.fullmatch(r"(?:ask gemini(?: \(public\))?|public gemini)(?:\s*[:,-]\s*|\s+(?:to\s+)?)(.+)", text, re.I):
        return echo_settings.public_reason(m[1])
    if low in {"what can you do", "what are your capabilities", "who are you"}:
        return "I'm ECHO. I can answer questions locally, open applications, create approved text documents, browse and control YouTube in Hybrid mode, read visible controls in the active window, set reminders and remember preferences."
    if re.fullmatch(r"(?:which|what) model (?:are you using|do you use|is running|are you|is this)", low):
        config = echo_settings.status()
        answer = f"I'm using {config['local_model']} through Ollama. {config['mode'].title()} mode is active."
        if config['mode'] == 'hybrid':
            answer += f" Gemini is available for explicit public requests using {config.get('gemini_model', 'the model selected from the API')}." if config['gemini_configured'] else " Gemini is not configured."
        return answer
    if m := re.fullmatch(r"(?:what is |calculate )?(-?\d{1,10}) (plus|minus|times|multiplied by|divided by) (-?\d{1,10})", low):
        left, right = int(m[1]), int(m[3])
        op = m[2]
        if op == "divided by" and right == 0:
            return "Division by zero is undefined."
        result = {"plus": lambda: left + right, "minus": lambda: left - right,
                  "times": lambda: left * right, "multiplied by": lambda: left * right,
                  "divided by": lambda: left / right}[op]()
        answer = str(result) if isinstance(result, int) else f"{result:.12g}"
        return f"{left} {op} {right} is {answer}."
    if m := re.fullmatch(r"remember (?:that )?(.+)", text, re.I):
        return run_tool(conv, "remember", {"fact": m[1]}, said)
    if m := re.fullmatch(r"remind me (?:about |to )?(.+?) in (\d+|one|two|three|four|five|ten|fifteen|thirty) (minute|minutes|hour|hours)", text, re.I):
        numbers = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "ten": 10, "fifteen": 15, "thirty": 30}
        count = int(m[2]) if m[2].isdigit() else numbers[m[2].lower()]
        return run_tool(conv, "set_reminder", {"text": m[1], "in_minutes": count * (60 if m[3].lower().startswith("hour") else 1)}, said)
    if m := re.fullmatch(r"(?:open|launch|start|switch to|focus) (?:the )?(chrome|edge|notepad|calculator|explorer|file explorer|vs code|visual studio code|vscode)(?: browser| app)?", low):
        if m[1] in {"chrome", "edge"}:
            echo_settings.update(browser=m[1])
        return run_tool(conv, "open_app", {"name": _APPS[m[1]]}, said)
    if m := re.fullmatch(r"open (chrome|edge) and search (google|youtube)(?: for)? (.+)", text, re.I):
        return _browser_job(m[2].lower(), m[3], m[1].lower())
    if m := re.fullmatch(r"(?:open|visit) (youtube|google|github|wikipedia|stackoverflow|https?://[^ ]+|[\w.-]+\.[a-z]{2,}(?:/[^ ]*)?)(?: (?:in|using|with) (chrome|edge))?", text, re.I):
        address = _SITE.get(m[1].lower(), m[1])
        if not address.startswith(("http://", "https://")):
            address = "https://" + address
        if not urlparse(address).hostname or urlparse(address).username or urlparse(address).password:
            return "Please provide a public web address."
        return _browser_job("open", address, m[2].lower() if m[2] else None)
    if m := re.fullmatch(r"(?:open |create )?(?:a )?new (?:browser )?tab(?: in (chrome|edge))?", low):
        return _browser_job("tab", browser=m[1])
    if m := re.fullmatch(r"(?:search (google|youtube)(?: for)?|search for|search) (.+?)(?: in (chrome|edge))?", text, re.I):
        return _browser_job(m[1].lower() if m[1] else "search", m[2], m[3].lower() if m[3] else None)
    if m := re.fullmatch(r"play (?:the )?(.+?)( on youtube)?", text, re.I):
        from ultron.server import browser_control
        if m[2] or (browser_control._worker is not None and browser_control._worker._ctx is not None):
            target = re.sub(r"\s+youtube\s+(video|result)$", r" \1", m[1].strip(), flags=re.I).lower()
            return _browser_job("play", target)
    if low in {
        "pause", "pause it", "pause playback", "pause video", "pause the video",
        "pause youtube", "pause youtube video", "pause the youtube video",
        "resume", "resume it", "resume playback", "resume video", "resume the video",
        "resume youtube", "resume youtube video", "resume the youtube video",
    }:
        from ultron.server import browser_control
        if browser_control._worker is not None and browser_control._worker._ctx is not None:
            return _browser_job("pause" if low.startswith("pause") else "resume")
        if "youtube" in low or "the video" in low:
            return "I don't have an active selected YouTube video."
    if re.fullmatch(r"(?:describe|observe|look at) (?:my |the )?(?:active window|screen) visually", low):
        return visual_window()
    if re.fullmatch(r"(?:what(?: is|'s) on my screen|what can you see on my screen|which application is open|what buttons are visible|describe my screen|read the text in this window|read this window|what is on the screen)", low):
        try:
            return observe_window("read" in low)
        except Exception as exc:
            return f"Active-window observation failed ({type(exc).__name__})."
    if m := re.fullmatch(r"(?:click|open) (?:the )?(search box|search field|visible control .+|button .+)", text, re.I):
        target = re.sub(r"^(?:visible control|button)\s+", "", m[1], flags=re.I)
        if target.lower() in {"search box", "search field"}:
            return run_tool(conv, "desktop_keys", {"keys": "ctrl+f", "app": ""}, said)
        from ultron.server import desktop_control as desktop
        import uiautomation as auto
        with auto.UIAutomationInitializerInThread():
            window = desktop._window("")
            if window is None:
                return "No active window was found."
            elements = desktop._elements(window)
            matches = [idx for idx, item in enumerate(elements, 1) if not item.password and item.name.casefold() == target.casefold()]
            if len(matches) != 1:
                return f"I found {len(matches)} exact matches for {target}. Name one visible control explicitly."
            desktop._SHOWN[window.NativeWindowHandle] = elements
            return run_tool(conv, "desktop_click", {"id": matches[0], "app": ""}, said)
    if re.fullmatch(r"write (?:a )?(?:short )?introduction (?:about|to|on) (?:artificial intelligence|ai)(?: in notepad)?", low):
        return _write(conv, "Artificial intelligence (AI) is a branch of computer science that enables machines to perform tasks normally associated with human intelligence. AI systems learn from data, recognize patterns, and make decisions to solve problems. Applications range from healthcare and education to automation and personal assistants.")
    if m := re.fullmatch(r"(?:write|type) (?:the text )?[\"'](.+)[\"'](?: in notepad)?", text, re.I | re.S):
        return _write(conv, m[1])
    if m := re.fullmatch(r"save (?:it|the document|the file)(?: as (.+))?", text, re.I):
        return _save(conv, m[1] or "")
    return None
