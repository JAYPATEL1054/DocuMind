import { useState } from 'react'
import ReactMarkdown from 'react-markdown'
import './App.css'

const API_BASE = (
  import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'
).replace(/\/$/, '')

const quickQuestions = [
  {
    company: 'TCS',
    question: "What was TCS's reported operating margin for FY2026?",
  },
  {
    company: 'Infosys',
    question: "What was Infosys's net profit for fiscal 2026?",
  },
  {
    company: 'Reliance Industries',
    question: "What revenue did Reliance Industries' Retail segment report for FY2025-26?",
  },
  {
    company: 'HDFC Bank',
    question: "What capital adequacy ratio did HDFC Bank report for FY2025-26?",
  },
  {
    company: 'Maruti Suzuki',
    question: "What was Maruti Suzuki's total vehicle sales volume for FY2025-26?",
  },
]

function App() {
  const [question, setQuestion] = useState('')
  const [answer, setAnswer] = useState('')
  const [sources, setSources] = useState([])
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  async function handleAsk() {
    const trimmedQuestion = question.trim()

    if (trimmedQuestion.length < 3 || loading) return

    setLoading(true)
    setAnswer('')
    setSources([])
    setError('')

    try {
      const response = await fetch(`${API_BASE}/ask`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question: trimmedQuestion }),
      })

      const data = await response.json().catch(() => ({}))

      if (!response.ok) {
        throw new Error(
          typeof data.detail === 'string'
            ? data.detail
            : 'Unable to process your question.'
        )
      }

      setAnswer(data.answer || 'No answer was returned.')
      setSources(
        Array.isArray(data.retrieved_sources)
          ? data.retrieved_sources
          : []
      )
    } catch (err) {
      setError(
        err instanceof TypeError
          ? 'Cannot connect to DocuMind. Check that the backend is running.'
          : err.message || 'Something went wrong.'
      )
    } finally {
      setLoading(false)
    }
  }

  function chooseQuestion(value) {
    setQuestion(value)
    setError('')
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="topbar-inner">
          <div className="brand">
            <div className="brand-mark" aria-hidden="true">D</div>
            <div>
              <h1>DocuMind</h1>
              <p>Annual Report Intelligence</p>
            </div>
          </div>
          <span className="header-pill">FY 2025–26</span>
        </div>
      </header>

      <main className="main-container">
        <section className="hero-section">
          <span className="eyebrow">AI-Powered Financial Research</span>
          <h2>Explore annual reports with confidence.</h2>
          <p>
            Ask questions about financial performance, business highlights,
            and company disclosures across five Indian companies.
          </p>

          <div className="company-list" aria-label="Example company questions">
            {quickQuestions.map((item) => (
              <button
                key={item.company}
                type="button"
                className="company-chip"
                onClick={() => chooseQuestion(item.question)}
                disabled={loading}
                title={`Try a question about ${item.company}`}
              >
                {item.company}
              </button>
            ))}
          </div>
        </section>

        <section className="question-card">
          <label className="question-label" htmlFor="financial-question">
            What would you like to know?
          </label>

          <textarea
            id="financial-question"
            className="question-input"
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            placeholder="Ask about revenue, profit, financial ratios, or other annual report disclosures..."
            rows={4}
            maxLength={1000}
            disabled={loading}
          />

          <div className="question-footer">
            <span className="character-count">
              {question.length}/1000 characters
            </span>

            <button
              type="button"
              className="ask-button"
              onClick={handleAsk}
              disabled={loading || question.trim().length < 3}
            >
              {loading ? 'Analyzing report...' : 'Ask DocuMind'}
            </button>
          </div>
        </section>

        {error && (
          <div className="error-message" role="alert">
            {error}
          </div>
        )}

        {answer && (
          <section className="answer-card" aria-live="polite">
            <h2 className="answer-heading">AI Answer</h2>

            <div className="answer-content">
              <ReactMarkdown>{answer}</ReactMarkdown>
            </div>

            {sources.length > 0 && (
              <div className="sources-section">
                <h3>Retrieved Report Pages</h3>

                <div className="sources-list">
                  {sources.map((source, index) => (
                    <span
                      className="source-item"
                      key={`${source.company}-${source.page}-${index}`}
                    >
                      {source.company || 'Annual Report'} · Page {source.page}
                    </span>
                  ))}
                </div>

                <p className="source-note">
                  These pages were retrieved by DocuMind.
                  They are not independently verified citations for every claim.
                </p>
              </div>
            )}
          </section>
        )}

        <footer className="app-footer">
          DocuMind · AI-Powered Financial Report Assistant
          <div>
            AI-generated information may contain errors.
            Verify important figures against official annual reports.
          </div>
        </footer>
      </main>
    </div>
  )
}

export default App
