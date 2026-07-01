import '../styles/login.css'

function LoginPage({ username, password, onUsernameChange, onPasswordChange, onSubmit, onTryFree, isLoading, loginError, onBack }) {
  return (
    <div className="login-section">
      <header className="login-topbar">
        <button className="login-back-button" type="button" onClick={onBack}>
          Back to Home
        </button>
        <span className="login-brand">SRA AI</span>
      </header>

      <main className="login-main">
        <section className="login-copy" aria-label="Login context">
          <span className="login-kicker">Student Records Agent</span>
          <h1>Secure access to student records.</h1>
          <p>
            Sign in to ask natural-language questions, inspect marks and CGPA,
            and manage records based on your role.
          </p>
        </section>

        <form className="login-form landing-login" onSubmit={onSubmit}>
          <h2>Login to SRA AI</h2>
          <label>
            Username
            <input
              value={username}
              onChange={(e) => onUsernameChange(e.target.value)}
              autoComplete="username"
            />
          </label>
          <label>
            Password
            <input
              type="password"
              value={password}
              onChange={(e) => onPasswordChange(e.target.value)}
              autoComplete="current-password"
            />
          </label>
          {loginError && <p className="form-error">{loginError}</p>}
          <button type="submit" disabled={isLoading}>
            {isLoading ? 'Signing in...' : 'Login'}
          </button>
          <button type="button" className="try-free-btn" onClick={onTryFree} disabled={isLoading}>
            Try for Free
          </button>
        </form>
      </main>
    </div>
  )
}

export default LoginPage
