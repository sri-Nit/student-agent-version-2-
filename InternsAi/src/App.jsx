import { useEffect, useRef, useState } from 'react'
import LandingPage from './pages/LandingPage'
import LoginPage from './pages/LoginPage'
import './App.css'

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

function App() {
  const [session, setSession] = useState(null)
  const [username, setUsername] = useState('assistant_user')
  const [password, setPassword] = useState('assistant')
  const [query, setQuery] = useState('')
  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      text: 'Ask me questions about student records, and I will answer them based on the data I have access to.',
    },
  ])
  const [isLoading, setIsLoading] = useState(false)
  const [loginError, setLoginError] = useState('')
  const [authView, setAuthView] = useState('landing')
  const messagesEndRef = useRef(null)

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({
      behavior: 'smooth',
      block: 'end',
    })
  }, [messages, isLoading])

  async function loginWithCredentials(nextUsername, nextPassword, options = {}) {
    setLoginError('')
    setIsLoading(true)

    try {
      const response = await fetch(`${API_URL}/login`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          username: nextUsername,
          password: nextPassword,
        }),
      })

      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.detail || 'Login failed.')
      }

      const nextSession = {
        ...data,
        displayName: options.displayName || data.username,
        displayRole: options.displayRole || data.role,
        isFreeTrial: Boolean(options.isFreeTrial),
      }

      setSession(nextSession)
      setMessages([
        {
          role: 'assistant',
          text: options.isFreeTrial
            ? 'Free trail , please ask genreric questions about student records to explore the capabilities of SRA AI.'
            : `Logged in as ${data.username} (${data.role}). Ask me questions about student records.`,
        },
      ])
    } catch (error) {
      setLoginError(error.message)
    } finally {
      setIsLoading(false)
    }
  }

  function handleTryFree() {
    loginWithCredentials('assistant_user', 'assistant', {
      displayName: 'Free trial',
      displayRole: 'Guest',
      isFreeTrial: true,
    })
  }

  async function handleLogin(event) {
    event.preventDefault()
    loginWithCredentials(username, password)
  }

  async function handleChatSubmit(event) {
    event.preventDefault()

    const question = query.trim()

    if (!question || isLoading) {
      return
    }

    setMessages((current) => [
      ...current,
      {
        role: 'user',
        text: question,
      },
    ])
    setQuery('')
    setIsLoading(true)

    try {
      const response = await fetch(`${API_URL}/chat`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          query: question,
          role: session.isFreeTrial ? 'guest' : session.role,
          username: session.username,
        }),
      })

      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.detail || 'The SRA could not answer that question.')
      }

      setMessages((current) => [
        ...current,
        {
          role: 'assistant',
          text: data.response,
        },
      ])
    } catch (error) {
      setMessages((current) => [
        ...current,
        {
          role: 'assistant',
          text: error.message,
        },
      ])
    } finally {
      setIsLoading(false)
    }
  }

  function handleLogout() {
    setSession(null)
    setAuthView('landing')
    setUsername('assistant_user')
    setPassword('assistant')
    setMessages([
      {
        role: 'assistant',
        text: 'Ask me questions about student records, and I will answer them based on the data I have access to.',
      },
    ])
    setQuery('')
    setLoginError('')
  }

  // Not logged in - show landing page first, then login when requested.
  if (!session) {
    if (authView === 'login') {
      return (
        <LoginPage
          username={username}
          password={password}
          onUsernameChange={setUsername}
          onPasswordChange={setPassword}
          onSubmit={handleLogin}
          onTryFree={handleTryFree}
          isLoading={isLoading}
          loginError={loginError}
          onBack={() => setAuthView('landing')}
        />
      )
    }

    return (
      <LandingPage
        onLoginClick={() => setAuthView('login')}
        onTryFreeClick={handleTryFree}
      />
    )
  }

  // Logged in - show chat interface with top bar
  return (
    <main className="app-container logged-in">
      {/* Top Navigation Bar */}
      <header className="chat-header-bar">
        <div className="header-left">
          <div className="brand-small">
            <span className="brand-mark-small">S</span>
            <span>SRA AI</span>
          </div>
        </div>
        
        <div className="header-center">
          <h1>Student Records Agent</h1>
        </div>

        <div className="header-right">
          <span className="user-role">{session.displayRole || session.role}</span>
          <span className="user-name">{session.displayName || session.username}</span>
          <button 
            className="logout-btn"
            onClick={handleLogout}
          >
            Logout
          </button>
        </div>
      </header>

      {/* Chat Interface */}
      <section className="chat-container">
        <div className="messages-area" aria-live="polite">
          {messages.map((message, index) => (
            <div className={`message-row ${message.role}`} key={`${message.role}-${index}`}>
              <div className="message-avatar" aria-hidden="true">
                {message.role === 'user' ? 'You' : 'SRA'}
              </div>
              <div className={`message ${message.role}`}>
                {message.text}
              </div>
            </div>
          ))}
          {isLoading && (
            <div className="message-row assistant">
              <div className="message-avatar" aria-hidden="true">SRA</div>
              <div className="message assistant loading">
                <div className="typing-indicator" aria-label="SRA is typing">
                  <span></span>
                  <span></span>
                  <span></span>
                </div>
              </div>
            </div>
          )}
          <div ref={messagesEndRef} />
        </div>

        <form className="chat-input-form" onSubmit={handleChatSubmit}>
          <div className="input-wrapper">
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Ask about marks, CGPA, students, subjects..."
              disabled={isLoading}
              aria-label="Chat input"
            />
            <button 
              type="submit" 
              disabled={isLoading || !query.trim()}
              aria-label="Send message"
            >
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <line x1="22" y1="2" x2="11" y2="13"></line>
                <polygon points="22 2 15 22 11 13 2 9 22 2"></polygon>
              </svg>
            </button>
          </div>
        </form>
      </section>
    </main>
  )
}

export default App
