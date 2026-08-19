import { useEffect, useRef, useState } from 'react';
import './ChatWidget.css';

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:3001';
const WELCOME_MESSAGE = "Bonjour ! Je suis l'assistant ASTREE Assurances. Comment puis-je vous aider ?";
const SUGGESTED_QUESTIONS = [
  "Quelle assurance auto proposez-vous ?",
  "Comment déclarer un sinistre ?",
  "Que couvre la Multirisque Habitation ?",
  "Quel groupe possède ASTREE Assurances ?"
];

function localConnectionError(message) {
  const normalized = message.toLowerCase();
  if (/(شنوة|شنيا|قداش|علاش|كيفاش|وين|توا|برشة|نحب|عندي|متاع|باش|موش|تنجم)/.test(normalized)
    || /\b(chneya|chnowa|kadech|9adech|9addech|3lech|kifech|win|tawa|barsha|nheb|3andi|mta3|bech|mouch|tnajem)\b/.test(normalized)) {
    return 'سامحنا، ما نجمنّاش نتصلوا بالخدمة توا. عاود جرّب بعد شوية.';
  }
  if (/[\u0600-\u06ff]/.test(message)) return 'عذرًا، تعذر الاتصال بالخدمة. يُرجى إعادة المحاولة بعد قليل.';
  if (!/(bonjour|salut|comment|pourquoi|quel|quelle|assurance|garantie|sinistre|agence|contrat|merci|\bje\b|\bvous\b)/.test(normalized)) {
    return 'Sorry, the service could not be reached. Please try again shortly.';
  }
  return 'Erreur de connexion au serveur. Réessayez dans quelques instants.';
}

function ChatWidget() {
  const [isOpen, setIsOpen] = useState(false);
  const [messages, setMessages] = useState([{ role: 'assistant', content: WELCOME_MESSAGE }]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const sessionId = useRef(crypto.randomUUID());
  const abortController = useRef(null);
  const messagesEndRef = useRef(null);

  useEffect(() => messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' }), [messages, loading]);
  useEffect(() => () => abortController.current?.abort(), []);

  const updateLastMessage = (updater) => {
    setMessages((previous) => {
      const next = [...previous];
      next[next.length - 1] = updater(next[next.length - 1]);
      return next;
    });
  };

  const envoyerMessage = async (suggestion) => {
    const userMessage = (suggestion ?? input).trim();
    if (!userMessage || loading) return;

    setMessages((previous) => [...previous, { role: 'user', content: userMessage }, { role: 'assistant', content: '', sources: [] }]);
    setInput('');
    setLoading(true);
    const controller = new AbortController();
    abortController.current = controller;

    try {
      const res = await fetch(`${API_URL}/api/chat/stream`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: userMessage, sessionId: sessionId.current }),
        signal: controller.signal
      });
      if (!res.ok || !res.body) {
        let errorMessage = '';
        try { errorMessage = (await res.json()).error || ''; } catch (_error) { /* réponse non JSON */ }
        throw new Error(errorMessage || 'Réponse du serveur invalide');
      }

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const events = buffer.split('\n\n');
        buffer = events.pop();
        for (const event of events) {
          if (!event.startsWith('data: ')) continue;
          let payload;
          try {
            payload = JSON.parse(event.slice(6));
          } catch (_error) {
            continue;
          }
          if (payload.type === 'sources') updateLastMessage((message) => ({ ...message, sources: payload.sources, mode: payload.mode }));
          if (payload.type === 'chunk') updateLastMessage((message) => ({ ...message, content: message.content + payload.content }));
          if (payload.type === 'error') updateLastMessage(() => ({ role: 'assistant', content: `Erreur : ${payload.error}` }));
        }
      }
    } catch (error) {
      if (error.name !== 'AbortError') {
        const content = error.name === 'TypeError' || error.message === 'Réponse du serveur invalide'
          ? localConnectionError(userMessage)
          : error.message;
        updateLastMessage(() => ({ role: 'assistant', content }));
      }
    } finally {
      if (abortController.current === controller) abortController.current = null;
      setLoading(false);
    }
  };

  const annuler = () => abortController.current?.abort();
  const handleKeyDown = (event) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      envoyerMessage();
    }
  };

  return (
    <div className="chat-widget-root">
      {isOpen && (
        <main className="chat-container" aria-label="Assistant ASTREE Assurances">
          <header className="chat-header">
            <span>Assistant ASTREE Assurances</span>
            <small>Réponses issues du site officiel</small>
            <button type="button" className="chat-close-btn" onClick={() => setIsOpen(false)} aria-label="Fermer le chat">✕</button>
          </header>
          <section className="chat-messages" aria-live="polite">
            {messages.map((message, index) => (
              <article key={index} className={`message ${message.role}`}>
                <p>{message.content || (loading && index === messages.length - 1 ? "L'assistant rédige sa réponse…" : '')}</p>
                {message.role === 'assistant' && message.mode === 'fallback' && message.content && (
                  <div className="fallback-badge">ℹ️ Réponse générale (hors site officiel Astree)</div>
                )}
                {message.sources?.length > 0 && <div className="sources">Sources : {message.sources.map((source, sourceIndex) => <a key={source} href={source} target="_blank" rel="noreferrer">[{sourceIndex + 1}]</a>)}</div>}
              </article>
            ))}
            {messages.length === 1 && !loading && (
              <div className="suggestions" aria-label="Questions suggérées">
                {SUGGESTED_QUESTIONS.map((question) => (
                  <button key={question} type="button" className="suggestion-btn" onClick={() => envoyerMessage(question)}>
                    {question}
                  </button>
                ))}
              </div>
            )}
            <div ref={messagesEndRef} />
          </section>
          <form className="chat-input" onSubmit={(event) => { event.preventDefault(); envoyerMessage(); }}>
            <label className="sr-only" htmlFor="chat-question">Votre question</label>
            <textarea id="chat-question" value={input} onChange={(event) => setInput(event.target.value)} onKeyDown={handleKeyDown} placeholder="Posez votre question sur les assurances ASTREE…" rows={2} maxLength={1500} disabled={loading} />
            {loading ? <button type="button" className="secondary" onClick={annuler}>Arrêter</button> : <button type="submit" disabled={!input.trim()}>Envoyer</button>}
          </form>
        </main>
      )}

      <button
        type="button"
        className="chat-bubble-btn"
        onClick={() => setIsOpen((previous) => !previous)}
        aria-label={isOpen ? 'Fermer le chat' : 'Ouvrir le chat'}
      >
        {isOpen ? '✕' : '💬'}
      </button>
    </div>
  );
}

export default ChatWidget;
