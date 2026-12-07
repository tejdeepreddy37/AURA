import React, { useState, useEffect } from 'react';
import { Network, CheckCircle2, AlertTriangle, Copy, Terminal, RefreshCw } from 'lucide-react';
import { AuraApi } from '../services/api';
import type { ConnectorSchema } from '../types';

export const IntegrationsView: React.FC = () => {
  const [connectors, setConnectors] = useState<ConnectorSchema[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [copiedCurl, setCopiedCurl] = useState(false);

  const fetchCatalog = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await AuraApi.getIntegrationsCatalog();
      setConnectors(res.connectors);
    } catch (err: any) {
      setError(err.message || 'Failed to load integrations catalog.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchCatalog();
  }, []);

  const getStatusBadge = (status: string) => {
    switch (status) {
      case 'CONNECTED':
        return (
          <span className="px-2.5 py-1 rounded-full text-[11px] font-extrabold bg-emerald-100 text-emerald-800 border border-emerald-200 flex items-center gap-1">
            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" /> CONNECTED
          </span>
        );
      case 'CONFIG_REQUIRED':
        return (
          <span className="px-2.5 py-1 rounded-full text-[11px] font-extrabold bg-amber-100 text-amber-800 border border-amber-200 flex items-center gap-1">
            <AlertTriangle className="w-3.5 h-3.5 text-amber-600" /> CONFIG REQUIRED
          </span>
        );
      default:
        return (
          <span className="px-2.5 py-1 rounded-full text-[11px] font-extrabold bg-slate-100 text-slate-600 border border-slate-200">
            NOT CONNECTED
          </span>
        );
    }
  };

  const sampleCurl = `curl -X POST http://127.0.0.1:8000/api/v1/integrations/webhook/ingest \\
  -H "Content-Type: application/json" \\
  -H "X-Aura-Signature: <hmac_sha256_hex_digest>" \\
  -d '{
    "event_id": "evt_99812",
    "title": "Splunk: High Error Burst on Gateway Alpha",
    "affected_service": "GATEWAY_ALPHA",
    "severity": "CRITICAL"
  }'`;

  const copyToClipboard = () => {
    navigator.clipboard.writeText(sampleCurl);
    setCopiedCurl(true);
    setTimeout(() => setCopiedCurl(false), 2000);
  };

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-6">
      {/* Top Banner */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-black tracking-tight text-slate-900 flex items-center gap-2.5">
            <Network className="w-6 h-6 text-indigo-600" />
            <span>Enterprise Integrations Catalog</span>
          </h1>
          <p className="text-xs text-slate-500 font-medium mt-1">
            Truthful connector status badges, SIEM connectors, and secure HMAC webhook alert receiver
          </p>
        </div>
        <button
          onClick={fetchCatalog}
          className="p-2.5 bg-white border border-slate-200 rounded-xl text-slate-600 hover:text-slate-900 transition cursor-pointer shadow-sm"
          title="Refresh Catalog"
        >
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
        </button>
      </div>

      {loading ? (
        <div className="p-12 text-center text-slate-500 text-xs font-medium">Loading catalog...</div>
      ) : error ? (
        <div className="p-6 bg-rose-50 border border-rose-200 rounded-2xl text-rose-700 text-xs font-medium">
          {error}
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {connectors.map((conn) => (
            <div
              key={conn.id}
              className="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-sm flex flex-col justify-between space-y-4 hover:border-indigo-200 transition"
            >
              <div className="space-y-3">
                <div className="flex items-start justify-between gap-2">
                  <span className="text-[10px] font-extrabold text-slate-400 uppercase tracking-wider">
                    {conn.category}
                  </span>
                  {getStatusBadge(conn.status)}
                </div>
                <h3 className="text-sm font-black text-slate-900">{conn.name}</h3>
                <p className="text-xs text-slate-600 font-medium leading-relaxed">{conn.description}</p>
              </div>

              <div className="pt-3 border-t border-slate-100 flex items-center justify-between">
                <span className="text-[10px] text-slate-400 font-mono">
                  {conn.config_fields.length} Config fields
                </span>
                <button
                  disabled={conn.status === 'CONNECTED'}
                  className="px-3 py-1.5 rounded-lg border border-slate-200 text-slate-700 text-xs font-bold hover:bg-slate-50 disabled:opacity-50 transition cursor-pointer"
                >
                  {conn.status === 'CONNECTED' ? 'Configured' : 'Configure'}
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Webhook Specification Panel */}
      <div className="bg-slate-900 text-slate-100 p-6 rounded-2xl border border-slate-800 shadow-xl space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Terminal className="w-5 h-5 text-indigo-400" />
            <h2 className="text-sm font-bold text-white tracking-wide">Secure HMAC-SHA256 Webhook Ingestion API</h2>
          </div>
          <button
            onClick={copyToClipboard}
            className="px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-xs font-bold text-slate-200 rounded-lg flex items-center gap-1.5 transition cursor-pointer border border-slate-700"
          >
            <Copy className="w-3.5 h-3.5 text-indigo-400" />
            <span>{copiedCurl ? 'Copied!' : 'Copy cURL'}</span>
          </button>
        </div>

        <div className="space-y-2 text-xs text-slate-300 font-medium leading-relaxed">
          <p>
            External SIEMs and alerting systems can submit security alerts directly to AURA.
            Requests must include the <code className="text-purple-300 font-mono">X-Aura-Signature</code> header computed as the HMAC-SHA256 digest of the request body.
          </p>
          <ul className="list-disc list-inside space-y-1 text-[11px] text-slate-400 font-mono">
            <li>Endpoint: POST /api/v1/integrations/webhook/ingest</li>
            <li>Payload Ceiling: Enforced 1 MB maximum payload size</li>
            <li>Idempotency: Rejects duplicate event_id keys within 24 hours</li>
          </ul>
        </div>

        <div>
          <span className="text-[10px] font-bold uppercase tracking-wider text-indigo-400 block mb-1.5">
            Sample cURL Request Template (Placeholder signature header must be computed with secret key)
          </span>
          <pre className="p-4 bg-slate-950 rounded-xl font-mono text-[11px] text-emerald-400 overflow-x-auto border border-slate-800/80">
            {sampleCurl}
          </pre>
        </div>
      </div>
    </div>
  );
};
