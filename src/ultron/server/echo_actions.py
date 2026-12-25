"""Deterministic desktop commands routed via IntentRouter, typed tools, planner, and context."""
from __future__ import annotations

import os
import re
import subprocess
import time
from contextvars import ContextVar
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qs, quote_plus, urlparse
from uuid import uuid4

from ultron.core.paths import get_config_dir
from ultron.server import echo_context, echo_planner, echo_settings, echo_tools
from ultron.server.router import IntentRouter, RouteDecision

_DOCUMENTS: dict[str, Path] = {}
_WORKSPACE = get_config_dir() / "demo-workspace"
_SITE = {
    "youtube": "https://www.youtube.com/",
    "google": "https://www.google.com/",
    "github": "https://github.com/",
    "wikipedia": "https://www.wikipedia.org/",
    "stackoverflow": "https://stackoverflow.com/",
}
_ROUTER = IntentRouter()
_LAST_ROUTE: dict | None = None
_ACTIVE_CONV: ContextVar[str] = ContextVar("echo_active_conv", default="")
_ORDINAL_IDX = {"first": 0, "1st": 0, "second": 1, "2nd": 1, "third": 2, "3rd": 2}


def last_route() -> dict | None:
    """Return telemetry from the most recent IntentRouter decision (for tests/HUD)."""
    return dict(_LAST_ROUTE) if _LAST_ROUTE is not None else None


def _record_route(decision: RouteDecision, intent: str) -> None:
    global _LAST_ROUTE
    _LAST_ROUTE = {
        "layer": decision.layer,
        "intent": intent,
        "tool": decision.tool_call.name if decision.tool_call else None,
        "reason_code": decision.reason_code,
        "latency_ms": decision.latency_ms,
        "llm_calls": decision.llm_calls,
    }


def _extract_visible_results(page, youtube: bool) -> list[dict]:
    items: list[dict] = []
    if youtube:
        links = page.locator('ytd-video-renderer a#video-title[href*="watch?v="]')
        for i in range(min(links.count(), 5)):
            item = links.nth(i)
            title = (item.get_attribute("title") or item.inner_text()).strip()
            href = item.get_attribute("href") or ""
            if title:
                url = f"https://www.youtube.com{href}" if href.startswith("/") else href
                items.append({"index": len(items) + 1, "title": title[:120], "url": url})
    else:
        links = page.locator("div#search a:has(h3)")
        for i in range(min(links.count(), 5)):
            item = links.nth(i)
            try:
                title = item.locator("h3").first.inner_text().strip()
                href = item.get_attribute("href") or ""
            except Exception:
                continue
            if title and href.startswith(("http://", "https://")):
                items.append({"index": len(items) + 1, "title": title[:120], "url": href})
    return items


