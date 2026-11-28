"use client";

import { useEffect, useRef, useState } from "react";
import {
  AudioLines, ChevronDown, CircleHelp, FileText, Globe2, Headphones, Landmark, LockKeyhole, Menu,
  MessageCircle, Mic, Phone, RotateCcw, ScanLine, Send, ShieldCheck, Square, Volume2, X,
} from "lucide-react";
import { copy, demo, locale } from "./copy";
import { api, json } from "./client";
import { Complaint, DocumentReader, Emergency, Schemes, Sources } from "./tools";

const actions = [
  { id: "schemes", Icon: Landmark, color: "blue", note: "schemeDesc" },
  { id: "complaint", Icon: FileText, color: "peach", note: "complaintDesc" },
  { id: "document", Icon: ScanLine, color: "purple", note: "docDesc" },
  { id: "emergency", Icon: Phone, color: "rose", note: "emergencyDesc" },
];
const wave = [9, 18, 12, 28, 38, 21, 12, 27, 16, 9];
const voiceNavigation = [
  ["schemes", /^(?:open welfare schemes|open schemes|योजनाएँ खोलें|పథకాలు తెరవండి)[.!।]?$/i],
  ["document", /^(?:read a document|open document reader|दस्तावेज़ पढ़ें|పత్రాన్ని చదవండి)[.!।]?$/i],
  ["emergency", /^(?:open emergency help|आपातकालीन मदद खोलें|అత్యవసర సహాయం తెరవండి)[.!।]?$/i],
  ["complaint", /^(?:open complaint form|शिकायत फ़ॉर्म खोलें|ఫిర్యాదు ఫారం తెరవండి)[.!।]?$/i],
];

function Brand() {
  return <span className="brand"><span className="brand-icon"><AudioLines size={25} strokeWidth={2.5} /></span>
    <span>HaqVoice <b>AI</b><small>WORKER SUPPORT</small></span>
  </span>;
}

function Wave({ right = false }) {
  return <div className={`wave ${right ? "right-wave" : ""}`} aria-hidden="true">
    {(right ? [...wave].reverse() : wave).map((n, i) => <i key={i} style={{ "--height": n + "px", "--delay": i * -0.11 + "s" }} />)}
  </div>;
}

