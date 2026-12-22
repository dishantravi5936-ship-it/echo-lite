# Intelligence and tools

OpenUltron's native `ultron_brain.py` routes simple actions through its deterministic command patterns. Its existing model loop dispatches structured tool calls to the original registered PC, browser, reminder, file and desktop automation modules. Pilot uses the upstream accessibility tree and command parser.

The previous unconfigured fallback was `qwen3.5:2b`, which was absent. The launcher now uses the installed `qwen3.5:4b` through Ollama on loopback. Native Ollama chat now carries tool-call history for direct local operation and uses bounded context, token count and short idle residency. No inference engine was installed or model downloaded. The generic framework server is explicitly pinned to the same Ollama model to avoid a second default model.

Existing confirmation gates and owner lock remain part of the original tool execution path. A local model's advertised support for vision/tools does not establish successful multi-step actions. Those outcomes are tracked in the acceptance results. Direct Gemini, private context filtering, an explicit hybrid mode, and natural cloud speech require further qualification after the original app is dependable.

## Release update

The prior local brain is retained. Explicit commands now select native installed programs, use the existing visible Playwright browser worker with the selected installed Chrome/Edge and isolated profile, identify actual YouTube results and verify video state. The active-window UIA path isolates one visible document range, and local browser and desktop actions continue through the native tool mechanisms. Public Gemini questions in Hybrid mode are single-turn, with model discovery from the API and local Qwen fallback. Private tools, screen content and conversation memory never enter that provider request.

The installed Qwen image capability was verified on a synthetic red square and then an actual Calculator active-window capture. Explicit `Describe my active window visually` uses only the local vision model and RAM guard. Ordinary screen questions remain fast UIA queries.
