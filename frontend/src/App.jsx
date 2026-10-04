import { useState } from 'react'

function App() {
  const [question, setQuestion] = useState('')
  const [answer, setAnswer] = useState('')
  const [loading, setLoading] = useState(false)

  async function handleAsk() {
    setLoading(true)
    setAnswer('')

    const response = await fetch('http://127.0.0.1:8000/ask', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question: question }),
    })

    const data = await response.json()
    setAnswer(data.answer)
    setLoading(false)
  }

  return (
    <div style={{ maxWidth: '700px', margin: '50px auto', fontFamily: 'sans-serif' }}>
      <h1>DocuMind</h1>
      <p>Ask a question about TCS, Infosys, Reliance, HDFC Bank, or Maruti Suzuki.</p>

      <textarea
        value={question}
        onChange={(e) => setQuestion(e.target.value)}
        placeholder="e.g. What was TCS's revenue in FY2026?"
        rows={3}
        style={{ width: '100%', padding: '10px', fontSize: '16px' }}
      />

      <button onClick={handleAsk} disabled={loading} style={{ marginTop: '10px', padding: '10px 20px' }}>
        {loading ? 'Thinking...' : 'Ask'}
      </button>

      {answer && (
        <div style={{ marginTop: '30px', whiteSpace: 'pre-wrap', lineHeight: '1.5' }}>
          {answer}
        </div>
      )}
    </div>
  )
}

export default App