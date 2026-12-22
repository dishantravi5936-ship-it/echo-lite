# Voice pipeline

OpenUltron's desktop `Ears` class uses a tiny English Whisper model to detect the original Ultron wake phrase, then the cached base.en model for the utterance. Its VAD collects speech until silence or the existing maximum utterance duration. `Brain.ask` streams the local assistant API. `Mouth` queues sentences and uses the existing Windows SAPI offline speech fallback through COM; interruption uses the existing generation counter and playback stop.

The HUD uses the existing microphone recorder, local faster-whisper endpoint and speech playback. Its local configuration disables the cloud browser recognizer and selects Windows local voices. The physical microphone appeared in the upstream desktop self-check. The initial wake test recognized speech but misheard the phrase; see the acceptance results for the real observed behavior.

No voice model or weights were copied from the original ECHO project. Existing cached Whisper files are reused. Voice ID enrollment, audible verification of both interfaces and full interruption testing are required before declaring the complete voice experience qualified. ElevenLabs remains an optional later phase.

## Release update

The owner physically confirmed Hey ECHO wake activation. The existing Ultron alias remains a fallback. ECHO's desktop wake model is still tiny.en; the subsequent utterance and HUD push-to-talk share the real CPU/int8 base.en service to avoid duplicate resident transcription models. Audio is transferred as an in-memory WAV over loopback. Ordinary speech is local SAPI; the old ElevenLabs adapter can speak an explicitly approved public Gemini reply when configured, with SAPI fallback. A fixed stock-voice preview is available. The six onboarding pages and enrollment prompts use ECHO. Final cloud audibility and interruption still require owner verification.
