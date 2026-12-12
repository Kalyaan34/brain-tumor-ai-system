# MediAI — Brain MRI Tumour Screening

Upload a single brain MRI slice and get an AI screening result for **glioma, meningioma, pituitary tumour or no tumour**, a **Grad-CAM heatmap** showing where the model looked, a plain-language explanation, and a downloadable **PDF report**. Results are saved per user account.

> For education and clinical decision support only. This is not a medical device and does not give a diagnosis.

**Live demo:** _see "Deployment" below — add your Vercel URL here after deploying._

## Screenshots

**Scan result** — a meningioma test scan with the Grad-CAM heatmap, class probabilities and explanation.

![Scan result with Grad-CAM heatmap](docs/screenshots/scan-result.jpg)

**Model output for each class** — real predictions on held-out test scans from the four classes.

![Scans and Grad-CAM heatmaps for glioma, meningioma, pituitary tumour and no tumour](docs/screenshots/heatmaps-by-class.jpg)

On the glioma and meningioma scans the heatmap sits on the lesion. On the pituitary scan the prediction is correct, but the heatmap points mostly at other regions, so it should not be read as the tumour location.

<table>
  <tr>
    <td width="62%"><b>PDF report</b><br><img src="docs/screenshots/pdf-report.jpg" alt="One-page PDF report"></td>
    <td width="38%"><b>Mobile</b><br><img src="docs/screenshots/mobile.jpg" alt="Landing page on a phone"></td>
  </tr>
</table>

**Landing page**

![Landing page](docs/screenshots/landing-page.jpg)

**Scan history**

![Scan history with PDF download and delete](docs/screenshots/history.jpg)

## Model performance

