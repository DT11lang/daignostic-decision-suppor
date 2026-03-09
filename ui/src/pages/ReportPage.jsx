import React, { useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { AlertTriangle, ChevronDown, ChevronUp, ExternalLink, Download, Eye, EyeOff, FileText, RotateCcw } from 'lucide-react'
import axios from 'axios'
import toast from 'react-hot-toast'

const API = import.meta.env.VITE_API_URL || '/api'

const PROB_COLOR = (p) => {
  if (p >= 0.7) return '#C0392B'
  if (p >= 0.4) return '#D68910'
  return '#148F77'
}

const StudyBadge = ({ type }) => {
  const colors = {
    'Meta/Systematic Review': 'bg-purple-500/20 text-purple-300',
    'RCT': 'bg-blue-500/20 text-blue-300',
    'Guideline': 'bg-green-500/20 text-green-300',
    'Cohort Study': 'bg-cyan-500/20 text-cyan-300',
    default: 'bg-white/10 text-white/40',
  }
  return (
    <span className={`text-[10px] font-mono px-1.5 py-0.5 rounded ${colors[type] || colors.default}`}>
      {type || 'Review'}
    </span>
  )
}

function FindingsCard({ findings, overlays, showOverlays, setShowOverlays }) {
  const entries = Object.entries(findings.findings || {})
  return (
    <div className="glass rounded-2xl p-6 space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="font-display text-xl text-white">Imaging Findings</h2>
        <button
          onClick={() => setShowOverlays(!showOverlays)}
          className="flex items-center gap-2 text-xs text-white/40 hover:text-white transition-colors"
        >
          {showOverlays ? <EyeOff size={13} /> : <Eye size={13} />}
          {showOverlays ? 'Hide' : 'Show'} overlays
        </button>
      </div>

      {entries.length === 0 && (
        <p className="text-sm text-white/30">No findings above detection threshold.</p>
      )}

      {entries.map(([label, f]) => (
        <div key={label} className="space-y-1">
          <div className="flex justify-between text-sm">
            <span className="text-white font-medium">{label}</span>
            <span className="font-mono text-xs" style={{ color: PROB_COLOR(f.prob) }}>
              {(f.prob * 100).toFixed(1)}%
            </span>
          </div>
          <div className="h-1.5 bg-white/5 rounded-full overflow-hidden">
            <div
              className="h-full rounded-full transition-all duration-700"
              style={{ width: `${f.prob * 100}%`, background: PROB_COLOR(f.prob) }}
            />
          </div>
          <p className="text-xs text-white/30 font-mono">
            {f.laterality} · {f.size}
          </p>
        </div>
      ))}

      {showOverlays && overlays.length > 0 && (
        <div className="mt-4 p-3 bg-white/[0.03] rounded-xl border border-white/5">
          <p className="text-xs font-mono text-white/40 mb-2">Bounding box overlays</p>
          {overlays.map(o => (
            <div key={o.overlay_id} className="flex items-center justify-between text-xs mb-1">
              <span className="text-white/60">{o.label}</span>
              <span className="font-mono text-white/30">
                [{o.coords.map(c => c.toFixed(2)).join(', ')}]
              </span>
              <span className="font-mono" style={{ color: PROB_COLOR(o.confidence) }}>
                {(o.confidence * 100).toFixed(0)}%
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

function DifferentialsCard({ differentials, citations }) {
  const [expanded, setExpanded] = useState(0)
  const [showQuotes, setShowQuotes] = useState(false)

  return (
    <div className="glass rounded-2xl p-6 space-y-3">
      <div className="flex items-center justify-between">
        <h2 className="font-display text-xl text-white">Differential Diagnoses</h2>
        <button
          onClick={() => setShowQuotes(!showQuotes)}
          className="text-xs text-white/40 hover:text-white transition-colors"
        >
          {showQuotes ? 'Hide' : 'Explain'} ranking
        </button>
      </div>

      {differentials.map((d, i) => (
        <div
          key={i}
          className={`rounded-xl border transition-all cursor-pointer ${
            expanded === i ? 'border-[#148F77]/40 bg-[#148F77]/5' : 'border-white/5 hover:border-white/10'
          }`}
          onClick={() => setExpanded(expanded === i ? -1 : i)}
        >
          <div className="flex items-center justify-between px-4 py-3">
            <div className="flex items-center gap-3">
              <span className="w-6 h-6 rounded-full bg-[#148F77]/20 text-[#148F77] text-xs font-mono flex items-center justify-center">
                {d.rank}
              </span>
              <div>
                <span className="text-sm font-semibold text-white">{d.dx}</span>
                <span className="ml-2 text-xs font-mono text-white/30">{d.icd10}</span>
              </div>
            </div>
            {expanded === i ? <ChevronUp size={14} className="text-white/30" /> : <ChevronDown size={14} className="text-white/30" />}
          </div>
          {expanded === i && (
            <div className="px-4 pb-4 space-y-3">
              <p className="text-sm text-white/70 leading-relaxed">{d.rationale}</p>
              {showQuotes && d.support?.length > 0 && (
                <div className="space-y-2">
                  <p className="text-xs font-mono text-white/30 uppercase">Supporting evidence</p>
                  {d.support.map(sid => {
                    const c = citations.find(c => c.id === sid)
                    return c ? (
                      <div key={sid} className="bg-white/[0.03] rounded-lg p-3 text-xs space-y-1">
                        <p className="text-[#148F77] font-mono">[{c.id}] {c.source} {c.year}</p>
                        <p className="text-white/50 italic">"{c.quote}"</p>
                      </div>
                    ) : null
                  })}
                </div>
              )}
            </div>
          )}
        </div>
      ))}
    </div>
  )
}

function CitationsPanel({ citations }) {
  return (
    <div className="glass rounded-2xl p-6 space-y-3">
      <h2 className="font-display text-xl text-white">Evidence Citations</h2>
      {citations.map((c, i) => (
        <div key={c.id} className="border border-white/5 rounded-xl p-4 space-y-2 hover:border-white/10 transition-colors">
          <div className="flex items-start justify-between gap-2">
            <div className="flex items-center gap-2">
              <span className="text-xs font-mono text-white/30 shrink-0">[{i+1}]</span>
              <p className="text-sm text-white font-medium leading-snug">{c.title || 'Untitled'}</p>
            </div>
            {c.url && (
              <a href={c.url} target="_blank" rel="noopener noreferrer" className="shrink-0 text-white/20 hover:text-[#148F77] transition-colors">
                <ExternalLink size={13} />
              </a>
            )}
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <StudyBadge type={c.study_type} />
            {c.source && <span className="text-[11px] text-white/30">{c.source}</span>}
            {c.year && <span className="text-[11px] text-white/30">{c.year}</span>}
            {c.pmid && <span className="text-[11px] font-mono text-white/20">PMID:{c.pmid}</span>}
          </div>
          {c.quote && (
            <p className="text-xs text-white/40 italic border-l-2 border-[#148F77]/40 pl-3 leading-relaxed">
              "{c.quote}"
            </p>
          )}
        </div>
      ))}
    </div>
  )
}

export default function ReportPage() {
  const { state } = useLocation()
  const navigate = useNavigate()
  const [showOverlays, setShowOverlays] = useState(true)
  const [exporting, setExporting] = useState(false)

  const report = state?.report

  if (!report) {
    return (
      <div className="text-center py-24 space-y-4">
        <p className="text-white/40">No report loaded.</p>
        <button onClick={() => navigate('/analyze')} className="text-sm text-[#148F77] hover:underline">
          Start a new analysis
        </button>
      </div>
    )
  }

  const exportPdf = async () => {
    setExporting(true)
    try {
      const res = await axios.post(`${API}/export-pdf`, report, {
        responseType: 'blob',
      })
      const url = window.URL.createObjectURL(new Blob([res.data]))
      const a = document.createElement('a')
      a.href = url
      a.download = `dds_report_${report.case_id}.pdf`
      a.click()
      toast.success('PDF downloaded.')
    } catch {
      toast.error('PDF export failed.')
    } finally {
      setExporting(false)
    }
  }

  return (
    <div className="space-y-6 fade-up">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="font-display text-3xl text-white">DDS Report</h1>
          <p className="text-white/30 font-mono text-sm">Case: {report.case_id}</p>
        </div>
        <div className="flex gap-3">
          <button
            onClick={() => navigate('/analyze')}
            className="flex items-center gap-2 px-4 py-2 rounded-xl glass border border-white/10 text-sm text-white/60 hover:text-white transition-all"
          >
            <RotateCcw size={14} /> New Case
          </button>
          <button
            onClick={exportPdf}
            disabled={exporting}
            className="flex items-center gap-2 px-4 py-2 rounded-xl bg-[#1B4F72] hover:bg-[#1B4F72]/80 text-sm text-white transition-all disabled:opacity-50"
          >
            <Download size={14} /> {exporting ? 'Exporting…' : 'Export PDF'}
          </button>
        </div>
      </div>

      {/* Disclaimer */}
      <div className="flex gap-3 p-4 rounded-xl bg-[#C0392B]/10 border border-[#C0392B]/20">
        <AlertTriangle size={15} className="text-[#C0392B] shrink-0 mt-0.5" />
        <p className="text-xs text-[#C0392B]/80 leading-relaxed">{report.disclaimer}</p>
      </div>

      {/* Red flags */}
      {report.red_flags?.length > 0 && (
        <div className="glass rounded-2xl p-5 border border-[#C0392B]/20 pulse-danger">
          <h2 className="text-[#C0392B] font-semibold text-sm mb-3 flex items-center gap-2">
            <AlertTriangle size={14} /> Red Flags
          </h2>
          {report.red_flags.map((rf, i) => (
            <p key={i} className="text-sm text-white/70">• {rf}</p>
          ))}
        </div>
      )}

      {/* Main grid */}
      <div className="grid lg:grid-cols-2 gap-6">
        <FindingsCard
          findings={report.imaging_findings}
          overlays={report.overlays}
          showOverlays={showOverlays}
          setShowOverlays={setShowOverlays}
        />
        <DifferentialsCard
          differentials={report.differentials}
          citations={report.citations}
        />
      </div>

      {/* Next steps */}
      {report.next_steps?.length > 0 && (
        <div className="glass rounded-2xl p-6">
          <h2 className="font-display text-xl text-white mb-4">Next Steps</h2>
          <div className="grid md:grid-cols-2 gap-2">
            {report.next_steps.map((ns, i) => (
              <div key={i} className="flex items-start gap-2 text-sm text-white/60">
                <span className="text-[#148F77] font-mono shrink-0">{i+1}.</span>
                {ns}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Citations */}
      <CitationsPanel citations={report.citations} />

      {/* Groundedness note */}
      {report.groundedness_note && (
        <div className="flex gap-3 p-4 rounded-xl bg-yellow-500/10 border border-yellow-500/20">
          <AlertTriangle size={14} className="text-yellow-400 shrink-0 mt-0.5" />
          <p className="text-xs text-yellow-400/80">{report.groundedness_note}</p>
        </div>
      )}

      {/* Agent traces */}
      <details className="glass rounded-2xl">
        <summary className="px-6 py-4 text-sm font-mono text-white/30 cursor-pointer hover:text-white/50 flex items-center gap-2">
          <FileText size={13} /> Agent Trace Log ({report.agent_traces?.length || 0} steps)
        </summary>
        <div className="px-6 pb-6 space-y-2">
          {report.agent_traces?.map((t, i) => (
            <div key={i} className="bg-white/[0.02] rounded-lg p-3 font-mono text-xs">
              <span className="text-[#148F77]">{t.agent}</span>
              <span className="text-white/20 ml-2">{JSON.stringify(
                Object.fromEntries(Object.entries(t).filter(([k]) => !['agent','timestamp'].includes(k))),
                null, 0
              ).slice(0,200)}</span>
            </div>
          ))}
        </div>
      </details>
    </div>
  )
}
