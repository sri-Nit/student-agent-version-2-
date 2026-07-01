import { useEffect } from 'react'
import '../styles/chat.css'

function ChatPage({ session, messages, isLoading, query, onQueryChange, onSubmit, onLogout }) {
  useEffect(() => {
    const messagesContainer = document.querySelector('.messages')
    if (messagesContainer) {
      messagesContainer.scrollTop = messagesContainer.scrollHeight
    }
  }, [messages, isLoading])

  return (
    <main className="app-shell">
      <section className="chat-panel" aria-label="Student Records Agent">
        <div className="chat-header">
          <div>
            <p className="eyebrow">Student Records Agent</p>
            <h1>SRA Chat</h1>
          </div>
          <div className="header-actions">
            <span className="status">{session.role}</span>
            <button
              className="logout-button"
              type="button"
              onClick={onLogout}
            >
              Logout
            </button>
          </div>
        </div>

        <div className="messages" aria-live="polite">
          {messages.map((message, index) => (
            <div className={`message ${message.role}`} key={`${message.role}-${index}`}>
              {message.text}
            </div>
          ))}
          {isLoading && <div className="message assistant">Checking the student records...</div>}
        </div>

        <form className="chat-form" onSubmit={onSubmit}>
          <input
            aria-label="Ask a student records question"
            value={query}
            onChange={(e) => onQueryChange(e.target.value)}
            placeholder="Ask: What are Srinidhi's DBMS marks?"
          />
          <button type="submit" disabled={isLoading || !query.trim()}>
            Send
          </button>
        </form>
      </section>
    </main>
  )
}

export default ChatPage
