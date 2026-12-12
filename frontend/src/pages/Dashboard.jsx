import { useCallback, useEffect, useRef, useState } from 'react'
import { api, errorMessage } from '../api'
import Viewer from '../components/Viewer.jsx'
import Probabilities from '../components/Probabilities.jsx'
import { LABELS, pct } from '../format.js'

const SAMPLES = [
  { file: 'glioma.jpg', label: 'Glioma' },
  { file: 'meningioma.jpg', label: 'Meningioma' },
  { file: 'pituitary.jpg', label: 'Pituitary' },
  { file: 'notumor.jpg', label: 'No tumour' },
]
const EMPTY_PATIENT = { patient_name: '', patient_id: '', patient_age: '', patient_gender: '' }
const fmtDate = (iso) =>
  new Date(iso).toLocaleString(undefined, { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' })

async function downloadReport(id) {
  const res = await api.get(`/predictions/${id}/report`, { responseType: 'blob' })
  const url = URL.createObjectURL(res.data)
  const a = document.createElement('a')
  a.href = url
  a.download = `mri-report-${id.slice(0, 8)}.pdf`
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

function verdict(result) {
  if (result.uncertain) return { tone: 'amber', text: 'Inconclusive' }
  if (result.prediction === 'notumor') return { tone: 'green', text: 'No tumour pattern found' }
  return { tone: 'red', text: 'Tumour pattern found' }
}

function NewScan() {
  const [file, setFile] = useState(null)
  const [preview, setPreview] = useState(null)
  const [patient, setPatient] = useState(EMPTY_PATIENT)
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const [reportBusy, setReportBusy] = useState(false)
  const [dragging, setDragging] = useState(false)
  const inputRef = useRef(null)

  useEffect(() => () => preview && URL.revokeObjectURL(preview), [preview])

  const choose = useCallback((f) => {
    if (!f) return
    if (!f.type.startsWith('image/')) {
      setError('Choose an image file (JPG or PNG).')
      return
    }
    if (f.size > 10 * 1024 * 1024) {
      setError('That image is larger than 10 MB. Export the slice as a smaller JPG or PNG.')
      return
    }
    setFile(f)
    setPreview(URL.createObjectURL(f))
    setResult(null)
    setError(null)
  }, [])

  const loadSample = async (s) => {
    setError(null)
    try {
      const blob = await (await fetch(`/samples/${s.file}`)).blob()
      choose(new File([blob], s.file, { type: 'image/jpeg' }))
    } catch {
      setError('Could not load the sample scan.')
    }
  }

  const analyze = async (e) => {
    e.preventDefault()
    if (!file) {
      setError('Choose a scan first.')
      return
    }
    setBusy(true)
    setError(null)
    setResult(null)
    try {
      const body = new FormData()
      body.append('file', file)
      Object.entries(patient).forEach(([k, v]) => body.append(k, v))
      const { data } = await api.post('/predict', body)
      setResult(data)
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  const report = async () => {
    setReportBusy(true)
    try {
      await downloadReport(result.id)
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setReportBusy(false)
    }
  }

  const reset = () => {
    setFile(null)
    setPreview(null)
    setResult(null)
    setError(null)
    setPatient(EMPTY_PATIENT)
  }

  const setP = (k) => (e) => setPatient({ ...patient, [k]: e.target.value })
  const v = result && verdict(result)

  return (
    <div className="workspace">
      <form className="panel intake" onSubmit={analyze}>
        <h2>Scan</h2>
        <div
          className={`drop${dragging ? ' is-dragging' : ''}`}
          onDragOver={(e) => {
            e.preventDefault()
            setDragging(true)
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault()
            setDragging(false)
            choose(e.dataTransfer.files[0])
          }}
        >
          <p>{file ? file.name : 'Drop an MRI slice here'}</p>
          <button type="button" className="btn btn-quiet" onClick={() => inputRef.current?.click()}>
            {file ? 'Choose another file' : 'Choose file'}
          </button>
          <input
            ref={inputRef}
            type="file"
            accept="image/png,image/jpeg,image/bmp,image/webp"
            hidden
            onChange={(e) => {
              choose(e.target.files[0])
              e.target.value = ''
            }}
          />
        </div>
        <div className="samples">
          <span>No scan to hand? Try a sample:</span>
          {SAMPLES.map((s) => (
            <button key={s.file} type="button" className="chip" onClick={() => loadSample(s)}>
              {s.label}
            </button>
          ))}
        </div>

        <h2>Patient (optional)</h2>
        <div className="grid-2">
          <label className="field">
            <span>Name</span>
            <input value={patient.patient_name} onChange={setP('patient_name')} maxLength={80} />
          </label>
          <label className="field">
            <span>Patient ID</span>
            <input value={patient.patient_id} onChange={setP('patient_id')} maxLength={40} />
          </label>
          <label className="field">
            <span>Age</span>
            <input type="number" min="0" max="120" inputMode="numeric" value={patient.patient_age} onChange={setP('patient_age')} />
          </label>
          <label className="field">
            <span>Gender</span>
            <select value={patient.patient_gender} onChange={setP('patient_gender')}>
              <option value="">Not given</option>
              <option>Female</option>
              <option>Male</option>
              <option>Other</option>
            </select>
          </label>
        </div>

        {error && (
          <p className="alert alert-error" role="alert">
            {error}
          </p>
        )}
        <div className="row">
          <button type="submit" className="btn btn-primary btn-block" disabled={busy || !file}>
            {busy ? 'Analysing scan…' : 'Analyse scan'}
          </button>
          {(file || result) && (
            <button type="button" className="btn btn-quiet" onClick={reset} disabled={busy}>
              Clear
            </button>
          )}
        </div>
      </form>

      <Viewer
        key={result?.id || preview || 'empty'}
        scan={preview}
        heatmap={result ? `data:image/jpeg;base64,${result.heatmap}` : null}
        meta={{
          topLeft: patient.patient_name || patient.patient_id || (file ? 'Unnamed patient' : ''),
          topRight: result ? fmtDate(result.created_at) : '',
          bottomLeft: result ? `${result.label} ${pct(result.confidence)}` : busy ? 'Analysing…' : '',
        }}
        emptyText="Your scan appears here."
      />

      <section className="panel findings" aria-live="polite">
        <h2>Findings</h2>
        {!result && <p className="muted">Choose a scan and select Analyse scan to see the result here.</p>}
        {result && (
          <>
            <p className={`verdict verdict-${v.tone}`}>{v.text}</p>
            <p className="finding-main">
              {result.label} <span>{pct(result.confidence)} confidence</span>
            </p>
            <Probabilities probabilities={result.probabilities} top={result.prediction} />
            {result.warnings.length > 0 && (
              <ul className="warnings">
                {result.warnings.map((w) => (
                  <li key={w}>{w}</li>
                ))}
              </ul>
            )}
            <h3>What this means</h3>
            {result.explanation.split('\n\n').map((para) => (
              <p key={para} className="explain">
                {para}
              </p>
            ))}
            <p className="legend">
              <span className="legend-bar" aria-hidden="true" /> Red and yellow areas influenced the result most; blue
              the least.
            </p>
            <button type="button" className="btn btn-primary btn-block" onClick={report} disabled={reportBusy}>
              {reportBusy ? 'Preparing PDF…' : 'Download PDF report'}
            </button>
          </>
        )}
      </section>
    </div>
  )
}

function History() {
  const [items, setItems] = useState(null)
  const [error, setError] = useState(null)
  const [busyId, setBusyId] = useState(null)

  const load = useCallback(async () => {
    try {
      const { data } = await api.get('/predictions', { params: { limit: 100 } })
      setItems(data)
      setError(null)
    } catch (err) {
      setError(errorMessage(err))
    }
  }, [])

  useEffect(() => {
    load()
  }, [load])

  const remove = async (id) => {
    if (!window.confirm('Delete this scan result and its report? This cannot be undone.')) return
    setBusyId(id)
    try {
      await api.delete(`/predictions/${id}`)
      setItems((xs) => xs.filter((x) => x.id !== id))
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusyId(null)
    }
  }

  const report = async (id) => {
    setBusyId(id)
    try {
      await downloadReport(id)
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusyId(null)
    }
  }

  return (
    <section className="panel history">
      <h2>Previous scans</h2>
      {error && (
        <p className="alert alert-error" role="alert">
          {error}
        </p>
      )}
      {items === null && !error && <p className="muted">Loading…</p>}
      {items?.length === 0 && <p className="muted">No scans yet. Analyse a scan and it will be listed here.</p>}
      {items?.length > 0 && (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th scope="col">Date</th>
                <th scope="col">Patient</th>
                <th scope="col">Result</th>
                <th scope="col" className="num">
                  Confidence
                </th>
                <th scope="col">
                  <span className="sr-only">Actions</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {items.map((it) => (
                <tr key={it.id}>
                  <td>{fmtDate(it.created_at)}</td>
                  <td>{it.patient.patient_name || it.patient.patient_id || <span className="muted">Not given</span>}</td>
                  <td>
                    {LABELS[it.prediction]}
                    {it.uncertain && <span className="tag">inconclusive</span>}
                  </td>
                  <td className="num">{pct(it.confidence)}</td>
                  <td className="actions">
                    <button type="button" className="btn-link" disabled={busyId === it.id} onClick={() => report(it.id)}>
                      PDF
                    </button>
                    <button type="button" className="btn-link danger" disabled={busyId === it.id} onClick={() => remove(it.id)}>
                      Delete
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}

export default function Dashboard({ user, onSignOut }) {
  const [tab, setTab] = useState('scan')
  return (
    <div className="page dashboard">
      <header className="topbar">
        <span className="brand">
          <img src="/favicon.svg" alt="" width="28" height="28" />
          MediAI
        </span>
        <nav className="tabs" aria-label="Sections">
          <button type="button" aria-current={tab === 'scan' ? 'page' : undefined} onClick={() => setTab('scan')}>
            New scan
          </button>
          <button type="button" aria-current={tab === 'history' ? 'page' : undefined} onClick={() => setTab('history')}>
            History
          </button>
        </nav>
        <div className="user">
          <span>{user.name}</span>
          <button type="button" className="btn btn-quiet" onClick={onSignOut}>
            Sign out
          </button>
        </div>
      </header>
      <main className="dash-main">
        {tab === 'scan' ? <NewScan /> : <History />}
        <p className="fine">AI screening for education and decision support. A specialist must review every scan.</p>
      </main>
    </div>
  )
}
