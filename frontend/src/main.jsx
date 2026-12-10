import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Client } from '@gradio/client';
import { createRoot } from 'react-dom/client';
import './styles.css';

const SPACE_ID = 'HeyNerd04/supportiq-api';
const API_BASE = 'https://huggingface.co/spaces/HeyNerd04/supportiq-api';
const MAX_TEXT = 10000;

const SAMPLES = [
  {
    label: 'Billing',
    text: 'I was charged twice for my subscription and need a refund.',
  },
  {
    label: 'Technical',
    text: 'I cannot log in to my account because the application keeps showing an error.',
  },
  {
    label: 'Complaint',
    text: 'I have contacted customer support three times, but nobody has resolved my issue. I am extremely disappointed.',
  },
  {
    label: 'General',
    text: 'What documents do I need to update the email address linked to my account?',
  },
];

const INTENT_META = {
  billing: { title: 'Billing', department: 'Billing and Payments', tone: 'blue', short: 'Payment, charge or refund issue' },
  technical: { title: 'Technical', department: 'Technical Support', tone: 'violet', short: 'Product, access or service issue' },
  complaint: { title: 'Complaint', department: 'Customer Experience and Escalations', tone: 'rose', short: 'Dissatisfaction or escalation' },
  general: { title: 'General', department: 'General Support', tone: 'green', short: 'Information or routine assistance' },
};

const URGENCY_META = {
  low: { title: 'Low', tone: 'green', description: 'Routine assistance' },
  medium: { title: 'Medium', tone: 'amber', description: 'Time-sensitive or service impact' },
  high: { title: 'High', tone: 'orange', description: 'Significant customer impact' },
  critical: { title: 'Critical', tone: 'rose', description: 'Severe and urgent impact' },
};

