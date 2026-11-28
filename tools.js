"use client";

import { useEffect, useState } from "react";
import { AlertTriangle, Check, Download, ExternalLink, FileText, Landmark, Phone, Search, UploadCloud, Volume2 } from "lucide-react";
import { api, json, savePdf } from "./client";

export function Sources({ sources, t }) {
  if (!sources?.length) return null;
  return <div className="sources">
    {sources.map((item) => <a key={item.id} href={item.url} target="_blank" rel="noreferrer"
      title={`${item.agency} · ${t.verified} ${item.reviewed_at}`}>
      <ExternalLink size={13} />{item.title}
    </a>)}
  </div>;
}

export function Schemes({ lang, t }) {
  const [query, setQuery] = useState("");
  const [active, setActive] = useState("");
  const [cards, setCards] = useState(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let mounted = true;
    api(`/api/schemes?lang=${lang}&query=${encodeURIComponent(active)}`)
      .then((result) => { if (mounted) setCards(result); })
      .catch((e) => { if (mounted) setError(e.message || t.error); });
    return () => { mounted = false; };
  }, [lang, active, attempt, t.error]);
  function search(value) {
    setError("");
    setCards(null);
    setActive(value);
    setAttempt((n) => n + 1);
  }
  return <section className="feature-panel">
    <p>{t.schemeNote}</p>
    <form className="feature-search" onSubmit={(e) => { e.preventDefault(); search(query.trim()); }}>
      <label className="search-field"><Search size={18} /><input value={query} onChange={(e) => setQuery(e.target.value)} maxLength={400} placeholder={t.filter} aria-label={t.filter} /></label>
      <button className="primary" type="submit">{t.search}</button>
      {active && <button className="secondary" type="button" onClick={() => { setQuery(""); search(""); }}>{t.all}</button>}
    </form>
    {error && <p className="error" role="alert">{error}</p>}
    {!cards && !error && <p role="status">{t.processing}</p>}
    {cards?.length === 0 && <p role="status">{t.empty}</p>}
    <div className="scheme-grid">{cards?.map((card) => <article className="scheme" key={card.id}>
      <span className="icon-box blue"><Landmark size={22} /></span>
      <h3>{card.title}</h3><p>{card.body}</p>
      <h4>{t.eligibility}</h4><p>{card.eligible}</p>
      <h4>{t.documents}</h4><p>{card.documents}</p>
      <div className="scheme-links"><a href={card.apply} className="primary" target="_blank" rel="noreferrer">{t.apply}<ExternalLink size={14} /></a>
        <a href={card.url} target="_blank" rel="noreferrer">{t.source}</a></div>
      <small>{t.verified} · {card.reviewed_at}</small>
    </article>)}</div>
  </section>;
}

export function Complaint({ lang, t, seed, speak }) {
  const [form, setForm] = useState(() => ({ details: seed?.details || "", wage: seed?.wage ?? true, language: seed?.language || lang }));
  const [draft, setDraft] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function perform(action) {
    setBusy(true);
    setError("");
    try { await action(); } catch (e) { setError(e.message || t.error); }
    finally { setBusy(false); }
  }
  function field(key, max) {
    return <label key={key}>{t[key]}<input maxLength={max} value={form[key] || ""} onChange={(e) => setForm({ ...form, [key]: e.target.value })} /></label>;
  }
  return <section className="feature-panel">
    <p>{t.draftDesc}</p>
    <form onSubmit={(e) => { e.preventDefault(); perform(async () => setDraft((await api("/api/complaint", json(form))).text)); }}>
      <div className="form-grid">
        <label>{t.complaint}<select value={form.wage ? "wages" : "other"} onChange={(e) => setForm({ ...form, wage: e.target.value === "wages" })}>
          <option value="wages">{t.wage}</option><option value="other">{t.other}</option>
        </select></label>
        <label>{t.language}<select value={form.language} onChange={(e) => setForm({ ...form, language: e.target.value })}>
          <option value="te">తెలుగు</option><option value="hi">हिन्दी</option><option value="en">English</option>
        </select></label>
        {field("name", 200)}{field("employer", 200)}{field("place", 200)}{field("period", 200)}
        {form.wage && field("amount", 100)}{field("contact", 200)}
        <label className="wide">{t.details}<textarea rows={4} required maxLength={3000} value={form.details} onChange={(e) => setForm({ ...form, details: e.target.value })} /></label>
      </div>
      <button className="primary" disabled={busy} type="submit"><FileText size={17} />{busy ? t.processing : t.generate}</button>
    </form>
    {draft && <div className="draft">
      <label>{t.draftTitle}<textarea rows={13} value={draft} onChange={(e) => setDraft(e.target.value)} /></label>
      <div className="button-row">
        <button className="primary" disabled={!draft.trim() || busy} onClick={() => perform(() => savePdf(draft))}><Download size={18} />{t.download}</button>
        <button className="secondary" onClick={() => speak(draft, form.language)}><Volume2 size={18} />{t.speak}</button>
      </div>
    </div>}
    {error && <p className="error" role="alert">{error}</p>}
  </section>;
}

