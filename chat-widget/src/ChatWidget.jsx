import { useState, useRef } from 'react';
import './ChatWidget.css';

function ChatWidget() {
  const [messages, setMessages] = useState([
    { role: 'assistant', content: "Bonjour ! Je suis l'assistant ASTREE Assurances. Comment puis-je vous aider ?" }
  ]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const sessionId = useRef(crypto.randomUUID());

  const envoyerMessage = async () => {
    if (!input.trim() || loading) return;

    const userMessage = input.trim();
    setMessages(prev => [...prev, { role: 'user', content: userMessage }]);
    setInput('');
    setLoading(true);

    try {
      const res = await fetch('http://localhost:3001/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: userMessage, sessionId: sessionId.current })
      });
      const data = await res.json();

      if (data.error) {
        setMessages(prev => [...prev, { role: 'assistant', content: "Erreur : " + data.error }]);
      } else {
        setMessages(prev => [...prev, { role: 'assistant', content: data.reponse, sources: data.sources }]);
      }
    } catch (err) {
      setMessages(prev => [...prev, { role: 'assistant', content: "Erreur de connexion au serveur." }]);
    } finally {
      setLoading(false);
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      envoyerMessage();
    }
  };

  return (
    <div className="chat-container">
      <div className="chat-header">Assistant ASTREE Assurances</div>
      <div className="chat-messages">
        {messages.map((m, i) => (
          <div key={i} className={`message ${m.role}`}>
            <p>{m.content}</p>
            {m.sources && m.sources.length > 0 && (
              <div className="sources">
                Sources : {m.sources.map((s, j) => (
                  <a key={j} href={s} target="_blank" rel="noreferrer">[{j + 1}]</a>
                ))}
              </div>
            )}
          </div>
        ))}
        {loading && <div className="message assistant">L'assistant réfléchit...</div>}
      </div>
      <div className="chat-input">
        <textarea
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Posez votre question sur les assurances Astree..."
          rows={2}
        />
        <button onClick={envoyerMessage} disabled={loading}>Envoyer</button>
      </div>
    </div>
  );
}

export default ChatWidget;