function Icon({ name, size = 18 }) {
  const common = { width: size, height: size, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', strokeWidth: 1.8, strokeLinecap: 'round', strokeLinejoin: 'round', 'aria-hidden': true };
  const paths = {
    spark: <><path d="m12 3 1.7 5.3L19 10l-5.3 1.7L12 17l-1.7-5.3L5 10l5.3-1.7L12 3Z"/><path d="m19 16 .8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8L19 16Z"/></>,
    pulse: <><path d="M3 12h4l2.2-6 4.1 12 2.2-6H21"/></>,
    arrow: <><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></>,
    check: <><path d="m5 12 4 4L19 6"/></>,
    alert: <><path d="M12 9v4"/><path d="M12 17h.01"/><path d="M10.3 3.8 2.6 17.1a2 2 0 0 0 1.7 3h15.4a2 2 0 0 0 1.7-3L13.7 3.8a2 2 0 0 0-3.4 0Z"/></>,
    refresh: <><path d="M20 7v5h-5"/><path d="M4 17v-5h5"/><path d="M5.6 9A7 7 0 0 1 18 6l2 1M4 17l2-1a7 7 0 0 0 12.4-3"/></>,
    message: <><path d="M21 11.5a8.4 8.4 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.4 8.4 0 0 1-3.8-.9L3 21l1.9-5.7a8.4 8.4 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.4 8.4 0 0 1 3.8-.9h.5a8.5 8.5 0 0 1 8 8v.5Z"/></>,
    shield: <><path d="M12 22s8-4 8-11V5l-8-3-8 3v6c0 7 8 11 8 11Z"/><path d="m9 12 2 2 4-4"/></>,
    clock: <><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></>,
  };
  return <svg {...common}>{paths[name] || paths.spark}</svg>;
}

function ConfidenceBar({ label, value, active }) {
  const pct = Math.max(0, Math.min(100, Number(value || 0) * 100));
  return (
    <div className={`confidence-row ${active ? 'is-active' : ''}`}>
      <div className="confidence-label"><span>{label}</span><strong>{pct.toFixed(1)}%</strong></div>
      <div className="meter"><span style={{ width: `${pct}%` }} /></div>
    </div>
  );
}

function StatCard({ label, value, detail, icon, accent }) {
  return (
    <div className="stat-card">
      <div className={`stat-icon ${accent}`}><Icon name={icon} size={19} /></div>
      <div className="stat-copy"><span>{label}</span><strong>{value}</strong><small>{detail}</small></div>
    </div>
  );
}

function App() {
  const [ticket, setTicket] = useState('');
  const [metadata, setMetadata] = useState(null);
  const [health, setHealth] = useState(null);
  const [status, setStatus] = useState('checking');
  const [statusMessage, setStatusMessage] = useState('Connecting to local API…');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const [lastRunAt, setLastRunAt] = useState(null);
  const [gradioClient, setGradioClient] = useState(null);

  const checkConnection = useCallback(async () => {
    setStatus('checking');
    setStatusMessage('Connecting to Hugging Face Space…');
    try {
      const connectedClient = await Client.connect(SPACE_ID);
      const apiInfo = await connectedClient.view_api();
      if (!apiInfo?.named_endpoints?.['/predict']) {
        throw new Error('The Space does not expose the expected /predict endpoint.');
      }

      setGradioClient(connectedClient);
      setHealth({ status: 'ok', model_loaded: true, model_version: 'multitask_distilbert_v3' });
      setMetadata({
        model_version: 'multitask_distilbert_v3',
        model_metadata: {
          device: 'ZeroGPU · CUDA',
          confidence_calibrated: false,
          human_review_required: true,
          experimental_only: true,
        },
      });
      setStatus('online');
      setStatusMessage('Hugging Face Space connected · /predict available');
      setError('');
    } catch (err) {
      setGradioClient(null);
      setStatus('offline');
      setStatusMessage(err?.message
        ? `Hugging Face Space unavailable · ${err.message}`
        : 'Hugging Face Space unavailable · check Space status');
      setHealth(null);
      setMetadata(null);
    }
  }, []);

  useEffect(() => {
    checkConnection();
  }, [checkConnection]);

  const submitTicket = async (event) => {
    event.preventDefault();
    if (!ticket.trim()) {
      setError('Enter a support ticket before running the classifier.');
      return;
    }
    if (ticket.length > MAX_TEXT) {
      setError(`Ticket text must be ${MAX_TEXT.toLocaleString()} characters or fewer.`);
      return;
    }

    setLoading(true);
    setError('');
    setResult(null);
    try {
      const activeClient = gradioClient || await Client.connect(SPACE_ID);
      if (!gradioClient) setGradioClient(activeClient);

      const response = await activeClient.predict('/predict', { text: ticket.trim() });
      const payload = Array.isArray(response?.data) ? response.data[0] : response?.data;
      if (!payload || typeof payload !== 'object' || Array.isArray(payload)) {
        throw new Error('The Space returned an unexpected prediction format.');
      }

      setResult(payload);
      setLastRunAt(new Date());
      setStatus('online');
      setStatusMessage('Hugging Face Space connected · prediction successful');
    } catch (err) {
      setError(`${err.message || 'Unable to reach the classifier.'} Check the Hugging Face Space status and try again.`);
    } finally {
      setLoading(false);
    }
  };
  const selectedIntent = result ? (INTENT_META[result.intent] || { title: result.intent, department: result.department, tone: 'blue', short: 'Predicted primary intent' }) : null;
  const selectedUrgency = result ? (URGENCY_META[result.urgency?.urgency] || { title: result.urgency?.urgency || 'Unknown', tone: 'amber', description: 'Review required' }) : null;
  const probabilities = result?.intent_probabilities || {};
  const reviewReasons = result?.review_reasons || [];
  const modelVersion = metadata?.model_version || health?.model_version || 'Not connected';

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand-lockup">
          <div className="brand-mark"><Icon name="pulse" size={22} /></div>
          <div><strong>Support<span>IQ</span></strong><small>CLASSIFICATION STUDIO</small></div>
        </div>

        <div className="sidebar-section-label">WORKSPACE</div>
        <div className="nav-item active"><span className="nav-icon"><Icon name="spark" /></span><span>Ticket classifier</span><span className="nav-dot" /></div>
        <div className="nav-item disabled"><span className="nav-icon"><Icon name="clock" /></span><span>Review history</span><em>Later</em></div>
        <div className="nav-item disabled"><span className="nav-icon"><Icon name="shield" /></span><span>Model evaluation</span><em>Later</em></div>

        <div className="sidebar-bottom">
          <div className="sidebar-note-icon"><Icon name="shield" size={17} /></div>
          <strong>Human-in-the-loop</strong>
          <p>Every prediction remains a suggestion until a reviewer verifies it.</p>
          <div className="sidebar-note-tag">EXPERIMENTAL MODE</div>
        </div>
        <div className="sidebar-footer"><span className="footer-avatar">CS</span><div><strong>Hosted workspace</strong><small>Hugging Face ZeroGPU</small></div></div>
      </aside>

      <main className="main-content">
        <header className="topbar">
          <div className="breadcrumb"><span>Workspace</span><b>/</b><strong>Ticket classifier</strong></div>
          <div className="topbar-right">
            <div className={`connection-pill ${status}`}><span className="connection-dot" />{status === 'online' ? 'API connected' : status === 'warming' ? 'API ready' : status === 'checking' ? 'Checking API' : 'API offline'}</div>
            <button className="icon-button" type="button" onClick={checkConnection} title="Refresh API status" aria-label="Refresh API status"><Icon name="refresh" /></button>
          </div>
        </header>

        <div className="page-wrap">
          <section className="page-heading">
            <div>
              <div className="eyebrow"><span className="eyebrow-line" /> CUSTOMER SUPPORT AUTOMATION</div>
              <h1>Ticket intelligence</h1>
              <p>Classify incoming support messages, understand urgency and recommend the right team.</p>
            </div>
            <div className="model-chip"><span className="model-chip-dot" /><div><small>ACTIVE MODEL</small><strong>{modelVersion}</strong></div></div>
          </section>

          <section className="notice-banner">
            <div className="notice-icon"><Icon name="alert" size={18} /></div>
            <div><strong>Experimental predictions · Human review required</strong><p>Labels are based on provisional and first-pass annotations. Confidence is not calibrated, and Critical urgency has not been trained. Do not use these predictions for unattended routing.</p></div>
            <span className="notice-tag">REVIEW REQUIRED</span>
          </section>

          <section className="stats-grid">
            <StatCard label="Intent categories" value="04" detail="One primary intent" icon="message" accent="blue" />
            <StatCard label="Urgency levels" value="03 learned" detail="Critical is currently masked" icon="pulse" accent="amber" />
            <StatCard label="Routing teams" value="04" detail="Suggested from intent" icon="arrow" accent="green" />
            <StatCard label="Review policy" value="Always on" detail="No automatic approval" icon="shield" accent="violet" />
          </section>

          <div className="workspace-grid">
            <section className="panel input-panel">
              <div className="panel-heading">
                <div><div className="panel-kicker">STEP 01</div><h2>Customer message</h2><p>Paste a ticket or choose a sample to try the model.</p></div>
                <span className="panel-symbol"><Icon name="message" size={19} /></span>
              </div>
              <div className="sample-area">
                <span className="field-label">TRY A SAMPLE</span>
                <div className="sample-chips">
                  {SAMPLES.map((sample) => <button type="button" key={sample.label} className="sample-chip" onClick={() => { setTicket(sample.text); setError(''); }}>{sample.label}</button>)}
                </div>
              </div>
              <form onSubmit={submitTicket}>
                <label className="field-label" htmlFor="ticket-text">TICKET TEXT</label>
                <textarea id="ticket-text" value={ticket} onChange={(event) => setTicket(event.target.value)} placeholder="Example: I was charged twice for my subscription and need a refund…" maxLength={MAX_TEXT} rows={9} aria-describedby="ticket-help" />
                <div className="textarea-footer"><span id="ticket-help">Avoid including passwords or sensitive personal information.</span><span className={ticket.length > MAX_TEXT * 0.9 ? 'count warning' : 'count'}>{ticket.length.toLocaleString()} / {MAX_TEXT.toLocaleString()}</span></div>
                {error && <div className="error-box" role="alert"><Icon name="alert" size={16} />{error}</div>}
                <div className="form-actions">
                  <button className="text-button" type="button" onClick={() => { setTicket(''); setResult(null); setError(''); }}>Clear</button>
                  <button className="primary-button" type="submit" disabled={loading || !ticket.trim()}><span>{loading ? 'Analyzing ticket…' : 'Analyze ticket'}</span><Icon name="arrow" size={17} /></button>
                </div>
              </form>
              <div className="privacy-hint"><Icon name="shield" size={15} /><span>Hosted inference · this frontend does not save ticket history. Avoid sensitive customer data.</span></div>
            </section>

            <section className="panel result-panel">
              <div className="panel-heading result-heading">
                <div><div className="panel-kicker">STEP 02</div><h2>Classification result</h2><p>Model output and recommended routing.</p></div>
                <span className="result-live"><span /> LIVE MODEL</span>
              </div>

              {!result && !loading && (
                <div className="empty-state">
                  <div className="empty-illustration"><div className="empty-orbit orbit-one"/><div className="empty-orbit orbit-two"/><div className="empty-center"><Icon name="spark" size={30}/></div><span className="float-dot dot-one"/><span className="float-dot dot-two"/></div>
                  <h3>Ready to analyze</h3>
                  <p>Your classification, urgency estimate and department recommendation will appear here.</p>
                  <div className="empty-foot"><Icon name="arrow" size={15}/> Submit a ticket to get started</div>
                </div>
              )}

              {loading && <div className="loading-state"><div className="loader-ring"/><strong>Analyzing customer message</strong><span>Sending ticket to Hugging Face ZeroGPU…</span></div>}

              {result && selectedIntent && selectedUrgency && (
                <div className="result-content" aria-live="polite">
                  <div className="result-topline"><span className="success-mini"><Icon name="check" size={13}/> Prediction generated</span><span className="model-label">{result.model_version}</span></div>
                  <div className="prediction-hero">
                    <div className={`intent-icon ${selectedIntent.tone}`}><Icon name="message" size={21}/></div>
                    <div className="prediction-main"><span className="field-label">PREDICTED INTENT</span><strong>{selectedIntent.title}</strong><small>{selectedIntent.short}</small></div>
                    <div className="confidence-bubble"><strong>{(Number(result.intent_confidence || 0) * 100).toFixed(1)}%</strong><span>confidence</span></div>
                  </div>

                  <div className="probability-block"><div className="section-line-title"><span>Intent probabilities</span><small>Model scores · not calibrated</small></div>
                    {['billing', 'technical', 'complaint', 'general'].map((label) => <ConfidenceBar key={label} label={INTENT_META[label].title} value={probabilities[label]} active={result.intent === label} />)}
                  </div>

                  <div className="result-divider" />
                  <div className="result-lower-grid">
                    <div className="mini-result-card"><span className="field-label">URGENCY ESTIMATE</span><div className={`urgency-value ${selectedUrgency.tone}`}>{selectedUrgency.title}<span>{(Number(result.urgency?.urgency_confidence || 0) * 100).toFixed(1)}%</span></div><small>{selectedUrgency.description}</small><div className="untrained-note">Critical class is not trained</div></div>
                    <div className="mini-result-card"><span className="field-label">SUGGESTED DEPARTMENT</span><div className="department-value"><span className="department-icon"><Icon name="arrow" size={16}/></span><strong>{result.department}</strong></div><small>Suggested from predicted intent</small></div>
                  </div>
                  <details className="urgency-details">
                    <summary>View urgency probabilities <span>Not calibrated</span></summary>
                    <div className="urgency-probability-list">
                      {['low', 'medium', 'high', 'critical'].map((label) => (
                        <div className="urgency-prob-row" key={label}>
                          <span>{label[0].toUpperCase() + label.slice(1)}</span>
                          <div className="meter"><span style={{ width: `${Math.max(0, Math.min(100, Number(result.urgency?.urgency_probabilities?.[label] || 0) * 100))}%` }} /></div>
                          <strong>{(Number(result.urgency?.urgency_probabilities?.[label] || 0) * 100).toFixed(1)}%</strong>
                        </div>
                      ))}
                    </div>
                  </details>

                  <div className="review-callout"><div className="review-callout-head"><span className="review-alert-icon"><Icon name="alert" size={16}/></span><strong>Human review required</strong><span className="required-pill">REQUIRED</span></div><p>This result has not been approved by a human reviewer. Verify the ticket and correct the intent or urgency before taking action.</p><ul>{reviewReasons.map((reason) => <li key={reason}>{reason.replaceAll('_', ' ')}</li>)}</ul></div>
                  {lastRunAt && <div className="run-timestamp"><Icon name="clock" size={13}/> Analyzed via Hugging Face at {lastRunAt.toLocaleTimeString()}</div>}
                </div>
              )}
            </section>
          </div>

          <section className="bottom-grid">
            <div className="panel taxonomy-panel"><div className="bottom-heading"><div><div className="panel-kicker">CLASSIFICATION GUIDE</div><h2>Intent definitions</h2></div><span className="panel-symbol small"><Icon name="message" size={17}/></span></div><div className="taxonomy-grid">{Object.entries(INTENT_META).map(([key, item]) => <div className="taxonomy-item" key={key}><span className={`taxonomy-dot ${item.tone}`}/><div><strong>{item.title}</strong><small>{item.short}</small></div></div>)}</div></div>
            <div className="panel connection-panel"><div className="bottom-heading"><div><div className="panel-kicker">SERVICE STATUS</div><h2>API connection</h2></div><span className={`status-icon ${status}`}><span/></span></div><div className="service-row"><span>Backend URL</span><strong>{API_BASE}</strong></div><div className="service-row"><span>Connection</span><strong className={`service-status ${status}`}>{statusMessage}</strong></div><div className="service-row"><span>Model device</span><strong>{metadata?.model_metadata?.device || '—'}</strong></div><button className="refresh-link" type="button" onClick={checkConnection}><Icon name="refresh" size={14}/> Refresh connection</button></div>
          </section>

          <footer className="page-footer"><span>SupportIQ · Customer Support Intent Classifier</span><span>Experimental hosted application <i /> Human verification required</span></footer>
        </div>
      </main>
    </div>
  );
}

createRoot(document.getElementById('root')).render(<React.StrictMode><App /></React.StrictMode>);