def _browser_job(action: str, query: str = "", browser: str | None = None) -> str:
    from ultron.server import browser_control, echo_resources
    conv = _ACTIVE_CONV.get()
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
        if operation == "identity":
            ident = worker.identity(page)
            return f"Active tab {ident['tab_index']}/{ident['tab_count']} in {ident['browser'].title()} (profile {Path(ident['profile']).name}): {ident['title'] or 'Untitled'} ({ident['url'] or 'about:blank'})."
        if operation == "back":
            page.go_back(wait_until="domcontentloaded", timeout=15000)
            return f"Went back to {(page.title() or page.url)[:80]} in {selected.title()}."
        if operation == "forward":
            page.go_forward(wait_until="domcontentloaded", timeout=15000)
            return f"Went forward to {(page.title() or page.url)[:80]} in {selected.title()}."
        if operation == "reload":
            page.reload(wait_until="domcontentloaded", timeout=20000)
            return f"Reloaded {(page.title() or page.url)[:80]} in {selected.title()}."
        if operation == "page_info":
            from ultron.server.ultron_safety import redact
            body_text = ""
            if page.url and page.url != "about:blank":
                try:
                    body_text = re.sub(r"\s+", " ", page.inner_text("body", timeout=8000)).strip()[:500]
                except Exception:
                    body_text = ""
            ident = worker.identity(page)
            summary = f"{ident['browser'].title()} tab {ident['tab_index']}/{ident['tab_count']} — Title: {redact(ident['title'] or 'Untitled')}. URL: {redact(ident['url'])}."
            if body_text:
                summary += f" Visible text: {redact(body_text)}"
            return summary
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
            is_yt = youtube_host(host) and urlparse(page.url).path == "/results"
            is_google = ("google." in host) and urlparse(page.url).path == "/search"
            if not is_yt and not is_google:
                return "Search YouTube or Google first to list visible results."
            found = _extract_visible_results(page, youtube=is_yt)
            if conv and found:
                echo_context.get_context_store().record(conv, items=found, last_target=found[0])
            label = "YouTube" if is_yt else "Search"
            return (
                f"{label} results: " + " | ".join(f"{it['index']}. {it['title'][:65]}" for it in found)
                if found
                else f"No visible {label} results found."
            )
        if operation == "first_result":
            idx = _ORDINAL_IDX.get((query or "first").lower(), 0)
            if conv:
                ctx_items = echo_context.get_context_store().get_state(conv).get("items") or []
                if 0 <= idx < len(ctx_items):
                    it = ctx_items[idx]
                    return f"Result {idx + 1}: {it['title']}" + (f" ({it['url']})" if it.get("url") else "")
            is_yt = youtube_host(host) and urlparse(page.url).path == "/results"
            is_google = ("google." in host) and urlparse(page.url).path == "/search"
            if not is_yt and not is_google:
                return "No search results are available yet. Search Google or YouTube first."
            found = _extract_visible_results(page, youtube=is_yt)
            if conv and found:
                echo_context.get_context_store().record(conv, items=found, last_target=found[0])
            if 0 <= idx < len(found):
                it = found[idx]
                return f"Result {idx + 1}: {it['title']}" + (f" ({it['url']})" if it.get("url") else "")
            return "No matching visible search result was found."
        if operation in {"open", "google", "youtube", "search"}:
            youtube = operation == "youtube" or (operation == "search" and youtube_host(host))
            url = query if operation == "open" else (
                f"https://www.youtube.com/results?search_query={quote_plus(query)}"
                if youtube
                else f"https://www.google.com/search?q={quote_plus(query)}"
            )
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
                found = _extract_visible_results(page, youtube=True)
                if conv and found:
                    echo_context.get_context_store().record(conv, items=found, last_target=found[0])
                return f"YouTube results for {query} are visible in {selected.title()}. Choose a result by number or title."
            if actual.path != "/search":
                return f"{selected.title()} did not reach Google search results (path: {actual.path or '/'}). Check the visible browser for a consent or verification page."
            found = _extract_visible_results(page, youtube=False)
            if conv and found:
                echo_context.get_context_store().record(conv, items=found, last_target=found[0])
            return f"Google search for {query} is open in {selected.title()}."
        if operation == "play":
            if not youtube_host(host) or urlparse(page.url).path != "/results":
                if query in {"first", "first video", "first result", "second", "second video", "second result", "third", "third video", "third result"}:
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
            elif query in ("third", "third video", "third result", "third youtube video", "3rd", "3rd video", "3rd result") and len(candidates) > 2:
                chosen = candidates[2]
            else:
                matches = [item for item in candidates if query.casefold() == item[0].casefold() or query.casefold() in item[0].casefold()]
                if len(matches) != 1:
                    return "Which video should I play? " + " | ".join(title for title, _, _ in candidates[:4])
                chosen = matches[0]
            title, href, item = chosen
            expected_v = parse_qs(urlparse(href).query).get("v", [""])[0]
            item.scroll_into_view_if_needed(timeout=5000)
            item.click(timeout=10000)
            # YouTube uses SPA history.pushState navigation; wait for URL/video ID directly
            # instead of Playwright's default load event (which timed out on Edge).
            page.wait_for_function(
                "expected => location.pathname === '/watch' && (!expected || new URLSearchParams(location.search).get('v') === expected)",
                arg=expected_v,
                timeout=15000,
            )
            if parse_qs(urlparse(page.url).query).get("v") != parse_qs(urlparse(href).query).get("v"):
                return "The actual video differs from the selected result. Please check the browser."
            if conv:
                echo_context.get_context_store().record(conv, last_target={"title": title, "url": page.url})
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
            if action in {"open", "google", "youtube", "search", "tab"}:
                return work(worker, "youtube" if action == "search" and youtube_host(previous_host) else action)
            return "The controlled browser was closed. Open or search YouTube again."

    try:
        return browser_control._w().call(recover, timeout=85)
    except Exception as exc:
        return f"{selected.title()} operation could not be verified ({type(exc).__name__}). Check the visible browser and network."


