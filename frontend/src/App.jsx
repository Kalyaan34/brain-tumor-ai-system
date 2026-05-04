import { useState } from 'react'
import axios from 'axios'
import './App.css'

const API = 'http://127.0.0.1:8005'

export default function App() {
  const [image, setImage] = useState(null)
  const [preview, setPreview] = useState(null)
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  const handleImage = (e) => {
    const file = e.target.files[0]
    if (!file) return
    setImage(file)
    setPreview(URL.createObjectURL(file))
    setError(null)
  }

  const analyze = async () => {
    if (!image) {
      setError('Upload image first')
      return
    }

    setLoading(true)
    setResult(null)

    try {
      const form = new FormData()
      form.append('file', image)

      const res = await axios.post(`${API}/predict`, form)
      setResult(res.data)

    } catch {
      setError('Backend not responding')
    }

    setLoading(false)
  }

  return (
    <div className="app-shell">
      <div className="page-body">

        <h1>🧠 Brain Tumor Detection</h1>

        {error && <div className="alert-error">{error}</div>}

        <div className="main-grid">

          {/* LEFT */}
          <div className="card">
            <div className="card-header">
              <div className="card-title">Upload MRI</div>
            </div>

            <input type="file" onChange={handleImage} />

            <button className="analyze-btn" onClick={analyze}>
              {loading ? 'Analyzing...' : 'Analyze'}
            </button>

            {preview && (
              <img src={preview} className="upload-preview" />
            )}
          </div>

          {/* RIGHT */}
          {result && (
            <div className="card">

              <div className="card-header">
                <div className="card-title">Results</div>
              </div>

              <h2>{result.prediction}</h2>
              <p>Confidence: {result.confidence.toFixed(2)}</p>

              <h3>Probabilities</h3>
              <ul>
                {Object.entries(result.all_probabilities).map(([k, v]) => (
                  <li key={k}>{k}: {v.toFixed(3)}</li>
                ))}
              </ul>

              {result.explanation && (
                <>
                  <h3>AI Explanation</h3>
                  <p>{result.explanation}</p>
                </>
              )}

              {result.gradcam && (
                <div className="heatmap-card">
                  <h3>Grad-CAM</h3>
                  <img
                    src={`data:image/jpeg;base64,${result.gradcam}`}
                    className="heatmap-img"
                  />
                </div>
              )}

            </div>
          )}

        </div>

      </div>
    </div>
  )
}