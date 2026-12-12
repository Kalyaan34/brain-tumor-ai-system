import Viewer from '../components/Viewer.jsx'
import { MODEL_CARD } from '../modelCard.js'
const pct = (v) => `${(v * 100).toFixed(1)}%`

export default function Welcome({ onLogin, onRegister }) {
  return (
    <div className="page welcome">
      <header className="topbar">
        <span className="brand">
          <img src="/favicon.svg" alt="" width="28" height="28" />
          MediAI
        </span>
        <nav className="topbar-actions">
          <button type="button" className="btn btn-quiet" onClick={onLogin}>
            Sign in
          </button>
          <button type="button" className="btn btn-primary" onClick={onRegister}>
            Create account
          </button>
        </nav>
      </header>

      <main>
        <section className="hero">
          <div className="hero-copy">
            <h1>A second look at brain MRI, with the evidence on screen.</h1>
            <p className="lede">
              Upload one MRI slice. MediAI classifies it as glioma, meningioma, pituitary tumour or no tumour, shows
              where the model looked with a Grad-CAM heatmap, and writes a PDF report you can attach to the case.
            </p>
            <div className="hero-actions">
              <button type="button" className="btn btn-primary btn-lg" onClick={onRegister}>
                Create a free account
              </button>
              <button type="button" className="btn btn-quiet btn-lg" onClick={onLogin}>
                I already have one
              </button>
            </div>
            <p className="fine">For education and decision support. Not a medical device and not a diagnosis.</p>
          </div>
          <Viewer
            scan="/samples/hero-scan.jpg"
            heatmap="/samples/hero-heatmap.jpg"
            meta={{ topLeft: 'Sample scan', topRight: 'Axial', bottomLeft: MODEL_CARD.heroCaption }}
          />
        </section>

        <section className="facts" aria-label="Model performance">
          <div className="fact fact-main">
            <strong>{pct(MODEL_CARD.accuracy)}</strong>
            <span>
              accuracy on {MODEL_CARD.nTest.toLocaleString()} held-out test scans that the model never saw in training
            </span>
          </div>
          <dl className="fact-classes">
            {MODEL_CARD.perClass.map((c) => (
              <div key={c.name}>
                <dt>{c.name}</dt>
                <dd>
                  {pct(c.recall)} <span>found</span>
                </dd>
              </div>
            ))}
          </dl>
        </section>

        <section className="how">
          <h2>How a scan is read</h2>
          <ol>
            <li>
              <h3>Upload a slice</h3>
              <p>A JPG or PNG of one MRI slice, plus optional patient details for the report.</p>
            </li>
            <li>
              <h3>Classify</h3>
              <p>A ResNet-50 network scores the four classes. Below 60% confidence the result is marked inconclusive.</p>
            </li>
            <li>
              <h3>Show the evidence</h3>
              <p>Grad-CAM highlights the regions that drove the prediction, so a reader can check it is looking at the lesion.</p>
            </li>
            <li>
              <h3>Report</h3>
              <p>Download a one-page PDF with the scan, heatmap, probabilities and a plain-language explanation.</p>
            </li>
          </ol>
        </section>

        <section className="limits">
          <h2>What it can't do</h2>
          <ul>
            <li>It reads a single 2D slice, not a full 3D study, and knows only the four classes above.</li>
            <li>It was trained on one public dataset; scans from other scanners or protocols may score worse.</li>
            <li>A heatmap shows where the model looked, not the tumour boundary.</li>
          </ul>
        </section>
      </main>

      <footer className="footer">
        <p>
          MediAI brain MRI screening by Kalyaan. Trained and evaluated on the public{' '}
          <a href="https://www.kaggle.com/datasets/masoudnickparvar/brain-tumor-mri-dataset" target="_blank" rel="noreferrer">
            Brain Tumor MRI Dataset
          </a>
          .
        </p>
      </footer>
    </div>
  )
}