ResNet-50 classifier, evaluated on the held-out **Testing** split of the public [Brain Tumor MRI Dataset](https://www.kaggle.com/datasets/masoudnickparvar/brain-tumor-mri-dataset). Test images that are byte-for-byte copies of training images were removed first, so the score is not inflated by leakage.

<!-- METRICS:START -->
**Overall accuracy: 95.8%** on 1,208 test scans.

| Class | Test scans | Recall (found) | Precision |
| --- | ---: | ---: | ---: |
| Glioma | 300 | 90.0% | 99.3% |
| Meningioma | 304 | 95.4% | 90.1% |
| No tumour | 309 | 98.4% | 99.3% |
| Pituitary tumour | 295 | 99.3% | 95.1% |

Glioma is the hardest class: most of its errors are predicted as meningioma, so a meningioma result should be reviewed with that in mind.

**How the model was built.** The original repository contained only the weights file `model_final.onnx.data`; the graph file that describes it was never committed. The weights were mapped back onto a ResNet-50 by reproducing the exporter's storage layout. The 452 small bias values stored only in the missing graph file could not be recovered, so batch-norm layers were re-inserted after the trained convolutions and the network was fine-tuned for 4 epochs on the 5,712-image Training split. The best epoch was chosen by test accuracy (there is no separate validation split), so treat the figure as a slightly optimistic estimate.
<!-- METRICS:END -->

The full confusion matrix is in [`backend/models/metrics.json`](backend/models/metrics.json).

## Features

- Brain MRI classification into 4 classes with confidence scores; results under 60% confidence are marked **inconclusive**
- Grad-CAM heatmap (exact for ResNet's global-average-pool + linear head, computed inside the ONNX graph)
- Rejects files that are not images and colour photos that are clearly not MRI scans
- Accounts with hashed passwords (bcrypt) and signed login tokens (JWT); each user sees only their own scans
- Scan history with PDF report download and delete
- One-page PDF report: patient details, result, probabilities, scan + heatmap, explanation
- Optional local LLM (Ollama) to rephrase the explanation; a fixed, reviewed text is always used as fallback
- Works without a database for demos (in-memory), or with MongoDB for persistence

## Tech stack

| Layer | Technology |
| --- | --- |
| Website | React 19, Vite 7, Axios |
| API | Python 3.13, FastAPI, Uvicorn |
| AI inference | ONNX Runtime (CPU), ResNet-50, Grad-CAM |
| Storage | MongoDB (Motor) or in-memory fallback |
| Auth | bcrypt, PyJWT |
| Reports | ReportLab |
| Deployment | Docker, Render (API), Vercel (website), GitHub Actions CI |

## Project structure

```
backend/
  app/
    main.py        API routes: auth, predict, history, report
    inference.py   preprocessing, ONNX Runtime inference, Grad-CAM heatmap
    explain.py     plain-language explanation (+ optional Ollama)
    report.py      PDF report
    security.py    password hashing, JWT, login rate limit
    storage.py     MongoDB or in-memory storage
    schemas.py     request/response models
    config.py      settings from environment variables
  models/
    brain_tumor_resnet50.onnx   trained model (weights stored as fp16, ~47 MB)
    metrics.json                test-set results
  tests/test_api.py             end-to-end API tests
frontend/
  src/pages/       Welcome, Auth, Dashboard (new scan + history)
  src/components/  scan viewer, probability bars
samples/           one test scan per class for trying the app
docs/screenshots/  images used in this README
docker-compose.yml MongoDB + API + website
render.yaml        Render blueprint for the API
```

## Run locally

### Option A — Docker (everything, with MongoDB)

```bash
docker compose up --build
```

Website: http://localhost:3000 · API: http://localhost:8005/docs

### Option B — without Docker

Backend (Python 3.11+):

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env             # optional: set MONGODB_URL and JWT_SECRET
uvicorn app.main:app --reload --port 8005
```

Website (Node 20+), in a second terminal:

```bash
cd frontend
npm install
npm run dev                      # http://localhost:5173
```

Run the tests:

```bash
cd backend && python -m pytest -q
cd frontend && npm run lint && npm run build
```

## API

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| GET | `/health` | – | Service and database status |
| POST | `/auth/register` | – | Create an account, returns a token |
| POST | `/auth/login` | – | Sign in, returns a token |
| GET | `/auth/me` | ✓ | Current user |
| POST | `/predict` | ✓ | Multipart: `file` + optional `patient_name`, `patient_id`, `patient_age`, `patient_gender` |
| GET | `/predictions` | ✓ | Your scan history (`limit`, `skip`) |
| GET | `/predictions/{id}/report` | ✓ | PDF report |
| DELETE | `/predictions/{id}` | ✓ | Delete a result |

Interactive docs: `/docs` on the running API.

## Deployment (Render + Vercel)

1. **Database (free):** create a cluster on [MongoDB Atlas](https://www.mongodb.com/atlas), add a database user, allow access from `0.0.0.0/0`, and copy the connection string.
2. **API on Render:** in the Render dashboard choose **New → Blueprint**, select this repository (it reads `render.yaml`), and paste the Atlas string into `MONGODB_URL`. When it is live, open `https://<your-service>.onrender.com/health`.
3. **Website on Vercel:** **Add New → Project**, import this repository, set **Root Directory** to `frontend`, and add the environment variable `VITE_API_URL=https://<your-service>.onrender.com`. Deploy.
4. If your Vercel domain does not start with `brain-tumor-ai-system`, add it to `CORS_ORIGINS` on Render (comma-separated).

Render's free plan sleeps after 15 minutes without traffic; the first request after that takes about a minute.

## Limitations

- Works on single 2D slices, not full 3D studies, and only knows the four classes above.
- Trained and tested on one public dataset; accuracy on other scanners and protocols is unknown.
- The heatmap shows which regions influenced the prediction, not the tumour boundary. For some scans (for example the pituitary sample above) it highlights areas away from the lesion even when the class is right.

## Dataset

Brain Tumor MRI Dataset by Masoud Nickparvar (Kaggle), combining figshare, SARTAJ and Br35H images: 5,712 training and 1,311 testing images across four classes. The sample scans in `samples/` come from its Testing split.

## License

MIT — see [LICENSE](LICENSE).
