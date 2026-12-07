import React from 'react';
import { Activity, Layers, Users, Database, Code } from 'lucide-react';

const indicators = [
  { icon: Activity, label: 'Platform', value: 'v2.0', color: 'text-blue-600', bg: 'bg-blue-50' },
  { icon: Layers, label: 'Environment', value: 'Development', color: 'text-purple-600', bg: 'bg-purple-50' },
  { icon: Users, label: 'Agents', value: '4 Defined', color: 'text-indigo-600', bg: 'bg-indigo-50' },
  { icon: Database, label: 'Database', value: 'Configured', color: 'text-violet-600', bg: 'bg-violet-50' },
  { icon: Code, label: 'API', value: 'Configured', color: 'text-sky-600', bg: 'bg-sky-50' },
];

/* ── Crisp Vector Isometric Stack Illustration ──────────── */

const IsometricStackIllustration: React.FC = () => (
  <div className="relative w-[300px] h-[155px] flex items-center justify-center select-none shrink-0">
    <svg viewBox="0 0 320 180" className="w-full h-full drop-shadow-sm">
      <defs>
        {/* Gradients for Slab 1 (Top Slab) */}
        <linearGradient id="slab1Top" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#f3e8ff" />
          <stop offset="100%" stopColor="#e9d5ff" />
        </linearGradient>
        <linearGradient id="slab1Left" x1="0%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stopColor="#a855f7" />
          <stop offset="100%" stopColor="#9333ea" />
        </linearGradient>
        <linearGradient id="slab1Right" x1="0%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stopColor="#9333ea" />
          <stop offset="100%" stopColor="#7e22ce" />
        </linearGradient>

        {/* Gradients for Slab 2 (Middle Slab) */}
        <linearGradient id="slab2Top" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#e0e7ff" />
          <stop offset="100%" stopColor="#c7d2fe" />
        </linearGradient>
        <linearGradient id="slab2Left" x1="0%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stopColor="#818cf8" />
          <stop offset="100%" stopColor="#6366f1" />
        </linearGradient>
        <linearGradient id="slab2Right" x1="0%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stopColor="#6366f1" />
          <stop offset="100%" stopColor="#4f46e5" />
        </linearGradient>

        {/* Gradients for Slab 3 (Bottom Slab) */}
        <linearGradient id="slab3Top" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#ddd6fe" />
          <stop offset="100%" stopColor="#c4b5fd" />
        </linearGradient>
        <linearGradient id="slab3Left" x1="0%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stopColor="#6366f1" />
          <stop offset="100%" stopColor="#4338ca" />
        </linearGradient>
        <linearGradient id="slab3Right" x1="0%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stopColor="#4f46e5" />
          <stop offset="100%" stopColor="#3730a3" />
        </linearGradient>

        {/* Glowing Top Cube Gradients */}
        <linearGradient id="cubeTop" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#c084fc" />
          <stop offset="100%" stopColor="#a855f7" />
        </linearGradient>
        <linearGradient id="cubeLeft" x1="0%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stopColor="#7c3aed" />
          <stop offset="100%" stopColor="#5b21b6" />
        </linearGradient>
        <linearGradient id="cubeRight" x1="0%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stopColor="#6d28d9" />
          <stop offset="100%" stopColor="#4c1d95" />
        </linearGradient>

        {/* Spheres radial gradients */}
        <radialGradient id="sphereGrad1" cx="35%" cy="35%" r="65%">
          <stop offset="0%" stopColor="#e9d5ff" />
          <stop offset="60%" stopColor="#a855f7" />
          <stop offset="100%" stopColor="#6b21a8" />
        </radialGradient>
        <radialGradient id="sphereGrad2" cx="35%" cy="35%" r="65%">
          <stop offset="0%" stopColor="#c7d2fe" />
          <stop offset="60%" stopColor="#6366f1" />
          <stop offset="100%" stopColor="#3730a3" />
        </radialGradient>

        {/* Glow filter */}
        <filter id="purpleGlow" x="-30%" y="-30%" width="160%" height="160%">
          <feGaussianBlur stdDeviation="4" result="blur" />
          <feComposite in="SourceGraphic" in2="blur" operator="over" />
        </filter>
      </defs>

      {/* Orbital Dotted Ellipse */}
      <ellipse cx="160" cy="105" rx="110" ry="42" fill="none" stroke="#a5b4fc" strokeWidth="1.2" strokeDasharray="3 3" opacity="0.6" />

      {/* Floating 3D Spheres along orbit */}
      <circle cx="58" cy="115" r="5" fill="url(#sphereGrad2)" />
      <circle cx="78" cy="72" r="6" fill="url(#sphereGrad1)" />
      <circle cx="262" cy="74" r="6" fill="url(#sphereGrad1)" />
      <circle cx="248" cy="132" r="5" fill="url(#sphereGrad2)" />

      {/* ── Slab 3 (Bottom Layer) ── */}
      <g>
        <polygon points="160,126 215,142 160,158 105,142" fill="url(#slab3Top)" stroke="#a5b4fc" strokeWidth="0.8" />
        <polygon points="105,142 160,158 160,168 105,152" fill="url(#slab3Left)" />
        <polygon points="160,158 215,142 215,152 160,168" fill="url(#slab3Right)" />
      </g>

      {/* ── Slab 2 (Middle Layer) ── */}
      <g>
        <polygon points="160,92 210,107 160,122 110,107" fill="url(#slab2Top)" stroke="#818cf8" strokeWidth="0.8" />
        <polygon points="110,107 160,122 160,132 110,117" fill="url(#slab2Left)" />
        <polygon points="160,122 210,107 210,117 160,132" fill="url(#slab2Right)" />
      </g>

      {/* Glowing connection nodes inside slabs */}
      <circle cx="132" cy="112" r="3.5" fill="#ffffff" filter="url(#purpleGlow)" />
      <circle cx="182" cy="112" r="3.5" fill="#ffffff" filter="url(#purpleGlow)" />

      {/* ── Slab 1 (Top Layer) ── */}
      <g>
        <polygon points="160,58 202,71 160,84 118,71" fill="url(#slab1Top)" stroke="#a855f7" strokeWidth="0.8" />
        <polygon points="118,71 160,84 160,94 118,81" fill="url(#slab1Left)" />
        <polygon points="160,84 202,71 202,81 160,94" fill="url(#slab1Right)" />
      </g>

      {/* ── Top Glowing 3D Cube ── */}
      <g transform="translate(142, 28)">
        {/* Outer Glow Ellipse underneath cube */}
        <ellipse cx="18" cy="28" rx="20" ry="8" fill="#a855f7" opacity="0.4" filter="url(#purpleGlow)" />

        {/* Cube faces */}
        <polygon points="18,0 36,9 18,18 0,9" fill="url(#cubeTop)" stroke="#e9d5ff" strokeWidth="0.5" />
        <polygon points="0,9 18,18 18,34 0,25" fill="url(#cubeLeft)" />
        <polygon points="18,18 36,9 36,25 18,34" fill="url(#cubeRight)" />

        {/* Sparkle Icon on top face */}
        <path
          d="M18 4 C18 7.5 19.5 9 23 9 C19.5 9 18 10.5 18 14 C18 10.5 16.5 9 13 9 C16.5 9 18 7.5 18 4 Z"
          fill="#ffffff"
        />
      </g>

      {/* Pointer Lines to Callout Badges */}
      {/* 1. Pointer to Smarter Insights */}
      <polyline points="175,42 200,42 210,32" fill="none" stroke="#a855f7" strokeWidth="1.2" strokeDasharray="2 2" />
      <circle cx="175" cy="42" r="2.5" fill="#a855f7" />

      {/* 2. Pointer to Better Data */}
      <polyline points="110,107 85,107 75,98" fill="none" stroke="#6366f1" strokeWidth="1.2" strokeDasharray="2 2" />
      <circle cx="110" cy="107" r="2.5" fill="#6366f1" />

      {/* 3. Pointer to Real Impact */}
      <polyline points="185,148 208,148 218,140" fill="none" stroke="#8b5cf6" strokeWidth="1.2" strokeDasharray="2 2" />
      <circle cx="185" cy="148" r="2.5" fill="#8b5cf6" />
    </svg>

    {/* Crisp Overlay Callout Badges with High-contrast Legible Text */}
    {/* Top Right: Smarter Insights */}
    <div className="absolute top-[18px] right-2 bg-white/95 backdrop-blur-sm border border-purple-200 shadow-xs px-2.5 py-0.5 rounded-full flex items-center gap-1.5 text-[9.5px] font-bold text-slate-900 z-10 pointer-events-none">
      <span className="w-1.5 h-1.5 rounded-full bg-purple-600 shrink-0" />
      <span>Smarter Insights</span>
    </div>

    {/* Middle Left: Better Data */}
    <div className="absolute top-[82px] left-1 bg-white/95 backdrop-blur-sm border border-indigo-200 shadow-xs px-2.5 py-0.5 rounded-full flex items-center gap-1.5 text-[9.5px] font-bold text-slate-900 z-10 pointer-events-none">
      <span className="w-1.5 h-1.5 rounded-full bg-indigo-600 shrink-0" />
      <span>Better Data</span>
    </div>

    {/* Bottom Right: Real Impact */}
    <div className="absolute bottom-[22px] right-1 bg-white/95 backdrop-blur-sm border border-violet-200 shadow-xs px-2.5 py-0.5 rounded-full flex items-center gap-1.5 text-[9.5px] font-bold text-slate-900 z-10 pointer-events-none">
      <span className="w-1.5 h-1.5 rounded-full bg-violet-600 shrink-0" />
      <span>Real Impact</span>
    </div>
  </div>
);

