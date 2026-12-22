import { useEffect, useRef, useState } from 'react';
import { Check, Mic, Square } from 'lucide-react';
import { authHeaders } from '../lib/api';

/** The tour and Settings share the optional voice enrollment step. */
export const VOICE = 4;
const MAX_MS = 10000;

type Clip = { blob: Blob; secs: number };
type Voice = { lines: string[]; enrolled: boolean };

const SKILLS: Array<[string, string, string]> = [
  ['Questions', 'Ask a question on this PC.', 'Hey ECHO, what time is it?'],
  ['Apps', 'Open an installed app.', 'Hey ECHO, open Notepad.'],
  ['Screen', 'Ask about the active window.', 'Hey ECHO, what is on my screen?'],
  ['Reminders', 'Set a reminder on this PC.', 'Hey ECHO, remind me in ten minutes to stretch.'],
  ['Memory', 'Save a preference.', 'Hey ECHO, remember that I prefer short answers.'],
  ['Browser', 'Switch to Hybrid mode for websites.', 'Hey ECHO, open YouTube in Chrome.'],
];

export function UltronTour({ start, onClose }: { start: number; onClose: () => void }) {
  const [step, setStep] = useState(start);
  const [voice, setVoice] = useState<Voice | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    fetch('/v1/ultron/voice', { headers: authHeaders(), signal: controller.signal })
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => setVoice(d ?? { lines: [], enrolled: false }))
      .catch(() => {
        if (!controller.signal.aborted) setVoice({ lines: [], enrolled: false });
      });
    return () => controller.abort();
  }, []);
  const steps = ['Welcome', 'Talking', 'What I can do', 'Your screen', 'Your voice', 'Ready'];
  const last = step === steps.length - 1;
  return (
    <div className="jv-scrim jv-tour-scrim">
      <section className="jv-panel jv-tour" role="dialog" aria-modal="true" aria-label={`Setup: ${steps[step]}`}>
        <div className="jv-tour-dots" aria-hidden>
          {steps.map((s, i) => <span key={s} className={i === step ? 'on' : i < step ? 'done' : ''} />)}
        </div>
        <small className="jv-tour-count" aria-live="polite">Step {step + 1} of {steps.length} · {steps[step]}</small>
        <div className="jv-tour-body" key={step}>
          {step === 0 && (
            <>
              <h2>Welcome to ECHO</h2>
              <p>Ask questions, open apps, write documents and set reminders on this PC.</p>
              <p>Voice setup is optional. Choose <b>Skip setup</b> to start now. You can replay this tour in <b>Settings</b>.</p>
            </>
          )}
          {step === 1 && (
            <>
              <h2>Talk to ECHO</h2>
              <ul>
                <li>Say <b>“Hey ECHO”</b>, pause briefly, then ask your question.</li>
                <li>In the main window, press <kbd>Space</kbd> or click the orb to start or stop listening.</li>
                <li>Turn on <b>Hands-free</b> to start listening automatically when the window opens.</li>
                <li>Use the square <b>Stop speech</b> button to interrupt a reply.</li>
                <li>You can also type a message at the bottom of the window.</li>
              </ul>
            </>
          )}
          {step === 2 && (
            <>
              <h2>Try these commands</h2>
              <dl className="jv-skills">
                {SKILLS.map(([name, what, ex]) => (
                  <div key={name}>
                    <dt>{name}</dt>
                    <dd>{what}<small>{ex}</small></dd>
                  </div>
                ))}
              </dl>
            </>
          )}
          {step === 3 && (
            <>
              <h2>Find your way around</h2>
              <ul>
                <li><b>Transcript</b> shows your messages and ECHO’s replies.</li>
                <li>On wider screens, <b>System</b> shows memory and processor use. Click a card title to collapse it.</li>
                <li><b>Screen</b> reads the active window. The webcam has a separate control.</li>
                <li>Open <b>Settings</b> in the top right to change modes, choose a browser or manage your voice profile.</li>
              </ul>
            </>
          )}
          {step === VOICE && (
            <>
              <h2>Voice profile (optional)</h2>
              <p>Choose <b>Next</b> to continue without recording. To set this up later, open <b>Settings</b> and choose <b>Record my voice</b>.</p>
              {voice?.lines.length ? (
                <VoiceSetup voice={voice} setVoice={setVoice} />
              ) : (
                <p role="status">{voice ? 'Voice setup is unavailable right now. You can still finish the tour.' : 'Loading voice setup…'}</p>
              )}
            </>
          )}
          {last && (
            <>
              <h2>ECHO is ready</h2>
              <p>Choose <b>Finish</b> to open the main window.</p>
              <p>Try saying <b>“Hey ECHO, what time is it?”</b> or type <b>“Open Notepad”</b>.</p>
              <p>To see these steps again, open <b>Settings</b> and choose <b>Replay the setup tour</b>.</p>
            </>
          )}
        </div>
        <footer className="jv-tour-foot">
          {!last && <button className="jv-reset" onClick={onClose}>Skip setup</button>}
          <span />
          {step > 0 && <button className="jv-reset" onClick={() => setStep(step - 1)}>Back</button>}
          <button className="jv-reset jv-go" onClick={last ? onClose : () => setStep(step + 1)} autoFocus>
            {last ? 'Finish' : 'Next'}
          </button>
        </footer>
      </section>
    </div>
  );
}