export function DocumentReader({ lang, t, speak, config }) {
  const [file, setFile] = useState(null);
  const [cloud, setCloud] = useState(false);
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [dragging, setDragging] = useState(false);
  function select(item) {
    setFile(item);
    setResult(null);
    setError("");
  }
  async function inspect(event) {
    event.preventDefault();
    if (!file) return;
    const body = new FormData();
    body.append("file", file);
    setBusy(true);
    setError("");
    try { setResult(await api(`/api/document?lang=${lang}&cloud=${cloud}`, { method: "POST", body })); }
    catch (e) { setError(e.message || t.error); }
    finally { setBusy(false); }
  }
  return <section className="feature-panel">
    <p>{t.docDesc}</p>
    <form onSubmit={inspect}>
      <label className={`dropzone ${dragging ? "dragging" : ""}`}
        onDragOver={(e) => { e.preventDefault(); if (!busy) setDragging(true); }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => { e.preventDefault(); setDragging(false); if (!busy && e.dataTransfer.files[0]) select(e.dataTransfer.files[0]); }}>
        <input type="file" disabled={busy} accept={config.ocr ? ".pdf,.txt,.jpg,.jpeg,.png" : ".pdf,.txt"} onChange={(e) => select(e.target.files[0])} />
        {file ? <Check size={30} /> : <UploadCloud size={30} />}
        <strong>{file?.name || t.upload}</strong><span>{t.docHint}{config.ocr && t.photo}</span>
      </label>
      {config.crew && <label className="checkbox"><input type="checkbox" checked={cloud} onChange={(e) => setCloud(e.target.checked)} />{t.docCloud}</label>}
      <button className="primary" disabled={!file || busy} type="submit">{busy ? t.processing : t.inspect}</button>
    </form>
    {error && <p className="error" role="alert">{error}</p>}
    {result && <div className="doc-result">
      <p>{result.overview}</p>
      {result.cloudFailed && <p role="status">{t.docCloudFailed}</p>}
      <button className="secondary" onClick={() => speak([result.overview, ...result.topics.map((item) => `${item.title}. ${item.guidance} ${item.lines.join(". ")}`)].join(" "), result.language)}>
        <Volume2 size={17} />{t.speak}
      </button>
      {result.topics.map((item) => <article key={item.title}><h3>{item.title}</h3><p>{item.guidance}</p><blockquote>{item.lines.join("\n")}</blockquote></article>)}
      <details><summary>{t.extracted}</summary><blockquote>{result.excerpt}</blockquote></details>
    </div>}
  </section>;
}

export function Emergency({ t }) {
  return <section className="feature-panel">
    <div className="urgent"><AlertTriangle size={24} /><div><strong>{t.danger}</strong><p>{t.police}</p></div></div>
    <div className="emergency-grid">
      <article className="scheme"><h3>{t.police}</h3><a className="primary danger" href="tel:112"><Phone size={18} />{t.call} 112</a>
        <a href="https://www.mha.gov.in/index.php/hi/nirbhayaerss-section" target="_blank" rel="noreferrer">{t.source}<ExternalLink size={14} /></a></article>
      <article className="scheme"><h3>{t.aid}</h3><a className="primary" href="tel:15100"><Phone size={18} />{t.call} 15100</a>
        <a href="https://nalsa.gov.in/faqs/" target="_blank" rel="noreferrer">{t.source}<ExternalLink size={14} /></a></article>
    </div>
  </section>;
}