/* ── Hero Panel Component ───────────────────────────────── */

export const HeroPanel: React.FC = () => {
  return (
    <div className="relative overflow-hidden bg-gradient-to-r from-blue-50/90 via-indigo-50/80 to-purple-100/70 border border-indigo-100/80 rounded-2xl p-4 md:p-5 shadow-2xs">
      {/* Top Status & Timestamp Row */}
      <div className="flex flex-wrap items-center gap-3 mb-1.5">
        <span className="inline-flex items-center gap-1.5 bg-indigo-50 text-indigo-700 border border-indigo-200/80 rounded-full px-2.5 py-0.5 text-[10.5px] font-bold shadow-2xs">
          <span className="w-2 h-2 rounded-full bg-indigo-500" />
          GOVERNED PLATFORM
        </span>
        <span className="text-[10.5px] font-medium text-slate-500">
          Governed Autonomous Operations &bull; Development Mode
        </span>
      </div>

      {/* Main Hero Body */}
      <div className="flex flex-col md:flex-row items-center justify-between gap-4">
        {/* Left Column: Headline & Subtitle */}
        <div className="flex-1 min-w-0">
          <h1 className="text-xl md:text-2xl font-extrabold text-slate-900 leading-tight mb-1.5 tracking-tight">
            AURA is{' '}
            <span className="text-transparent bg-clip-text bg-gradient-to-r from-indigo-600 via-purple-600 to-indigo-700">
              Configured &amp; Ready for Governed Demonstration
            </span>
          </h1>
          <p className="text-[11.5px] text-slate-600 max-w-xl leading-relaxed">
            All AI agents, governance controls, and simulator environments are initialized.
            Select a scenario below to launch a governed incident investigation and recovery flow.
          </p>
        </div>

        {/* Right Column: Recreated Crisp Vector Illustration & Vertical Action Labels */}
        <div className="hidden md:flex items-center gap-4 shrink-0">
          <IsometricStackIllustration />
          <div className="flex flex-col text-[8.5px] font-extrabold tracking-widest text-indigo-400/80 space-y-0.5 select-none border-l border-indigo-200/50 pl-3">
            <span>INVESTIGATE</span>
            <span>REASON</span>
            <span>RECOVER</span>
            <span>LEARN</span>
            <span>GOVERN</span>
          </div>
        </div>
      </div>

      {/* Bottom Row: 5 Indicator Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-2 mt-3">
        {indicators.map((ind) => {
          const Icon = ind.icon;
          return (
            <div
              key={ind.label}
              className="flex items-center gap-2 bg-white/90 backdrop-blur-sm border border-indigo-100/70 rounded-xl px-2.5 py-1.5 shadow-2xs transition-all hover:shadow-sm"
            >
              <div className={`w-6 h-6 rounded-lg ${ind.bg} flex items-center justify-center shrink-0`}>
                <Icon className={`w-3 h-3 ${ind.color}`} />
              </div>
              <div className="min-w-0">
                <p className="text-[8.5px] text-slate-400 font-medium truncate">
                  {ind.label}
                </p>
                <p className="text-[11px] font-bold text-slate-800 truncate">
                  {ind.value}
                </p>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