def observe_window(read_text: bool = False, conv: str = "") -> str:
    """Read only the active visible window, excluding other tabs and password fields."""
    from ultron.server import desktop_control as desktop
    from ultron.server.ultron_safety import looks_secret, redact
    import uiautomation as auto

    with auto.UIAutomationInitializerInThread():
        win = desktop._window("")
        if win is None or not win.NativeWindowHandle:
            return "I cannot find an active desktop window."
        title = redact(win.Name or "Untitled window")
        controls = [entry for entry in desktop._snapshot(win, fresh=True) if not entry.password]
        names = list(dict.fromkeys(
            redact(entry.name) for entry in controls
            if entry.name and not looks_secret(entry.name)
            and entry.type in {"Button", "MenuItem", "Hyperlink", "ComboBox"}
        ))[:35 if title.casefold() == "calculator" else 20]
        if conv:
            echo_context.get_context_store().record(
                conv,
                last_screen=echo_context.ScreenContext(
                    active_app=title.split(" - ")[-1].strip() if " - " in title else title,
                    window_title=title,
                    controls=names,
                    confidence=0.9 if names else 0.5,
                    source="uia",
                ),
            )
        result = f"Active-window observation: {title}."
        if names:
            result += " Visible controls: " + ", ".join(names) + "."
        if value := desktop.calculator_display(win):
            result += " " + value + "."
        if not read_text:
            return result if names else result + " Windows did not expose named visible controls."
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
    import base64
    import ctypes
    import ctypes.wintypes as wintypes
    import io
    import httpx
    import uiautomation as auto
    from PIL import ImageGrab
    from ultron.server import desktop_control as desktop, echo_resources, ultron_brain
    from ultron.server.ultron_safety import redact

    if os.environ.get("ECHO_QUALIFIED_VISION") != "1":
        return "Local image interpretation is disabled. " + observe_window()
    allowed, reason = echo_resources.can_admit("vision")
    if not allowed:
        return f"{reason} " + observe_window()
    if not ultron_brain._LOCAL_INFERENCE_LOCK.acquire(blocking=False):
        return "A local inference is already running. " + observe_window()
    try:
        with echo_resources.vram_slot("vision") as got_slot:
            if not got_slot:
                return "GPU VRAM is currently busy with another model. " + observe_window()
            with echo_resources.track_inference(ultron_brain.LOCAL_MODEL):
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
                        "model": ultron_brain.LOCAL_MODEL,
                        "messages": [{
                            "role": "user",
                            "content": "Describe just this window and its visible controls briefly. Do not reproduce secret or credential data.",
                            "images": [base64.b64encode(encoded.getvalue()).decode()],
                        }],
                        "stream": False,
                        "think": False,
                        "keep_alive": 0,
                        "options": {"num_ctx": 2048, "num_predict": 150},
                    })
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
    with echo_tools.workspace_scope(_WORKSPACE):
        res = echo_tools.execute("write_file", {"filename": filename, "content": source.read_text(encoding="utf-8")})
    if not res.ok:
        return res.output
    dest = Path(res.data["path"])
    _DOCUMENTS[conv] = dest
    return _open_document(dest) + f" Saved at {dest}."


