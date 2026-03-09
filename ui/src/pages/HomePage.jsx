import React from 'react'
import { Link } from 'react-router-dom'
import { Activity, Brain, Search, Shield, FileCheck, ChevronRight, Zap } from 'lucide-react'

const agents = [
  { icon: Activity,   label: 'Vision Agent',     desc: 'TorchXRayVision CXR analysis — 14 pathology labels with overlays',      color: '#148F77' },
  { icon: Search,     label: 'Retrieval Agent',   desc: 'Hybrid BM25 + vector RAG over live PubMed E-utilities',                  color: '#1B4F72' },
  { icon: Brain,      label: 'Diagnosis Agent',   desc: 'Groq LLaMA-3 70B synthesises differentials with ICD-10 + citations',     color: '#8E44AD' },
  { icon: FileCheck,  label: 'Citation Verifier', desc: 'Validates every inline [N] reference maps to a real evidence snippet',   color: '#D68910' },
  { icon: Shield,     label: 'Safety Agent',       desc: 'PHI detection, dosing guardrails, compliance disclaimers',               color: '#C0392B' },
]

export default function HomePage() {
  return (
    <div className="space-y-16 fade-up">

      {/* Hero */}
      <section className="text-center pt-12 space-y-6">
        <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full glass text-xs font-mono text-[#148F77] border border-[#148F77]/30">
          <Zap size={12} /> Agentic · Multi-Modal · Evidence-Grounded
        </div>
        <h1 className="font-display text-5xl md:text-6xl text-white leading-tight">
          Diagnostic Decision<br />
          <span className="text-transparent bg-clip-text bg-gradient-to-r from-[#148F77] to-[#1B4F72]">
            Support System
          </span>
        </h1>
        <p className="text-white/50 max-w-xl mx-auto text-lg leading-relaxed">
          Upload a chest X-ray and patient context. A team of AI agents analyses
          imaging, retrieves live evidence, and generates a grounded clinical report.
        </p>
        <div className="flex justify-center gap-4">
          <Link
            to="/analyze"
            className="flex items-center gap-2 px-6 py-3 rounded-xl bg-[#148F77] hover:bg-[#148F77]/80 text-white font-medium transition-all"
          >
            Start Analysis <ChevronRight size={16} />
          </Link>
        </div>
      </section>

      {/* Agent pipeline */}
      <section>
        <h2 className="font-display text-2xl text-white text-center mb-8">
          Agent Pipeline
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-3 lg:grid-cols-5 gap-4">
          {agents.map(({ icon: Icon, label, desc, color }, i) => (
            <div key={i} className="glass rounded-2xl p-5 space-y-3 hover:bg-white/[0.07] transition-all">
              <div
                className="w-10 h-10 rounded-xl flex items-center justify-center"
                style={{ background: `${color}22`, border: `1px solid ${color}44` }}
              >
                <Icon size={18} style={{ color }} />
              </div>
              <div>
                <p className="text-sm font-semibold text-white">{label}</p>
                <p className="text-xs text-white/40 leading-relaxed mt-1">{desc}</p>
              </div>
              {i < agents.length - 1 && (
                <div className="hidden lg:block absolute right-0 top-1/2 text-white/20">→</div>
              )}
            </div>
          ))}
        </div>
      </section>

      {/* Features */}
      <section className="grid md:grid-cols-3 gap-6">
        {[
          { title: 'DICOM + PNG/JPEG', desc: 'Full DICOM metadata preview with de-identification warning.' },
          { title: 'Live PubMed RAG',  desc: 'ESearch → EFetch pipeline retrieves fresh abstracts at runtime.' },
          { title: 'PDF Export',       desc: 'Summary + overlays + citations + disclaimers in one document.' },
        ].map(({ title, desc }, i) => (
          <div key={i} className="glass rounded-2xl p-6 border border-white/5">
            <h3 className="text-[#148F77] font-semibold font-mono text-sm mb-2">{title}</h3>
            <p className="text-white/40 text-sm">{desc}</p>
          </div>
        ))}
      </section>
    </div>
  )
}
