import React, { useState, useCallback } from 'react'
import { useNavigate } from 'react-router-dom'
import { useDropzone } from 'react-dropzone'
import { Upload, X, AlertTriangle, Loader2, Send } from 'lucide-react'
import toast from 'react-hot-toast'
import axios from 'axios'

const API = import.meta.env.VITE_API_URL || '/api'

const Field = ({ label, children, hint }) => (
  <div className="space-y-1">
    <label className="text-xs font-mono text-white/50 uppercase tracking-wider">{label}</label>
    {children}
    {hint && <p className="text-[11px] text-white/30">{hint}</p>}
  </div>
)

const Input = (props) => (
  <input
    {...props}
    className="w-full bg-white/5 border border-white/10 rounded-lg px-3 py-2 text-sm text-white placeholder-white/20 focus:outline-none focus:border-[#148F77]/60 transition-colors"
  />
)

const Textarea = (props) => (
  <textarea
    {...props}
    className="w-full bg-white/5 border border-white/10 rounded-lg px-3 py-2 text-sm text-white placeholder-white/20 focus:outline-none focus:border-[#148F77]/60 resize-none transition-colors"
  />
)

export default function AnalyzePage() {
  const navigate = useNavigate()
  const [file, setFile] = useState(null)
  const [preview, setPreview] = useState(null)
  const [loading, setLoading] = useState(false)
  const [form, setForm] = useState({
    age: '', sex: 'M', chief_complaint: '', hpi: '', pmh: '',
    meds: '', allergies: '', bp: '', hr: '', rr: '', spo2: '', temp: '',
    labs_json: '',
    recency_years: 5, max_citations: 8,
  })

  const onDrop = useCallback((accepted, rejected) => {
    if (rejected.length) { toast.error('Unsupported file type.'); return }
    const f = accepted[0]
    setFile(f)
    if (f.type.startsWith('image/')) {
      const url = URL.createObjectURL(f)
      setPreview(url)
    } else {
      setPreview(null)
    }
  }, [])

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: { 'image/png': [], 'image/jpeg': [], 'application/dicom': [], '': ['.dcm'] },
    maxFiles: 1,
  })

  const set = (key) => (e) => setForm(f => ({ ...f, [key]: e.target.value }))

  const handleSubmit = async () => {
    if (!form.chief_complaint && !file) {
      toast.error('Please provide at least a chief complaint or image.')
      return
    }
    setLoading(true)

    const fd = new FormData()
    const caseId = `case_${Date.now()}`
    fd.append('case_id', caseId)
    Object.entries(form).forEach(([k, v]) => { if (v !== '') fd.append(k, v) })
    if (file) fd.append('image', file)

    try {
      const res = await axios.post(`${API}/analyze-case`, fd, {
        headers: { 'Content-Type': 'multipart/form-data' },
        timeout: 120000,
      })
      navigate('/report', { state: { report: res.data } })
    } catch (err) {
      const msg = err.response?.data?.detail || err.message || 'Analysis failed.'
      toast.error(msg)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="max-w-5xl mx-auto space-y-8 fade-up">
      <div>
        <h1 className="font-display text-3xl text-white">New Case Analysis</h1>
        <p className="text-white/40 text-sm mt-1">Upload CXR + fill patient context to begin agentic analysis.</p>
      </div>

      <div className="grid lg:grid-cols-2 gap-8">

        {/* Left: Image upload */}
        <div className="space-y-4">
          <h2 className="text-sm font-mono text-[#148F77] uppercase tracking-wider">Imaging</h2>

          {/* De-identification warning */}
          <div className="flex gap-2 p-3 rounded-lg bg-yellow-500/10 border border-yellow-500/20">
            <AlertTriangle size={14} className="text-yellow-400 shrink-0 mt-0.5" />
            <p className="text-xs text-yellow-400/80">
              De-identification: images are processed locally only. Do not upload real patient images with PHI.
            </p>
          </div>

          <div
            {...getRootProps()}
            className={`rounded-2xl border-2 border-dashed transition-all cursor-pointer flex flex-col items-center justify-center p-8 text-center min-h-48
              ${isDragActive ? 'border-[#148F77] bg-[#148F77]/10' : 'border-white/10 hover:border-white/20 bg-white/[0.02]'}`}
          >
            <input {...getInputProps()} />
            {file ? (
              <div className="space-y-2 w-full">
                {preview && (
                  <img src={preview} alt="CXR preview" className="max-h-48 mx-auto rounded-lg object-contain" />
                )}
                <div className="flex items-center justify-between glass rounded-lg px-3 py-2">
                  <span className="text-xs text-white/60 font-mono truncate">{file.name}</span>
                  <button onClick={(e) => { e.stopPropagation(); setFile(null); setPreview(null) }}>
                    <X size={14} className="text-white/40 hover:text-white" />
                  </button>
                </div>
                {file.name.endsWith('.dcm') && (
                  <div className="glass rounded-lg p-2 text-xs text-white/40 font-mono">
                    DICOM — metadata will be previewed on report
                  </div>
                )}
              </div>
            ) : (
              <>
                <Upload size={28} className="text-white/20 mb-3" />
                <p className="text-sm text-white/40">Drop CXR here or click to browse</p>
                <p className="text-xs text-white/20 mt-1">PNG · JPEG · DICOM (.dcm)</p>
              </>
            )}
          </div>
        </div>

        {/* Right: Case form */}
        <div className="space-y-4">
          <h2 className="text-sm font-mono text-[#148F77] uppercase tracking-wider">Patient Context</h2>

          <div className="grid grid-cols-2 gap-3">
            <Field label="Age"><Input type="number" placeholder="64" value={form.age} onChange={set('age')} /></Field>
            <Field label="Sex">
              <select value={form.sex} onChange={set('sex')}
                className="w-full bg-white/5 border border-white/10 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-[#148F77]/60">
                <option value="M">Male</option>
                <option value="F">Female</option>
                <option value="Other">Other</option>
              </select>
            </Field>
          </div>

          <Field label="Chief Complaint">
            <Input placeholder="Acute dyspnea, chest pain…" value={form.chief_complaint} onChange={set('chief_complaint')} />
          </Field>

          <Field label="History of Present Illness">
            <Textarea rows={3} placeholder="Onset, severity, associated symptoms…" value={form.hpi} onChange={set('hpi')} />
          </Field>

          <Field label="Past Medical History">
            <Input placeholder="HTN, DM2, COPD…" value={form.pmh} onChange={set('pmh')} />
          </Field>

          <div className="grid grid-cols-2 gap-3">
            <Field label="Medications"><Input placeholder="metformin, lisinopril…" value={form.meds} onChange={set('meds')} /></Field>
            <Field label="Allergies"><Input placeholder="NKDA, penicillin…" value={form.allergies} onChange={set('allergies')} /></Field>
          </div>

          {/* Vitals */}
          <h3 className="text-xs font-mono text-white/40 uppercase tracking-wider pt-2">Vitals</h3>
          <div className="grid grid-cols-3 gap-2">
            <Field label="BP"><Input placeholder="120/80" value={form.bp} onChange={set('bp')} /></Field>
            <Field label="HR"><Input type="number" placeholder="88" value={form.hr} onChange={set('hr')} /></Field>
            <Field label="RR"><Input type="number" placeholder="18" value={form.rr} onChange={set('rr')} /></Field>
            <Field label="SpO₂ %"><Input type="number" placeholder="98" value={form.spo2} onChange={set('spo2')} /></Field>
            <Field label="Temp °C"><Input type="number" placeholder="37.0" value={form.temp} onChange={set('temp')} /></Field>
          </div>

          {/* Labs */}
          <Field label="Labs (JSON)" hint='e.g. {"D_dimer": 1200, "troponin": 0.03}'>
            <Textarea rows={2} placeholder='{"D_dimer": 1200, "troponin": 0.03}' value={form.labs_json} onChange={set('labs_json')} />
          </Field>

          {/* Preferences */}
          <div className="grid grid-cols-2 gap-3">
            <Field label="Recency (years)">
              <Input type="number" min={1} max={20} value={form.recency_years} onChange={set('recency_years')} />
            </Field>
            <Field label="Max Citations">
              <Input type="number" min={1} max={20} value={form.max_citations} onChange={set('max_citations')} />
            </Field>
          </div>
        </div>
      </div>

      {/* Submit */}
      <div className="flex justify-end">
        <button
          onClick={handleSubmit}
          disabled={loading}
          className="flex items-center gap-3 px-8 py-3 rounded-xl bg-[#148F77] hover:bg-[#148F77]/80 disabled:opacity-50 disabled:cursor-not-allowed text-white font-medium transition-all"
        >
          {loading ? (
            <><Loader2 size={16} className="animate-spin" /> Running agents…</>
          ) : (
            <><Send size={16} /> Analyse Case</>
          )}
        </button>
      </div>

      {loading && (
        <div className="glass rounded-2xl p-6 space-y-3">
          <p className="text-sm text-[#148F77] font-mono">Agent pipeline running…</p>
          {['Vision Agent — analysing CXR', 'Retrieval Agent — fetching PubMed evidence', 'Diagnosis Agent — synthesising report', 'Citation Verifier + Safety checks'].map((step, i) => (
            <div key={i} className="flex items-center gap-3">
              <Loader2 size={12} className="animate-spin text-white/30" />
              <span className="text-xs text-white/40">{step}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