def _wrap_result(tool: str, output: str, ok: bool = True, verified: bool = True, detail: str = "routed_handler", duration_ms: int = 0) -> echo_tools.ToolResult:
    from ultron.server.ultron_safety import redact
    return echo_tools.ToolResult(
        tool=tool,
        ok=ok,
        output=redact(output),
        verified=verified,
        verification_detail=detail,
        llm_calls=0,
        duration_ms=duration_ms,
    )


def _execute_tool_call(conv: str, tool_name: str, args: dict, said: str, run_tool) -> echo_tools.ToolResult:
    from ultron.server import browser_control

    t0 = time.perf_counter()
    # Registered Pydantic typed tools execute directly through echo_tools with Guardian gates.
    if tool_name in {
        "set_mode", "set_mic", "set_dnd", "set_speaking",
        "create_folder", "read_file", "rename_file", "move_file", "find_file",
        "arithmetic", "system_status", "cancel_task", "delete_guard",
        "remember", "set_reminder", "list_reminders", "recall", "observe_window",
    }:
        with echo_tools.workspace_scope(_WORKSPACE):
            return echo_tools.execute(tool_name, args, runner=run_tool, conv=conv, said=said)

    if tool_name in {"open_app", "focus_window"}:
        name = str(args.get("name", ""))
        if name.lower() in {"chrome", "edge"}:
            echo_settings.update(browser=name.lower())
        return echo_tools.execute("open_app", {"name": name}, runner=run_tool, conv=conv, said=said)

    if tool_name == "browser_search":
        site = args.get("site", "search")
        query = str(args.get("query", ""))
        browser = str(args.get("browser", "")).lower()
        if browser in {"chrome", "edge"}:
            echo_settings.update(browser=browser)
        # Preserve direct _browser_job patchability while validating through BrowserSearchArgs.
        try:
            validated = echo_tools.BrowserSearchArgs.model_validate({"browser": browser, "site": site, "query": query})
        except Exception:
            return _wrap_result(tool_name, "Invalid browser search arguments.", ok=False, verified=False, detail="validation_error")
        out = _browser_job(validated.site, validated.query, validated.browser or None)
        ok = (
            "requires Hybrid mode" not in out
            and "is not installed" not in out
            and "could not be verified" not in out
            and "too low" not in out
            and "did not reach" not in out
            and "results are not visible yet" not in out
        )
        return _wrap_result(tool_name, out, ok=ok, verified=ok, detail=f"browser={validated.browser or 'default'},site={validated.site}", duration_ms=int((time.perf_counter() - t0) * 1000))

    if tool_name == "open_url":
        raw_url = str(args.get("url", ""))
        safe_url = echo_tools._validate_public_url(raw_url)
        if safe_url is None:
            return _wrap_result(tool_name, "Please provide a public web address.", ok=False, verified=True, detail="url_rejected")
        browser = str(args.get("browser", "")).lower() or None
        out = _browser_job("open", safe_url, browser)
        ok = "requires Hybrid mode" not in out and "could not be verified" not in out and "too low" not in out
        return _wrap_result(tool_name, out, ok=ok, verified=ok, detail="public_url_validated", duration_ms=int((time.perf_counter() - t0) * 1000))

    if tool_name == "list_tabs":
        return _wrap_result(tool_name, _browser_job("list_tabs"), duration_ms=int((time.perf_counter() - t0) * 1000))
    if tool_name == "switch_tab":
        return _wrap_result(tool_name, _browser_job("switch_tab", str(args.get("target", "next"))), duration_ms=int((time.perf_counter() - t0) * 1000))
    if tool_name == "new_tab":
        browser = str(args.get("browser", "")).lower() or None
        return _wrap_result(tool_name, _browser_job("tab", browser=browser), duration_ms=int((time.perf_counter() - t0) * 1000))
    if tool_name == "list_results":
        return _wrap_result(tool_name, _browser_job("list_results"), duration_ms=int((time.perf_counter() - t0) * 1000))
    if tool_name == "browser_nav":
        return echo_tools.execute("browser_nav", args)
    if tool_name == "first_result":
        return _wrap_result(tool_name, _browser_job("first_result", str(args.get("target", "first"))), duration_ms=int((time.perf_counter() - t0) * 1000))

    if tool_name == "youtube_play":
        target = str(args.get("target", "")).strip().lower()
        if target in {"that", "it", "this one", "that one"}:
            resolved = echo_context.get_context_store().resolve_reference(conv, target)
            if not resolved:
                return _wrap_result(tool_name, "Which video do you mean? Search YouTube or list results first.", ok=False, verified=True, detail="ambiguous_reference")
            target = str(resolved.get("title") or target)
        has_worker = browser_control._worker is not None and browser_control._worker._ctx is not None
        explicit_yt = bool(re.search(r"\bon youtube\b", said, re.I)) or target in {"first video", "second video", "first youtube video", "second youtube video", "first", "second", "1st", "2nd", "first result", "second result"}
        if not has_worker and not explicit_yt:
            return _wrap_result(tool_name, "Search YouTube first, then select a visible result.", ok=False, verified=True, detail="no_active_browser")
        return _wrap_result(tool_name, _browser_job("play", target), duration_ms=int((time.perf_counter() - t0) * 1000))

    if tool_name in {"youtube_pause", "youtube_resume"}:
        op = "pause" if tool_name == "youtube_pause" else "resume"
        has_worker = browser_control._worker is not None and browser_control._worker._ctx is not None
        if has_worker:
            return _wrap_result(tool_name, _browser_job(op), duration_ms=int((time.perf_counter() - t0) * 1000))
        if "youtube" in said.lower() or "the video" in said.lower() or "playback" in said.lower():
            return _wrap_result(tool_name, "I don't have an active selected YouTube video.", ok=False, verified=True, detail="no_active_video")
        return _wrap_result(tool_name, "", ok=False, verified=False, detail="unhandled")

    if tool_name == "get_time":
        return _wrap_result(tool_name, f"It's {datetime.now().strftime('%I:%M %p').lstrip('0')}.", detail="local_clock")
    if tool_name == "get_date":
        return _wrap_result(tool_name, f"Today is {datetime.now().strftime('%A, %d %B %Y')}.", detail="local_clock")
    if tool_name == "capabilities":
        return _wrap_result(
            tool_name,
            "I'm ECHO. I can answer questions locally, open applications, create approved text documents, "
            "browse and control YouTube in Hybrid mode, read visible controls in the active window, set reminders and remember preferences.",
            detail="static_capabilities",
        )
    if tool_name == "model_info":
        config = echo_settings.status()
        answer = f"I'm using {config['local_model']} through Ollama. {config['mode'].title()} mode is active."
        if config["mode"] == "hybrid":
            answer += (
                f" Gemini is available for explicit public requests using {config.get('gemini_model', 'the model selected from the API')}."
                if config["gemini_configured"]
                else " Gemini is not configured."
            )
        return _wrap_result(tool_name, answer, detail="settings_status")
    if tool_name == "ask_gemini":
        return _wrap_result(tool_name, echo_settings.public_reason(str(args.get("prompt", ""))), detail="public_gemini", duration_ms=int((time.perf_counter() - t0) * 1000))
    if tool_name == "recent_tasks":
        from ultron.server import echo_memory
        tasks = echo_memory.get_live_memory().recent_tasks(5)
        if not tasks:
            return _wrap_result(tool_name, "No recent ECHO tasks recorded yet.", detail="empty_history")
        return _wrap_result(tool_name, "Recent tasks: " + " | ".join(f"{t['command']} ({'ok' if t['ok'] else 'blocked/failed'})" for t in tasks), detail=f"count={len(tasks)}")
    if tool_name == "visual_window":
        return _wrap_result(tool_name, visual_window(), detail="opt_in_vision", duration_ms=int((time.perf_counter() - t0) * 1000))
    if tool_name == "click_control":
        target = re.sub(r"^(?:visible control|button)\s+", "", str(args.get("target", "")), flags=re.I)
        if target.lower() in {"search box", "search field"}:
            out = run_tool(conv, "desktop_keys", {"keys": "ctrl+f", "app": ""}, said)
            return _wrap_result(tool_name, str(out), detail="desktop_keys")
        from ultron.server import desktop_control as desktop
        import uiautomation as auto
        with auto.UIAutomationInitializerInThread():
            window = desktop._window("")
            if window is None:
                return _wrap_result(tool_name, "No active window was found.", ok=False, verified=True, detail="no_window")
            elements = desktop._elements(window)
            matches = [idx for idx, item in enumerate(elements, 1) if not item.password and item.name.casefold() == target.casefold()]
            if len(matches) != 1:
                return _wrap_result(tool_name, f"I found {len(matches)} exact matches for {target}. Name one visible control explicitly.", ok=False, verified=True, detail="ambiguous_control")
            desktop._SHOWN[window.NativeWindowHandle] = elements
            out = run_tool(conv, "desktop_click", {"id": matches[0], "app": ""}, said)
            return _wrap_result(tool_name, str(out), detail="desktop_click")
    if tool_name == "write_ai_intro":
        out = _write(
            conv,
            "Artificial intelligence (AI) is a branch of computer science that enables machines to perform tasks normally associated with human intelligence. "
            "AI systems learn from data, recognize patterns, and make decisions to solve problems. Applications range from healthcare and education to automation and personal assistants.",
        )
        return _wrap_result(tool_name, out, detail="notepad_draft")
    if tool_name == "write_draft":
        return _wrap_result(tool_name, _write(conv, str(args.get("content", ""))), detail="notepad_draft")
    if tool_name == "save_draft":
        return _wrap_result(tool_name, _save(conv, str(args.get("filename", ""))), detail="notepad_save")
    return _wrap_result(tool_name, "", ok=False, verified=False, detail="unhandled")