function VoiceSetup({ voice, setVoice }: { voice: Voice; setVoice: (v: Voice) => void }) {
  const { lines, enrolled } = voice;
  const setEnrolled = (e: boolean) => setVoice({ lines, enrolled: e });
  const [clips, setClips] = useState<(Clip | null)[]>([null, null, null]);
  const [rec, setRec] = useState<number | null>(null); // line being recorded
  const [secs, setSecs] = useState(0);
  const [status, setStatus] = useState('');
  const recRef = useRef<{ r: MediaRecorder; stream: MediaStream; t0: number; timer: number } | null>(null);

  const active = useRef(false);
  useEffect(() => {
    active.current = true;
    return () => {
      active.current = false;
      const session = recRef.current;
      if (session) {
        clearInterval(session.timer);
        session.r.onstop = null;
        session.stream.getTracks().forEach((track) => track.stop());
      }
    };
  }, []);

  const stop = () => recRef.current?.r.state === 'recording' && recRef.current.r.stop();

  const record = async (i: number) => {
    if (rec !== null) return stop();
    setStatus('');
    let mic: MediaStream | undefined;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
      // The user may have continued the tour while the permission prompt was open.
      if (!active.current || recRef.current) {
        stream.getTracks().forEach((track) => track.stop());
        return;
      }
      mic = stream;
      const r = new MediaRecorder(stream);
      const parts: Blob[] = [];
      r.ondataavailable = (e) => e.data.size && parts.push(e.data);
      const t0 = performance.now();
      r.onstop = () => {
        clearInterval(recRef.current?.timer);
        stream.getTracks().forEach((t) => t.stop());
        const s = (performance.now() - t0) / 1000;
        recRef.current = null;
        setRec(null);
        if (s < 1.5) return setStatus('That was too short. Press record, read the whole sentence, then stop.');
        setClips((c) => c.map((x, j) => (j === i ? { blob: new Blob(parts, { type: r.mimeType }), secs: s } : x)));
      };
      r.start();
      const timer = window.setInterval(() => {
        const ms = performance.now() - t0;
        setSecs(ms / 1000);
        if (ms > MAX_MS) r.stop();
      }, 100);
      recRef.current = { r, stream, t0, timer };
      setSecs(0);
      setRec(i);
    } catch (e) {
      mic?.getTracks().forEach((track) => track.stop());
      setStatus(`Microphone unavailable: ${(e as Error).message}`);
    }
  };

  const save = async () => {
    const form = new FormData();
    clips.forEach((c, i) => c && form.append(`clip${i}`, c.blob, `clip${i}.webm`));
    setStatus('Learning your voice…');
    try {
      const r = await fetch('/v1/ultron/voice', { method: 'POST', headers: authHeaders(), body: form });
      const d = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(d.detail || `error ${r.status}`);
      setEnrolled(true);
      setClips([null, null, null]);
      setStatus('Voice profile saved. Choose Next to continue.');
    } catch (e) {
      setStatus(`Couldn't save it: ${(e as Error).message}`);
    }
  };

  const forget = async () => {
    await fetch('/v1/ultron/voice', { method: 'DELETE', headers: authHeaders() }).catch(() => undefined);
    setEnrolled(false);
    setStatus('Forgotten. I answer any voice until you record again.');
  };

  const next = clips.findIndex((c) => !c);
  return (
    <>
      <p>{enrolled ? 'Saving new recordings replaces your existing profile.' : 'A voice profile helps ECHO distinguish your voice from others.'} To set one up, record each sentence, then choose <b>Save as my voice</b>.</p>
      <ol className="jv-voice">
        {lines.map((line, i) => (
          <li key={i} className={rec === i ? 'rec' : clips[i] ? 'ok' : i === next ? 'next' : ''}>
            <span className="jv-voice-line">“{line}”</span>
            <button
              className="jv-icon"
              onClick={() => void record(i)}
              disabled={rec !== null && rec !== i}
              aria-label={rec === i ? 'Stop recording' : clips[i] ? 'Record again' : 'Record'}
            >
              {rec === i ? <Square size={16} /> : clips[i] ? <Check size={16} /> : <Mic size={16} />}
            </button>
            {rec === i && <small className="jv-voice-rec">● Recording {secs.toFixed(1)} s · click to stop</small>}
          </li>
        ))}
      </ol>
      <div className="jv-voice-actions">
        <button className="jv-reset jv-go" onClick={() => void save()} disabled={next !== -1 || rec !== null}>
          Save as my voice
        </button>
        {enrolled && <button className="jv-reset" onClick={() => void forget()}>Reset my voice</button>}
      </div>
      <p className="jv-voice-status" role="status">{status}</p>
    </>
  );
}
