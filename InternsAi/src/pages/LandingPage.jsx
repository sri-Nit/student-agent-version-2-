import '../styles/landing.css'

const floatingCards = [
  'What is Aarush Magar CGPA in 8th sem?',
  'Who got the highest marks in 1st year?',
  'Show all subjects for semester 5',
  'Change her 5th sem CGPA to 3',
  'Compare highest marks by year',
  'Show student marks in DBMS',
]

const features = [
  {
    icon: 'Q',
    title: 'Natural Language Queries',
    text: 'Ask student-record questions in plain English and get direct answers from the database.',
  },
  {
    icon: 'R',
    title: 'Role-Based Access',
    text: 'Admins, assistants, and guests get different permissions for reads and updates.',
  },
  {
    icon: 'M',
    title: 'Context Memory',
    text: 'Follow-up questions reuse the last student, semester, subject, and metric automatically.',
  },
]

const stack = ['React', 'FastAPI', 'LangGraph', 'Ollama', 'SQLAlchemy', 'MySQL', 'Role Guards', 'Context Memory']

const capabilities = [
  {
    title: 'Marks and Subject Lookup',
    text: 'Retrieve subject-wise marks, semester records, highest marks, and year-wise comparisons.',
  },
  {
    title: 'GPA and CGPA Answers',
    text: 'Query semester GPA, yearly CGPA, overall CGPA, and update GPA with admin permission.',
  },
  {
    title: 'Safe SQL Execution',
    text: 'Raw SQL is rejected, generated SQL is validated, and unsafe operations are blocked.',
  },
]

function LandingPage({ onLoginClick, onTryFreeClick }) {
  return (
    <main className="landing-shell">
      <nav className="site-nav" aria-label="Primary navigation">
        <a className="brand" href="#hero" aria-label="SRA AI home">
          <span className="brand-mark">S</span>
          <span>SRA AI</span>
        </a>
        <div className="nav-links" aria-label="Page sections">
          <a href="#features">Features</a>
          <a href="#architecture">Architecture</a>
          <a href="#security">Security</a>
        </div>
        <div className="nav-actions">
          <button className="ghost-button compact" type="button" onClick={onLoginClick}>
            Log in
          </button>
          <button className="try-out-button compact" type="button" onClick={onTryFreeClick}>
            Try Free
          </button>
        </div>
      </nav>

      <section className="hero-section" id="hero">
        <div className="stars" aria-hidden="true" />
        <div className="hero-glow" aria-hidden="true" />
        <div className="hero-content reveal">
          <a className="top-badge" href="#features">
            Student Records System powered by SRA <span aria-hidden="true">-&gt;</span>
          </a>
          <h1>Ask Student Records Questions in Natural Language</h1>
          <p>
            SRA AI turns questions about students, marks, subjects, semesters,
            GPA, and CGPA into controlled database actions with role-aware access.
          </p>
          <div className="hero-actions">
            <button className="primary-button" type="button" onClick={onLoginClick}>
              Login
            </button>
            <button className="secondary-button" type="button" onClick={onTryFreeClick}>
              Try Guest Mode
            </button>
          </div>
        </div>

        <div className="floating-track" aria-label="Agent examples">
          {[...floatingCards, ...floatingCards].map((card, index) => (
            <div className="floating-card" key={`${card}-${index}`}>
              {card}
            </div>
          ))}
        </div>
      </section>

      <section className="section-block" id="features">
        <div className="section-heading reveal">
          <span className="section-kicker">Features</span>
          <h2>Everything needed for student-record conversations</h2>
        </div>
        <div className="card-grid three">
          {features.map((feature) => (
            <article className="glass-card reveal" key={feature.title}>
              <div className="icon-badge">{feature.icon}</div>
              <h3>{feature.title}</h3>
              <p>{feature.text}</p>
            </article>
          ))}
        </div>
      </section>

      <section className="stack-band" id="architecture">
        <h2>Built with a simple agent architecture</h2>
        <div className="marquee">
          <div className="marquee-track">
            {[...stack, ...stack, ...stack].map((item, index) => (
              <span key={`${item}-${index}`}>{item}</span>
            ))}
          </div>
        </div>
      </section>

      <section className="section-block" id="security">
        <div className="section-heading reveal">
          <span className="section-kicker">Capabilities</span>
          <h2>Accurate answers with guardrails</h2>
        </div>
        <div className="card-grid three">
          {capabilities.map((item) => (
            <article className="capability-card reveal" key={item.title}>
              <div className="mini-screen">
                <span />
                <span />
                <span />
              </div>
              <h3>{item.title}</h3>
              <p>{item.text}</p>
            </article>
          ))}
        </div>
      </section>

      <section className="section-block">
        <div className="section-heading reveal">
          <span className="section-kicker">Workflow</span>
          <h2>From question to trusted answer</h2>
        </div>
        <div className="timeline reveal">
          {['Natural Question', 'Intent Planner', 'SQL Tool', 'Database Result', 'Final Response'].map((step) => (
            <div className="timeline-node" key={step}>
              {step}
            </div>
          ))}
        </div>
      </section>

      <section className="section-block">
        <div className="section-heading reveal">
          <span className="section-kicker">Roles</span>
          <h2>Designed for controlled access</h2>
        </div>
        <div className="card-grid three">
          {[
            ['Admin', 'Can read records and update marks or semester GPA.'],
            ['Assistant', 'Can read records and update supported student personal details.'],
            ['Guest', 'Can ask general aggregate questions without viewing private records.'],
          ].map(([name, text]) => (
            <article className="testimonial-card reveal" key={name}>
              <div className="avatar">{name.charAt(0)}</div>
              <strong>{name}</strong>
              <p>
                {text}
              </p>
            </article>
          ))}
        </div>
      </section>

      <footer className="footer">
        {['Product', 'Resources', 'Company', 'Legal'].map((group) => (
          <div key={group}>
            <strong>{group}</strong>
            <a href="#features">Overview</a>
            <a href="#architecture">Architecture</a>
            <a href="#security">Security</a>
          </div>
        ))}
        <p>(c) 2026 SRA AI. All rights reserved.</p>
      </footer>
    </main>
  )
}

export default LandingPage