def _handle_single_step(conv: str, step: str, said: str, run_tool) -> echo_tools.ToolResult | None:
    cleaned = step.strip().rstrip(".?!")
    if not cleaned:
        return None
    intent = echo_planner.classify_intent(cleaned)
    decision = _ROUTER.route(cleaned)
    _record_route(decision, intent)

    # Weak Layer-2 matches must never fire inside echo_actions for arbitrary queries.
    # Only Layer 1 deterministic rules execute directly in the live action path.
    if decision.layer != "layer1" or decision.tool_call is None:
        return None

    # Enforce approval gate even for single-step commands (defense in depth).
    tc = decision.tool_call
    if tc.name == "delete_guard":
        return _execute_tool_call(conv, tc.name, tc.args, said or cleaned, run_tool)
    if tc.name not in {"browser_search", "open_url", "ask_gemini", "remember", "set_reminder", "cancel_task", "write_draft", "write_ai_intro", "find_file", "read_file"}:
        if reason := echo_planner.requires_approval(cleaned):
            return _wrap_result(tc.name, f"{reason} No changes were made.", ok=False, verified=True, detail="approval_required")

    result = _execute_tool_call(conv, tc.name, tc.args, said or cleaned, run_tool)
    if result.verification_detail == "unhandled":
        return None
    return result