export default function Home() {
  const [tab, setTab] = useState("assistant");
  const [mode, setMode] = useState("auto");
  const [detected, setDetected] = useState("en");
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [activity, setActivity] = useState("idle");
  const [error, setError] = useState("");
  const [playing, setPlaying] = useState(false);
  const [voiceReplies, setVoiceReplies] = useState(true);
  const [config, setConfig] = useState({});
  const [consent, setConsent] = useState(false);
  const [privacyBusy, setPrivacyBusy] = useState(false);
  const [privacyError, setPrivacyError] = useState("");
  const [seed, setSeed] = useState(null);
  const [mobileNav, setMobileNav] = useState(false);
  const lang = mode === "auto" ? detected : mode;
  const t = copy(lang);
  const session = useRef(null);
  const connection = useRef(null);
  const recorder = useRef(null);
  const audio = useRef(null);
  const generation = useRef(0);
  const feed = useRef(null);
  const privacy = useRef(null);
  const changed = useRef(false);

  useEffect(() => {
    session.current ||= crypto.randomUUID();
    api("/api/config").then(async (value) => {
      setConfig(value);
      const id = localStorage.getItem("haqvoice-saved");
      if (id && value.save && !changed.current) {
        const saved = await api(`/api/conversations/${id}`);
        if (changed.current) return;
        session.current = id;
        setConsent(true);
        setMessages(saved);
        const last = saved.findLast((message) => message.language);
        if (last) setDetected(last.language);
      }
    }).catch(() => {});
    return () => {
      window.speechSynthesis?.cancel();
      connection.current?.close();
      recorder.current?.abort?.();
      recorder.current?.stream?.getTracks().forEach((track) => track.stop());
    };
  }, []);

  useEffect(() => { document.documentElement.lang = lang; }, [lang]);
  useEffect(() => {
    if (feed.current && messages.length > 0) feed.current.scrollTop = feed.current.scrollHeight;
  }, [messages, tab]);

  function stop() {
    generation.current += 1;
    window.speechSynthesis?.cancel();
    if (audio.current) {
      audio.current.player.pause();
      URL.revokeObjectURL(audio.current.url);
      audio.current = null;
    }
    setPlaying(false);
  }

  async function speak(text, code = lang) {
    stop();
    setError("");
    const id = generation.current;
    if (config.cloudVoice) {
      try {
        const response = await fetch("/api/speak", json({ text: text.slice(0, 3200) }));
        if (!response.ok) throw new Error();
        const data = await response.blob();
        if (generation.current !== id) return;
        const url = URL.createObjectURL(data);
        const player = new Audio(url);
        audio.current = { player, url };
        player.onended = () => { if (generation.current === id) stop(); };
        setPlaying(true);
        await player.play();
        return;
      } catch {
        if (audio.current && generation.current === id) stop();
        else if (generation.current !== id) return;
      }
    }
    const synth = window.speechSynthesis;
    const voice = synth?.getVoices().find((voice) => voice.lang.toLowerCase().startsWith(code));
    if (!voice) { setError(copy(code).noVoice); return; }
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = locale[code] || locale.en;
    utterance.voice = voice;
    utterance.rate = 0.92;
    utterance.onend = () => setPlaying(false);
    utterance.onerror = (event) => {
      if (["interrupted", "canceled"].includes(event.error)) return;
      setPlaying(false);
      setError(copy(code).noVoice);
    };
    setPlaying(true);
    synth.speak(utterance);
  }

  function request(body) {
    const url = process.env.NEXT_PUBLIC_HAQVOICE_WS ||
      (["localhost", "127.0.0.1"].includes(location.hostname) ? `ws://${location.hostname}:8000/ws/chat` : "");
    if (!url || !window.WebSocket) return api("/api/chat", json(body));
    return new Promise((resolve, reject) => {
      const socket = new WebSocket(url);
      connection.current = socket;
      let sent = false;
      let finished = false;
      const finish = (result, failure) => {
        if (finished) return;
        finished = true;
        clearTimeout(timeout);
        socket.close();
        if (failure && !sent) api("/api/chat", json(body)).then(resolve, reject);
        else if (failure || result?.error) reject(new Error(result?.error || ""));
        else resolve(result);
      };
      const timeout = setTimeout(() => finish(null, true), 12000);
      socket.onopen = () => { socket.send(JSON.stringify(body)); sent = true; };
      socket.onerror = () => finish(null, true);
      socket.onclose = () => finish(null, true);
      socket.onmessage = (event) => {
        try { finish(JSON.parse(event.data), false); } catch { finish(null, true); }
      };
    });
  }

  async function send(value, options = {}) {
    const message = value.trim().slice(0, 2000);
    if (!message || busy) return;
    const shortcut = options.voice && voiceNavigation.find(([, pattern]) => pattern.test(message));
    if (shortcut) {
      const [next] = shortcut;
      go(next);
      if (voiceReplies) speak(`${t[next]}. ${t[actions.find((item) => item.id === next).note]}`);
      return;
    }
    stop();
    setError("");
    setBusy(true);
    setInput("");
    changed.current = true;
    setTab("assistant");
    setMessages((old) => [...old, { role: "user", text: message }]);
    try {
      const result = await request({ session: session.current, message, language: options.demo ? "auto" : mode, consent });
      setMessages((old) => [...old, { role: "assistant", ...result }]);
      setDetected(result.language);
      if (options.demo) setMode("auto");
      if (voiceReplies && options.voice) speak(result.text, result.language);
    } catch (e) {
      setError(e.message || t.error);
      setInput(message);
      setMessages((old) => old.slice(0, -1));
    } finally { setBusy(false); }
  }

  async function microphone() {
    if (activity === "listening") { recorder.current?.stop(); return; }
    if (activity !== "idle" || busy) return;
    stop();
    setError("");
    setTab("assistant");
    if (config.cloudVoice && navigator.mediaDevices && window.MediaRecorder) {
      setActivity("processing");
      let stream;
      try {
        stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        const rec = new MediaRecorder(stream);
        recorder.current = rec;
        const chunks = [];
        const maxTime = setTimeout(() => { if (rec.state === "recording") rec.stop(); }, 25000);
        rec.ondataavailable = (event) => { if (event.data.size) chunks.push(event.data); };
        rec.onstop = async () => {
          clearTimeout(maxTime);
          stream.getTracks().forEach((track) => track.stop());
          setActivity("processing");
          try {
            const type = rec.mimeType.split(";")[0];
            const extension = type.includes("mp4") ? "mp4" : type.includes("ogg") ? "ogg" : "webm";
            const data = new FormData();
            data.append("file", new Blob(chunks, { type }), `speech.${extension}`);
            const result = await api(`/api/transcribe?lang=${mode}`, { method: "POST", body: data });
            if (result.text) send(result.text, { voice: true });
            else setError(t.noSpeech);
          } catch (e) { setError(e.message || t.micError); }
          finally { setActivity("idle"); }
        };
        rec.start();
        setActivity("listening");
      } catch {
        stream?.getTracks().forEach((track) => track.stop());
        setError(t.micError);
        setActivity("idle");
      }
      return;
    }
    const BrowserRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!BrowserRecognition) { setError(t.micError); return; }
    const rec = new BrowserRecognition();
    recorder.current = rec;
    rec.lang = locale[lang];
    rec.onstart = () => setActivity("listening");
    rec.onend = () => setActivity("idle");
    rec.onerror = (event) => setError(event.error === "no-speech" ? t.noSpeech : t.micError);
    rec.onresult = (event) => send(event.results[0][0].transcript, { voice: true });
    try { setActivity("processing"); rec.start(); }
    catch { setActivity("idle"); setError(t.micError); }
  }

  function go(next, reply) {
    setMobileNav(false);
    if (next !== "assistant") stop();
    if (next === "complaint" && reply) {
      const details = messages.filter((m) => m.role === "user" && !/^(draft|generate|write|make) (a )?complaint/i.test(m.text)).map((m) => m.text).join("\n").slice(0, 3000);
      setSeed({ details, wage: reply.kind === "wages" || messages.some((m) => m.kind === "wages"), language: reply.language });
    } else if (next === "complaint") setSeed(null);
    setTab(next);
    window.scrollTo({ top: 0, behavior: "instant" });
  }

  async function clear() {
    if (busy || activity !== "idle") return;
    stop();
    try {
      if (session.current) await api(`/api/conversations/${session.current}`, { method: "DELETE" });
    } catch (e) {
      if (consent) { setError(e.message || t.error); return; }
    }
    changed.current = true;
    localStorage.removeItem("haqvoice-saved");
    session.current = crypto.randomUUID();
    setMessages([]);
    setInput("");
    setError("");
    setConsent(false);
    setSeed(null);
    setTab("assistant");
    privacy.current?.close();
  }

  async function toggleConsent(checked) {
    setPrivacyBusy(true);
    setPrivacyError("");
    try {
      await api("/api/consent", json({ session: session.current, enabled: checked }));
      if (checked) localStorage.setItem("haqvoice-saved", session.current);
      else localStorage.removeItem("haqvoice-saved");
      setConsent(checked);
    } catch (e) { setPrivacyError(e.message || t.error); }
    finally { setPrivacyBusy(false); }
  }

  return <div className="app-shell">
    {mobileNav && <button className="mobile-scrim" onClick={() => setMobileNav(false)} aria-label={t.close} />}
    <aside className={`sidebar ${mobileNav ? "open" : ""}`}>
      <button className="brand-button" onClick={() => go("assistant")} aria-label="HaqVoice AI"><Brand /></button>
      <nav aria-label={t.nav}>
        <div className="nav-caption">{t.nav}</div>
        {[{ id: "assistant", Icon: Headphones }, ...actions].map(({ id, Icon }) =>
          <button key={id} className={`nav-item ${tab === id ? "selected" : ""} ${id === "emergency" ? "nav-emergency" : ""}`} onClick={() => go(id)} aria-current={tab === id ? "page" : undefined}>
            <Icon size={19} />{t[id]}
          </button>)}
      </nav>
      <div className="sidebar-bottom">
        <button className="privacy-link" onClick={() => privacy.current.showModal()}><LockKeyhole size={17} /> {t.privacy}</button>
      </div>
    </aside>

    <header className="topbar">
      <div className="top-left">
        <button className="icon-button menu-toggle" onClick={() => setMobileNav((v) => !v)} aria-label={t.nav} aria-expanded={mobileNav}><Menu size={23} /></button>
        <span>{t[tab]}</span>
      </div>
      <div className="top-actions">
        <label className="language"><Globe2 size={17} /><select value={mode} onChange={(event) => { stop(); setError(""); setMode(event.target.value); }} aria-label={t.language}>
          <option value="auto">{t.auto}</option><option value="te">తెలుగు</option><option value="hi">हिन्दी</option><option value="en">English</option>
        </select><ChevronDown size={15} /></label>
        <button className="icon-button top-help" onClick={() => privacy.current.showModal()} aria-label={t.privacy}><CircleHelp size={21} /></button>
      </div>
    </header>

    <main className="main">
      {tab === "assistant" ? <>
        <section className="hero" aria-labelledby="hero-heading">
          <div className="hero-copy">
            <div className="hero-label"><span />{t.label}</div>
            <h1 id="hero-heading">{t.heading}<br /><em>{t.highlight}</em></h1>
            <p>{t.intro}</p>
          </div>
          <div className={`voice-visual ${activity === "listening" ? "recording" : ""}`}>
            <div className="orbit orbit-outer" /><div className="orbit orbit-middle" /><div className="orbit orbit-inner" />
            <div className="voice-glyph"><Wave />
              <button className="mic" onClick={microphone} disabled={busy || activity === "processing"} aria-label={activity === "listening" ? t.listen : t.tap} aria-pressed={activity === "listening"}>
                {activity === "listening" ? <Square size={30} fill="currentColor" /> : <Mic size={40} strokeWidth={2.2} />}
              </button><Wave right />
            </div>
            <strong role="status">{activity === "listening" ? t.listen : activity === "processing" ? t.processing : t.tap}</strong>
            <small>{t.supported}</small>
          </div>
        </section>

        <section className="quick" aria-labelledby="quick-heading">
          <h2 id="quick-heading">{t.tools}</h2>
          <div className="quick-grid">{actions.map(({ id, Icon, color, note }) =>
            <button key={id} className="quick-card" onClick={() => go(id)}>
              <span className={`icon-box ${color}`}><Icon size={21} strokeWidth={1.9} /></span>
              <strong>{t[id]}</strong><span className="quick-desc">{t[note]}</span>
            </button>)}</div>
        </section>

        <section className="conversation" aria-labelledby="conversation-heading">
          <div className="conversation-head"><div><MessageCircle size={19} /><h2 id="conversation-heading">{t.transcript}</h2></div>
            <div className="conversation-controls">{playing && <button className="icon-button" title={t.stopSpeech} onClick={stop}><Square size={15} /></button>}
              <button className="new-chat" disabled={!messages.length || busy || activity !== "idle"} onClick={clear}><RotateCcw size={15} />{t.clear}</button></div></div>
          <div className="feed" ref={feed} role="log" aria-live="polite" aria-relevant="additions text">
            <div className="message assistant"><span className="avatar"><AudioLines size={16} /></span><div className="speech">{t.greeting}</div></div>
            {messages.map((message, i) => <div className={`message ${message.role}`} key={i} lang={message.language}>
              {message.role === "assistant" && <span className="avatar"><AudioLines size={16} /></span>}
              <div className="speech">
                <div className="message-text">{message.text}</div>
                {message.role === "assistant" && <><Sources sources={message.sources} t={t} />
                  <div className="message-actions">
                    <button className="secondary" onClick={() => speak(message.text, message.language)}><Volume2 size={16} />{t.speak}</button>
                    {["wages", "complaint"].includes(message.kind) && <button className="secondary" onClick={() => go("complaint", message)}><FileText size={16} />{t.complaint}</button>}
                    {message.kind === "scheme" && <button className="secondary" onClick={() => go("schemes")}><Landmark size={16} />{t.schemes}</button>}
                    {message.kind === "emergency" && <a className="primary danger" href="tel:112"><Phone size={16} />{t.call} 112</a>}
                  </div>
                </>}
              </div>
            </div>)}
            {busy && <p className="pending" role="status">{t.processing}</p>}
          </div>
          {!messages.length && <div className="prompts">
            <button disabled={busy || activity !== "idle"} onClick={() => send(t.promptWages)}>{t.promptWages}</button>
            <button disabled={busy || activity !== "idle"} onClick={() => send(t.promptScheme)}>{t.promptScheme}</button>
            <button disabled={busy || activity !== "idle"} onClick={() => send(demo, { demo: true })}><AudioLines size={15} />{t.example}</button>
          </div>}
          {error && <p className="chat-error error" role="alert">{error}</p>}
          <form className="composer" onSubmit={(e) => { e.preventDefault(); send(input); }}>
            <button className="icon-button inline-mic" type="button" aria-label={t.microphone} onClick={microphone} disabled={busy || activity === "processing"}>{activity === "listening" ? <Square size={18} /> : <Mic size={19} />}</button>
            <input value={input} onChange={(e) => setInput(e.target.value)} maxLength={2000} placeholder={t.placeholder} aria-label={t.placeholder} />
            <button type="submit" className="send" disabled={!input.trim() || busy || activity !== "idle"} aria-label={t.send}><Send size={18} /></button>
          </form>
        </section>
      </> : <>
        <div className="feature-heading"><h1>{t[tab]}</h1></div>
        {tab === "schemes" && <Schemes lang={lang} t={t} />}
        {tab === "complaint" && <Complaint lang={lang} t={t} seed={seed} speak={speak} />}
        {tab === "document" && <DocumentReader lang={lang} t={t} config={config} speak={speak} />}
        {tab === "emergency" && <Emergency t={t} />}
        {playing && <button className="secondary stop-floating" onClick={stop}><Square size={16} />{t.stopSpeech}</button>}
        {error && <p className="error" role="alert">{error}</p>}
      </>}
      <footer className="footer"><ShieldCheck size={15} />{t.legal}</footer>
    </main>
    <dialog ref={privacy} className="privacy-dialog">
      <div className="dialog-head"><h2>{t.privacy}</h2><button className="icon-button" aria-label={t.close} onClick={() => privacy.current.close()}><X size={22} /></button></div>
      <p>{t.privacyText}</p>
      <label className="checkbox"><input type="checkbox" checked={voiceReplies} onChange={(e) => setVoiceReplies(e.target.checked)} />{t.voiceReplies}</label>
      <label className="checkbox"><input type="checkbox" checked={consent} disabled={!config.save || busy || privacyBusy} onChange={(e) => toggleConsent(e.target.checked)} />{t.save}</label>
      {!config.save && <small>{t.unsaved}</small>}
      {privacyError && <p className="error" role="alert">{privacyError}</p>}
      <button className="secondary dialog-delete" onClick={clear} disabled={busy || privacyBusy || activity !== "idle"}>{t.delete}</button>
    </dialog>
  </div>;
}
