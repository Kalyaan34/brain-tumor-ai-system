import { useState } from 'react'

/**
 * PACS-style black viewport: corner ticks, corner metadata, Scan / Heatmap switch.
 * `scan` and `heatmap` are image URLs (object URL or data URL).
 */
export default function Viewer({ scan, heatmap, meta = {}, emptyText, defaultView = 'heatmap' }) {
  const [view, setView] = useState(defaultView)
  const showing = view === 'heatmap' && heatmap ? heatmap : scan

  return (
    <figure className="viewer">
      <div className="viewer-frame">
        <span className="tick tl" aria-hidden="true" />
        <span className="tick tr" aria-hidden="true" />
        <span className="tick bl" aria-hidden="true" />
        <span className="tick br" aria-hidden="true" />
        {meta.topLeft && <span className="vmeta tl">{meta.topLeft}</span>}
        {meta.topRight && <span className="vmeta tr">{meta.topRight}</span>}
        {meta.bottomLeft && <span className="vmeta bl">{meta.bottomLeft}</span>}
        {showing ? (
          <img src={showing} alt={view === 'heatmap' && heatmap ? 'Grad-CAM heatmap over the MRI scan' : 'Uploaded MRI scan'} />
        ) : (
          <p className="viewer-empty">{emptyText}</p>
        )}
      </div>
      {heatmap && (
        <div className="segmented" role="group" aria-label="Viewer image">
          <button type="button" aria-pressed={view === 'scan'} onClick={() => setView('scan')}>
            Scan
          </button>
          <button type="button" aria-pressed={view === 'heatmap'} onClick={() => setView('heatmap')}>
            Heatmap
          </button>
        </div>
      )}
    </figure>
  )
}