def execute_routed(conv: str, text: str, said: str, run_tool) -> echo_tools.ToolResult | None:
    """Route and execute via IntentRouter -> echo_planner -> Guardian -> echo_tools -> ToolResult."""
    cleaned = text.strip().rstrip(".?!")
    if not cleaned:
        return None
    intent = echo_planner.classify_intent(cleaned)
    tok = _ACTIVE_CONV.set(conv)
    try:
        steps = echo_planner.split_steps(cleaned)
        if len(steps) > 1:
            first_dec = _ROUTER.route(steps[0])
            if first_dec.layer == "layer1" or echo_planner.requires_approval(cleaned):
                last_res: dict[str, echo_tools.ToolResult] = {}

                def _step_cb(c: str, s: str, orig: str, rt):
                    res = _handle_single_step(c, s, s, rt)
                    if res is not None:
                        last_res[s] = res
                        if not res.ok:
                            st = "approval_required" if res.verification_detail == "approval_required" else "failed"
                            return {"status": st, "detail": res.output}
                        return res.output
                    return None

                report = echo_planner.execute_plan(conv, steps, said or cleaned, run_tool, _step_cb, intent=intent)
                ok = report["status"] == "completed"
                verified = all(r["status"] == "ok" for r in report["results"]) if report["results"] else False
                _log_live_task(cleaned, ok, verified, report["summary"])
                return echo_tools.ToolResult(
                    tool="planner",
                    ok=ok,
                    output=report["summary"],
                    verified=verified,
                    verification_detail=f"status={report['status']},steps={report['completed_steps']}/{report['total_steps']}",
                    llm_calls=0,
                    duration_ms=int(report["duration_ms"]),
                    data=report,
                )

        single_decision = _ROUTER.route(cleaned)
        _record_route(single_decision, intent)
        if single_decision.layer != "layer1" or single_decision.tool_call is None:
            if intent == "EXECUTE" and (reason := echo_planner.requires_approval(cleaned)):
                res = _wrap_result("guardian_gate", f"{reason} No changes were made.", ok=False, verified=True, detail="approval_required")
                _log_live_task(cleaned, False, True, res.output)
                return res
            return None

        # Cancel and destructive delete_guard invoke their typed tools directly so their
        # exact structured messages / cancel signals are never masked.
        if single_decision.tool_call.name in {"cancel_task", "delete_guard"}:
            res = _execute_tool_call(conv, single_decision.tool_call.name, single_decision.tool_call.args, said or cleaned, run_tool)
            _log_live_task(cleaned, res.ok, res.verified, res.output)
            return res

        holder: dict[str, echo_tools.ToolResult] = {}

        def _single_cb(c: str, s: str, orig: str, rt):
            res = _handle_single_step(c, s, orig, rt)
            if res is not None:
                holder["result"] = res
                if not res.ok:
                    st = "approval_required" if res.verification_detail == "approval_required" else "failed"
                    return {"status": st, "detail": res.output}
                return res.output
            return None

        report = echo_planner.execute_plan(conv, [cleaned], said or cleaned, run_tool, _single_cb, intent=intent)
        if report["status"] == "approval_required":
            detail = report["results"][0]["detail"] if report["results"] else "Approval required."
            res = _wrap_result("guardian_gate", f"{detail} No changes were made.", ok=False, verified=True, detail="approval_required")
            _log_live_task(cleaned, False, True, res.output)
            return res
        if "result" in holder:
            res = holder["result"]
            _log_live_task(cleaned, res.ok, res.verified, res.output)
            return res
        if report["status"] == "failed":
            detail = report["results"][0]["detail"] if report["results"] else "Step failed."
            res = _wrap_result(single_decision.tool_call.name, detail, ok=False, verified=False, detail="step_exception")
            _log_live_task(cleaned, False, False, res.output)
            return res
        return None
    finally:
        _ACTIVE_CONV.reset(tok)


def _log_live_task(command: str, ok: bool, verified: bool, summary: str) -> None:
    if os.environ.get("ECHO_LITE") != "1":
        return
    try:
        from ultron.server import echo_memory
        echo_memory.get_live_memory().log_task(command, ok, verified, summary)
    except Exception:
        pass


def handle(conv: str, text: str, said: str, run_tool) -> str | None:
    """Handle explicit, bounded commands before asking the local model to plan."""
    result = execute_routed(conv, text, said, run_tool)
    return result.output if result is not None else None
