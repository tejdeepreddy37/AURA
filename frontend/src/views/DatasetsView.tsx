import React, { useState, useEffect } from 'react';
import {
  Upload,
  FileSpreadsheet,
  AlertTriangle,
  RefreshCw,
  ArrowRight,
  GitBranch,
  Search,
  Wand2,
  CheckCircle2,
  Database,
  Trash2,
  Activity,
  Sparkles,
  Target,
  ShieldCheck,
  Compass,
  Layers,
} from 'lucide-react';
import { AuraApi } from '../services/api';
import type {
  DatasetListItem,
  DatasetDetail,
  CleaningRecipeItem,
  CleaningPreviewResponse,
} from '../types';

interface DatasetsViewProps {
  onNavigate: (view: string, id?: string) => void;
  initialTab?: 'datasets' | 'intelligence' | 'profiling' | 'cleaning' | 'lineage';
}

export const DatasetsView: React.FC<DatasetsViewProps> = ({ onNavigate, initialTab = 'datasets' }) => {
  const [activeTab, setActiveTab] = useState<'datasets' | 'intelligence' | 'profiling' | 'cleaning' | 'lineage'>(initialTab);
  const [datasets, setDatasets] = useState<DatasetListItem[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [selectedDataset, setSelectedDataset] = useState<DatasetDetail | null>(null);
  const [previewLoading, setPreviewLoading] = useState<boolean>(false);

  // Upload Form State
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [uploadName, setUploadName] = useState<string>('');
  const [uploading, setUploading] = useState<boolean>(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState<string>('');

  // Cleaning Recipe State (Integrated from CleaningView)
  const [recipes, setRecipes] = useState<CleaningRecipeItem[]>([
    { action: 'remove_duplicates' },
  ]);
  const [cleaningPreview, setCleaningPreview] = useState<CleaningPreviewResponse | null>(null);
  const [previewingCleaning, setPreviewingCleaning] = useState<boolean>(false);
  const [applyingCleaning, setApplyingCleaning] = useState<boolean>(false);
  const [applySuccess, setApplySuccess] = useState<string | null>(null);

  useEffect(() => {
    loadDatasets();
  }, []);

  const loadDatasets = async () => {
    setLoading(true);
    try {
      const list = await AuraApi.listDatasets();
      setDatasets(list);
      if (list.length > 0 && !selectedDataset) {
        handleViewPreview(list[0].id);
      }
    } catch (err) {
      console.error('Failed to load datasets:', err);
    } finally {
      setLoading(false);
    }
  };

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!uploadFile) return;

    setUploading(true);
    setUploadError(null);
    try {
      const res = await AuraApi.uploadDataset(uploadFile, uploadName || undefined);
      setUploadFile(null);
      setUploadName('');
      await loadDatasets();
      const newId = res.id || res.dataset_id;
      if (newId) {
        await handleViewPreview(newId);
      } else {
        setSelectedDataset(res);
      }
    } catch (err: any) {
      setUploadError(err.message || 'Failed to upload dataset');
    } finally {
      setUploading(false);
    }
  };

  const handleViewPreview = async (datasetId: string, versionNumber?: number) => {
    setPreviewLoading(true);
    try {
      const detail = await AuraApi.getDatasetDetail(datasetId, versionNumber);
      setSelectedDataset(detail);
      setCleaningPreview(null);
      setApplySuccess(null);

      // Auto-suggest initial recipes based on profiling
      const initRecipe: CleaningRecipeItem[] = [];
      if (detail?.profile?.duplicate_rows && detail.profile.duplicate_rows > 0) {
        initRecipe.push({ action: 'remove_duplicates' });
      }
      for (const col of detail?.profile?.columns || []) {
        if (col.missing_count > 0) {
          const strat = col.semantic_type === 'FLOAT' || col.semantic_type === 'INTEGER' ? 'median' : 'mode';
          initRecipe.push({ action: 'impute_missing', column: col.name, strategy: strat });
        }
      }
      if (initRecipe.length > 0) {
        setRecipes(initRecipe);
      }
    } catch (err) {
      console.error('Failed to load dataset details:', err);
    } finally {
      setPreviewLoading(false);
    }
  };

  const handleAddRecipeStep = (action: 'remove_duplicates' | 'impute_missing' | 'cap_outliers') => {
    if (!selectedDataset) return;
    const defaultCol = selectedDataset?.profile?.columns?.[0]?.name || '';
    if (action === 'remove_duplicates') {
      setRecipes([...recipes, { action: 'remove_duplicates' }]);
    } else if (action === 'impute_missing') {
      setRecipes([...recipes, { action: 'impute_missing', column: defaultCol, strategy: 'median' }]);
    } else {
      setRecipes([...recipes, { action: 'cap_outliers', column: defaultCol }]);
    }
  };

  const handleRemoveRecipeStep = (index: number) => {
    setRecipes(recipes.filter((_, i) => i !== index));
  };

  const handlePreviewCleaning = async () => {
    if (!selectedDataset?.id || recipes.length === 0) return;
    setPreviewingCleaning(true);
    setApplySuccess(null);
    try {
      const res = await AuraApi.previewCleaning(selectedDataset.id, recipes);
      setCleaningPreview(res);
    } catch (err) {
      console.error('Failed to preview cleaning:', err);
    } finally {
      setPreviewingCleaning(false);
    }
  };

  const handleApplyCleaning = async () => {
    if (!selectedDataset?.id || recipes.length === 0) return;
    setApplyingCleaning(true);
    try {
      const updated = await AuraApi.applyCleaning(
        selectedDataset.id,
        recipes,
        `Cleaned via AURA Data Intelligence: ${recipes.length} transformations`
      );
      setSelectedDataset(updated);
      setApplySuccess(`Successfully created Version ${updated.current_version_number}!`);
      setCleaningPreview(null);
      await loadDatasets();
    } catch (err) {
      console.error('Failed to apply cleaning:', err);
    } finally {
      setApplyingCleaning(false);
    }
  };

  const filteredDatasets = datasets.filter((d) =>
    d.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
    d.filename.toLowerCase().includes(searchQuery.toLowerCase())
  );

  const hasTenureOutlier = selectedDataset?.profile?.columns?.some(
    (c) => c.name === 'tenure_months' && (Number(c.max_value) || 0) >= 900
  );

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      {/* Top Banner & Pipeline Header */}
      <div className="bg-white border border-[#E6DFF5] rounded-3xl p-6 shadow-2xs flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <span className="px-2.5 py-0.5 text-[10px] font-extrabold bg-[#EDE5FF] text-[#5B35B5] rounded-full uppercase tracking-wider">
              Data Workspace
            </span>
            <span className="text-xs text-[#62577C] font-medium">End-to-End Lineage &amp; Immutability</span>
          </div>
          <h1 className="text-xl font-black text-[#24213A] mt-1">
            Data Catalogue, Profiling &amp; Quality
          </h1>
          <p className="text-xs text-[#62577C] mt-0.5">
            Ingestion &bull; Versioning &bull; Profiling &bull; Cleaning &bull; Lineage &bull; Investigation Readiness
          </p>
        </div>

        {/* Tab Switcher */}
        <div className="flex flex-wrap items-center gap-1.5 bg-[#F6F3FF] border border-[#E6DFF5] p-1 rounded-2xl">
          <button
            onClick={() => setActiveTab('datasets')}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold transition cursor-pointer ${
              activeTab === 'datasets'
                ? 'bg-white text-slate-900 shadow-sm'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Database className="w-3.5 h-3.5 text-indigo-600" />
            <span>Catalogue &amp; Ingestion</span>
          </button>

          <button
            onClick={() => setActiveTab('intelligence')}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold transition cursor-pointer ${
              activeTab === 'intelligence'
                ? 'bg-white text-slate-900 shadow-sm'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Sparkles className="w-3.5 h-3.5 text-indigo-600" />
            <span>Dataset Intelligence</span>
          </button>

          <button
            onClick={() => setActiveTab('profiling')}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold transition cursor-pointer ${
              activeTab === 'profiling'
                ? 'bg-white text-slate-900 shadow-sm'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Activity className="w-3.5 h-3.5 text-indigo-600" />
            <span>Quality Profiling</span>
          </button>

          <button
            onClick={() => setActiveTab('cleaning')}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold transition cursor-pointer ${
              activeTab === 'cleaning'
                ? 'bg-white text-slate-900 shadow-sm'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Wand2 className="w-3.5 h-3.5 text-indigo-600" />
            <span>Cleaning &amp; Recipes</span>
          </button>

          <button
            onClick={() => setActiveTab('lineage')}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold transition cursor-pointer ${
              activeTab === 'lineage'
                ? 'bg-white text-slate-900 shadow-sm'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <GitBranch className="w-3.5 h-3.5 text-indigo-600" />
            <span>Versions &amp; Lineage</span>
          </button>
        </div>
      </div>

      {/* Pipeline Status Indicator */}
      <div className="bg-white border border-slate-200/80 rounded-2xl p-4 shadow-sm">
        <div className="flex items-center justify-between text-xs text-slate-500 overflow-x-auto pb-1 gap-2">
          <div className="flex items-center gap-2 font-semibold text-slate-800">
            <span className="w-5 h-5 rounded-full bg-indigo-100 text-indigo-700 font-bold flex items-center justify-center text-[10px]">1</span>
            <span>Ingestion</span>
          </div>
          <ArrowRight className="w-3.5 h-3.5 text-slate-300 shrink-0" />
          <div className="flex items-center gap-2 font-semibold text-slate-800">
            <span className="w-5 h-5 rounded-full bg-indigo-100 text-indigo-700 font-bold flex items-center justify-center text-[10px]">2</span>
            <span>Versioning</span>
          </div>
          <ArrowRight className="w-3.5 h-3.5 text-slate-300 shrink-0" />
          <div className="flex items-center gap-2 font-semibold text-slate-800">
            <span className="w-5 h-5 rounded-full bg-indigo-100 text-indigo-700 font-bold flex items-center justify-center text-[10px]">3</span>
            <span>Profiling</span>
          </div>
          <ArrowRight className="w-3.5 h-3.5 text-slate-300 shrink-0" />
          <div className="flex items-center gap-2 font-semibold text-slate-800">
            <span className="w-5 h-5 rounded-full bg-indigo-100 text-indigo-700 font-bold flex items-center justify-center text-[10px]">4</span>
            <span>Cleaning</span>
          </div>
          <ArrowRight className="w-3.5 h-3.5 text-slate-300 shrink-0" />
          <div className="flex items-center gap-2 font-semibold text-slate-800">
            <span className="w-5 h-5 rounded-full bg-indigo-100 text-indigo-700 font-bold flex items-center justify-center text-[10px]">5</span>
            <span>Lineage</span>
          </div>
          <ArrowRight className="w-3.5 h-3.5 text-slate-300 shrink-0" />
          <div className="flex items-center gap-2 font-semibold text-emerald-700">
            <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
            <span>Investigation Ready</span>
          </div>
        </div>
      </div>

      {/* Main Workspace Layout */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left Column (4 cols): Dataset Selector & Upload */}
        <div className="lg:col-span-4 space-y-4">
          {/* Upload Card */}
          <div className="bg-white border border-slate-200/80 rounded-2xl p-4 shadow-sm">
            <h3 className="text-xs font-bold text-slate-900 mb-2.5 flex items-center gap-2">
              <Upload className="w-4 h-4 text-indigo-600" />
              Upload New Dataset
            </h3>

            <form onSubmit={handleUpload} className="space-y-3">
              <div>
                <label className="text-[11px] font-bold text-slate-700">Dataset Name (Optional)</label>
                <input
                  type="text"
                  placeholder="e.g. Q3 Sales Records"
                  value={uploadName}
                  onChange={(e) => setUploadName(e.target.value)}
                  className="w-full mt-1 bg-slate-50 border border-slate-200 rounded-xl px-3 py-1.5 text-xs font-medium text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
                />
              </div>

              <div className="border border-dashed border-slate-300 rounded-xl p-3 text-center bg-slate-50/60 hover:bg-slate-50 transition">
                <input
                  type="file"
                  id="csv_upload_input"
                  accept=".csv,.xlsx,.xls"
                  onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
                  className="hidden"
                />
                <label htmlFor="csv_upload_input" className="cursor-pointer block space-y-1">
                  <FileSpreadsheet className="w-6 h-6 text-slate-400 mx-auto" />
                  <span className="text-xs font-semibold text-indigo-600 hover:text-indigo-700 block">
                    {uploadFile ? uploadFile.name : 'Select CSV or Excel file'}
                  </span>
                  <span className="text-[10px] text-slate-400 block">Up to 50MB</span>
                </label>
              </div>

              {uploadError && (
                <div className="text-[11px] text-rose-600 bg-rose-50 border border-rose-200 rounded-lg p-2">
                  {uploadError}
                </div>
              )}

              <button
                type="submit"
                disabled={!uploadFile || uploading}
                className="w-full py-2 bg-indigo-600 hover:bg-indigo-700 disabled:opacity-50 text-white rounded-xl text-xs font-semibold shadow-sm transition cursor-pointer"
              >
                {uploading ? 'Processing Ingestion...' : 'Ingest & Compute Profile'}
              </button>
            </form>
          </div>

          {/* Dataset Catalogue List */}
          <div className="bg-white border border-slate-200/80 rounded-2xl p-4 shadow-sm space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400">
                Datasets ({datasets.length})
              </h3>
              <button
                onClick={loadDatasets}
                className="text-slate-400 hover:text-slate-600 p-1"
                title="Refresh datasets"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
              </button>
            </div>

            <div className="relative">
              <Search className="w-3.5 h-3.5 absolute left-3 top-2.5 text-slate-400" />
              <input
                type="text"
                placeholder="Search datasets..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="w-full pl-9 pr-3 py-1.5 bg-slate-50 border border-slate-200 rounded-xl text-xs font-medium focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
              />
            </div>

            <div className="space-y-2 max-h-[420px] overflow-y-auto">
              {filteredDatasets.map((d) => {
                const isSelected = selectedDataset?.id === d.id;
                return (
                  <div
                    key={d.id}
                    onClick={() => handleViewPreview(d.id)}
                    className={`p-3 rounded-xl border text-xs cursor-pointer transition ${
                      isSelected
                        ? 'bg-indigo-50/70 border-indigo-300 shadow-sm'
                        : 'bg-white border-slate-200 hover:border-slate-300'
                    }`}
                  >
                    <div className="flex items-center justify-between font-bold text-slate-900">
                      <span className="truncate max-w-[160px]">{d.name}</span>
                      <span className="text-[10px] px-1.5 py-0.5 rounded font-extrabold bg-slate-100 text-slate-600">
                        {d.file_format.toUpperCase()}
                      </span>
                    </div>

                    <div className="flex items-center gap-2 mt-2 text-[11px] text-slate-500 flex-wrap">
                      <span>
                        {d.is_partial_dataset && d.available_row_count !== undefined
                          ? `${d.available_row_count.toLocaleString()} / ${(d.row_count ?? 0).toLocaleString()} rows`
                          : `${(d.row_count ?? 0).toLocaleString()} rows`}
                      </span>
                      <span>&bull;</span>
                      <span>{d.column_count ?? 0} cols</span>
                      <span>&bull;</span>
                      <span className="text-emerald-600 font-semibold">{d.quality_score_pct ?? 100}% health</span>
                      {d.is_partial_dataset && (
                        <span className="text-[10px] px-1.5 py-0.5 rounded font-bold bg-amber-100 text-amber-800 border border-amber-200">
                          PARTIAL
                        </span>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>

        {/* Right Column (8 cols): Selected Dataset Detail across tabs */}
        <div className="lg:col-span-8 space-y-6">
          {previewLoading ? (
            <div className="bg-white border border-slate-200/80 rounded-2xl p-16 text-center text-slate-400 flex items-center justify-center gap-2">
              <RefreshCw className="w-5 h-5 animate-spin text-indigo-600" />
              <span className="text-sm font-semibold">Loading Dataset Details...</span>
            </div>
          ) : selectedDataset ? (
            <>
              {/* Selected Dataset Summary Header */}
              <div className="bg-white border border-slate-200/80 rounded-2xl p-5 shadow-sm">
                <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 pb-4 border-b border-slate-100">
                  <div>
                    <div className="flex items-center gap-2">
                      <h2 className="text-base font-bold text-slate-900">{selectedDataset.name}</h2>
                      <span className="px-2 py-0.5 text-[10px] font-bold bg-indigo-50 text-indigo-700 rounded border border-indigo-200">
                        Version {selectedDataset.current_version_number || 1}
                      </span>
                    </div>
                    <p className="text-xs text-slate-500 font-mono mt-0.5">{selectedDataset.filename}</p>
                  </div>

                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => onNavigate('dashboard')}
                      className="px-3 py-1.5 bg-indigo-600 text-white rounded-xl text-xs font-semibold hover:bg-indigo-700 shadow-sm flex items-center gap-1.5 cursor-pointer"
                    >
                      <span>Explore in Canvas</span>
                      <ArrowRight className="w-3.5 h-3.5" />
                    </button>
                    <button
                      onClick={() => onNavigate('investigation')}
                      className="px-3 py-1.5 bg-slate-100 text-slate-700 hover:bg-slate-200 rounded-xl text-xs font-semibold cursor-pointer"
                    >
                      Start Investigation
                    </button>
                  </div>
                </div>

                {/* Hygiene & Immutability Notice */}
                {hasTenureOutlier && (
                  <div className="mt-3 p-3 rounded-xl bg-amber-50/70 border border-amber-200 text-xs text-amber-900 flex items-center gap-2">
                    <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0" />
                    <span>
                      <strong>Intentional Anomaly Preserved:</strong> Record with <code>tenure_months = 999</code> is strictly preserved byte-for-byte in database storage without mutation.
                    </span>
                  </div>
                )}
              </div>

              {/* TAB: Universal Dataset Intelligence */}
              {activeTab === 'intelligence' && (() => {
                const intel = selectedDataset.intelligence || selectedDataset.dataset_intelligence || (selectedDataset.profile as any)?.dataset_intelligence;
                const variables = intel?.variables || [];
                const capabilities = intel?.capability_map ? Object.values(intel.capability_map) : [];
                const opportunities = intel?.opportunities || [];
                const quality = intel?.data_quality;
                const struct = intel?.structural_summary;

                return (
                  <div className="space-y-6">
                    {/* 1. Executive Intelligence Overview */}
                    <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                      {/* Target Candidate Card */}
                      <div className="bg-white border border-slate-200/80 rounded-2xl p-4 shadow-sm flex flex-col justify-between">
                        <div>
                          <div className="flex items-center justify-between mb-2">
                            <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400">Target Outcome Discovery</span>
                            <Target className="w-4 h-4 text-indigo-600" />
                          </div>
                          {intel?.primary_target_candidate ? (
                            <div className="space-y-1.5">
                              <div className="flex items-center gap-2">
                                <span className="text-sm font-bold text-slate-900">{intel.primary_target_candidate.column_name}</span>
                                <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-indigo-50 text-indigo-700 border border-indigo-200">
                                  {intel.primary_target_candidate.target_type.replace('_', ' ')}
                                </span>
                              </div>
                              <p className="text-[11px] text-slate-500">
                                {intel.primary_target_candidate.evidence?.[0] || 'Inferred as primary outcome candidate.'}
                              </p>
                              <div className="flex items-center gap-2 text-[10px] font-semibold text-slate-600 pt-1">
                                <span>Confidence: <strong className="text-emerald-700">{intel.primary_target_candidate.confidence}</strong></span>
                                <span>&bull;</span>
                                <span>Suitability: <strong>{Math.round(intel.primary_target_candidate.suitability_score * 100)}%</strong></span>
                              </div>
                            </div>
                          ) : (
                            <div className="space-y-1.5">
                              <span className="inline-block px-2 py-0.5 rounded text-[11px] font-bold bg-slate-100 text-slate-700 border border-slate-200">
                                NO_CLEAR_TARGET_IDENTIFIED
                              </span>
                              <p className="text-[11px] text-slate-500">
                                No single canonical outcome column was forced. Exploratory and unguided investigations are fully supported.
                              </p>
                            </div>
                          )}
                        </div>
                      </div>

                      {/* Structural Morphology Card */}
                      <div className="bg-white border border-slate-200/80 rounded-2xl p-4 shadow-sm flex flex-col justify-between">
                        <div>
                          <div className="flex items-center justify-between mb-2">
                            <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400">Structural Morphology</span>
                            <Layers className="w-4 h-4 text-indigo-600" />
                          </div>
                          <div className="text-xs font-bold text-slate-900 mb-1">
                            {struct?.shape_description || 'Tabular Dataset'}
                          </div>
                          <div className="grid grid-cols-2 gap-1 text-[11px] text-slate-600">
                            <div>Rows: <strong>{(struct?.row_count ?? selectedDataset.profile?.total_rows ?? 0).toLocaleString()}</strong></div>
                            <div>Columns: <strong>{(struct?.column_count ?? selectedDataset.profile?.total_columns ?? 0)}</strong></div>
                            <div>Duplicates: <strong className={(struct?.duplicate_rows ?? 0) > 0 ? 'text-amber-600' : 'text-emerald-600'}>{struct?.duplicate_rows ?? 0}</strong></div>
                            <div>Identifiers: <strong>{(struct?.identifier_columns || []).length}</strong></div>
                          </div>
                        </div>
                        {selectedDataset.dataset_completeness?.is_partial_dataset && selectedDataset.dataset_completeness.completeness_warning && (
                          <div className="mb-2 p-2 rounded-xl bg-amber-50 border border-amber-200 text-[11px] text-amber-800 font-medium">
                            {selectedDataset.dataset_completeness.completeness_warning}
                          </div>
                        )}
                        {struct?.identifier_columns && struct.identifier_columns.length > 0 && (
                          <div className="text-[10px] text-slate-500 pt-2 border-t border-slate-100 truncate">
                            Quarantined: {struct.identifier_columns.join(', ')}
                          </div>
                        )}
                      </div>

                      {/* Multidimensional Quality Health */}
                      <div className="bg-white border border-slate-200/80 rounded-2xl p-4 shadow-sm flex flex-col justify-between">
                        <div>
                          <div className="flex items-center justify-between mb-2">
                            <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400">Data Quality Audit</span>
                            <ShieldCheck className="w-4 h-4 text-emerald-600" />
                          </div>
                          <div className="flex items-baseline gap-2 mb-1.5">
                            <span className="text-lg font-extrabold text-slate-900">
                              {quality?.overall_quality_score ?? selectedDataset.profile?.quality_score_pct ?? 100}%
                            </span>
                            <span className={`text-[10px] font-bold px-1.5 py-0.5 rounded ${
                              (quality?.quality_band === 'EXCELLENT' || quality?.quality_band === 'GOOD')
                                ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                                : 'bg-amber-50 text-amber-700 border border-amber-200'
                            }`}>
                              {quality?.quality_band || 'HEALTHY'}
                            </span>
                          </div>
                          <p className="text-[11px] text-slate-500 line-clamp-2">
                            {quality?.primary_concerns?.[0] || 'No critical data hygiene issues detected.'}
                          </p>
                        </div>
                        <div className="flex flex-wrap gap-1 pt-2 border-t border-slate-100 text-[10px]">
                          {(quality?.dimensions || []).slice(0, 3).map((d: any) => (
                            <span key={d.dimension} className="px-1.5 py-0.5 bg-slate-50 rounded text-slate-600">
                              {d.dimension.toLowerCase()}: <strong>{d.score_pct}%</strong>
                            </span>
                          ))}
                        </div>
                      </div>
                    </div>

                    {/* 2. Analytical Capabilities Map */}
                    <div className="bg-white border border-slate-200/80 rounded-2xl p-5 shadow-sm space-y-3">
                      <div className="flex items-center justify-between">
                        <div>
                          <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                            <Compass className="w-4 h-4 text-indigo-600" />
                            Analytical Capabilities &amp; Readiness Map
                          </h3>
                          <p className="text-xs text-slate-500">
                            Rigorous evaluation of what statistical methods and ML algorithms this dataset can legitimately support.
                          </p>
                        </div>
                        <span className="text-xs font-bold text-slate-600 bg-slate-100 px-2 py-1 rounded-lg">
                          {capabilities.filter((c: any) => c.status === 'AVAILABLE').length} of {capabilities.length} Available
                        </span>
                      </div>

                      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5 pt-1">
                        {capabilities.map((cap: any) => {
                          const isAvail = cap.status === 'AVAILABLE';
                          const isCond = cap.status === 'CONDITIONALLY_AVAILABLE';
                          const isInsuff = cap.status === 'INSUFFICIENT_DATA';
                          return (
                            <div key={cap.capability} className="p-3 rounded-xl border border-slate-200/90 bg-slate-50/50 space-y-1.5 text-xs">
                              <div className="flex items-center justify-between gap-2">
                                <span className="font-bold text-slate-800 truncate">{cap.capability.replace(/_/g, ' ')}</span>
                                <span className={`text-[9px] font-extrabold px-1.5 py-0.5 rounded shrink-0 ${
                                  isAvail ? 'bg-emerald-100 text-emerald-800' :
                                  isCond ? 'bg-amber-100 text-amber-800' :
                                  isInsuff ? 'bg-rose-100 text-rose-800' :
                                  'bg-slate-200 text-slate-600'
                                }`}>
                                  {cap.status}
                                </span>
                              </div>
                              <p className="text-[11px] text-slate-600 line-clamp-2">{cap.reason}</p>
                              {cap.eligible_variables?.length > 0 && (
                                <div className="text-[10px] text-slate-400 truncate">
                                  Eligible: {cap.eligible_variables.slice(0, 3).join(', ')}{cap.eligible_variables.length > 3 ? '...' : ''}
                                </div>
                              )}
                            </div>
                          );
                        })}
                      </div>
                    </div>

                    {/* 3. Universal Variable Intelligence */}
                    <div className="bg-white border border-slate-200/80 rounded-2xl p-5 shadow-sm space-y-4">
                      <div className="flex items-center justify-between">
                        <div>
                          <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                            <Sparkles className="w-4 h-4 text-indigo-600" />
                            Universal Variable Intelligence
                          </h3>
                          <p className="text-xs text-slate-500">
                            Multi-evidence semantic role classifications, confidence scores, and analytical eligibility.
                          </p>
                        </div>
                        <span className="text-[11px] font-bold text-slate-500">
                          {variables.length} Variables Audited
                        </span>
                      </div>

                      <div className="overflow-x-auto border border-slate-200 rounded-xl max-h-[420px]">
                        <table className="w-full text-left text-xs">
                          <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 sticky top-0">
                            <tr>
                              <th className="px-3 py-2 font-bold whitespace-nowrap">Column</th>
                              <th className="px-3 py-2 font-bold whitespace-nowrap">Primary Semantic Role</th>
                              <th className="px-3 py-2 font-bold whitespace-nowrap">Confidence</th>
                              <th className="px-3 py-2 font-bold whitespace-nowrap">Cardinality</th>
                              <th className="px-3 py-2 font-bold whitespace-nowrap">Missing %</th>
                              <th className="px-3 py-2 font-bold whitespace-nowrap">Modeling Status</th>
                              <th className="px-3 py-2 font-bold whitespace-nowrap">Supporting Evidence</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-slate-100 text-slate-800">
                            {variables.map((v: any) => (
                              <tr key={v.name} className="hover:bg-slate-50/50">
                                <td className="px-3 py-2 font-bold text-slate-900 whitespace-nowrap">
                                  <div>{v.name}</div>
                                  <span className="text-[9px] font-normal text-slate-400">{v.physical_type} &bull; {v.inferred_type}</span>
                                </td>
                                <td className="px-3 py-2 whitespace-nowrap">
                                  <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                                    v.primary_role.includes('IDENTIFIER') ? 'bg-slate-100 text-slate-700' :
                                    v.primary_role.includes('BINARY') ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' :
                                    v.primary_role.includes('MONETARY') ? 'bg-amber-50 text-amber-700 border border-amber-200' :
                                    v.primary_role.includes('NUMERIC') ? 'bg-purple-50 text-purple-700 border border-purple-200' :
                                    v.primary_role.includes('TEMPORAL') || v.primary_role.includes('DATE') ? 'bg-cyan-50 text-cyan-700 border border-cyan-200' :
                                    'bg-indigo-50 text-indigo-700 border border-indigo-200'
                                  }`}>
                                    {v.primary_role}
                                  </span>
                                  {v.secondary_roles?.length > 0 && (
                                    <div className="text-[9px] text-slate-400 mt-0.5">
                                      + {v.secondary_roles.slice(0, 2).join(', ')}
                                    </div>
                                  )}
                                </td>
                                <td className="px-3 py-2 whitespace-nowrap">
                                  <span className={`text-[10px] font-bold ${
                                    v.confidence === 'HIGH' ? 'text-emerald-700' :
                                    v.confidence === 'MODERATE' ? 'text-blue-700' :
                                    v.confidence === 'LOW' ? 'text-amber-700' :
                                    'text-rose-700'
                                  }`}>
                                    {v.confidence} ({Math.round(v.confidence_score * 100)}%)
                                  </span>
                                </td>
                                <td className="px-3 py-2 whitespace-nowrap text-slate-700">
                                  {v.cardinality?.toLocaleString()} ({Math.round((v.unique_ratio || 0) * 100)}%)
                                </td>
                                <td className="px-3 py-2 whitespace-nowrap">
                                  <span className={v.missing_percentage > 0 ? 'text-amber-600 font-bold' : 'text-slate-400'}>
                                    {v.missing_percentage}%
                                  </span>
                                </td>
                                <td className="px-3 py-2 whitespace-nowrap">
                                  {v.is_identifier ? (
                                    <span className="text-[10px] font-semibold text-slate-500 bg-slate-100 px-1.5 py-0.5 rounded">
                                      Quarantined ID
                                    </span>
                                  ) : v.is_potential_target ? (
                                    <span className="text-[10px] font-semibold text-indigo-700 bg-indigo-50 px-1.5 py-0.5 rounded border border-indigo-200">
                                      Target Candidate
                                    </span>
                                  ) : v.is_potential_predictor ? (
                                    <span className="text-[10px] font-semibold text-emerald-700 bg-emerald-50 px-1.5 py-0.5 rounded border border-emerald-200">
                                      Predictor Feature
                                    </span>
                                  ) : (
                                    <span className="text-[10px] text-slate-400">Non-Predictor</span>
                                  )}
                                </td>
                                <td className="px-3 py-2 text-slate-600 max-w-xs truncate">
                                  {v.supporting_evidence?.[0] || '—'}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>

                    {/* 4. Data-Grounded Analytical Opportunities */}
                    {opportunities.length > 0 && (
                      <div className="bg-white border border-slate-200/80 rounded-2xl p-5 shadow-sm space-y-4">
                        <div className="flex items-center justify-between">
                          <div>
                            <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                              <Target className="w-4 h-4 text-indigo-600" />
                              Grounded Analytical Opportunities
                            </h3>
                            <p className="text-xs text-slate-500">
                              Data-supported investigation opportunities with verified mathematical pathways.
                            </p>
                          </div>
                        </div>

                        <div className="space-y-3">
                          {opportunities.map((opp: any) => (
                            <div key={opp.id} className="p-4 rounded-xl border border-slate-200 bg-slate-50/40 space-y-3">
                              <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
                                <div className="flex items-center gap-2">
                                  <span className="px-2 py-0.5 text-[10px] font-bold rounded bg-indigo-100 text-indigo-800">
                                    {opp.category.replace('_', ' ')}
                                  </span>
                                  <h4 className="text-xs font-bold text-slate-900">{opp.title}</h4>
                                </div>
                                <button
                                  onClick={() => onNavigate('investigation', opp.title)}
                                  className="px-3 py-1 bg-indigo-600 text-white rounded-lg text-xs font-semibold hover:bg-indigo-700 shadow-sm flex items-center gap-1 shrink-0 cursor-pointer"
                                >
                                  <span>Investigate in Studio</span>
                                  <ArrowRight className="w-3 h-3" />
                                </button>
                              </div>

                              <p className="text-xs text-slate-600">{opp.explanation}</p>

                              {opp.recommended_pathway?.length > 0 && (
                                <div className="p-3 bg-white rounded-lg border border-slate-200/70 text-[11px] space-y-1">
                                  <span className="font-bold text-slate-700 block">Recommended Analytical Pathway:</span>
                                  {opp.recommended_pathway.map((step: string, idx: number) => (
                                    <div key={idx} className="text-slate-600 flex items-start gap-1.5">
                                      <span className="text-indigo-600 font-bold shrink-0">&bull;</span>
                                      <span>{step}</span>
                                    </div>
                                  ))}
                                </div>
                              )}

                              {opp.limitations_and_causal_caveats?.length > 0 && (
                                <div className="p-2 bg-amber-50/60 border border-amber-200/70 rounded-lg text-[10px] text-amber-900 flex items-center gap-1.5">
                                  <AlertTriangle className="w-3.5 h-3.5 text-amber-600 shrink-0" />
                                  <span>{opp.limitations_and_causal_caveats[0]}</span>
                                </div>
                              )}
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                );
              })()}

              {/* TAB 1: Catalogue & Raw Preview Table */}
              {activeTab === 'datasets' && (
                <div className="bg-white border border-slate-200/80 rounded-2xl p-5 shadow-sm space-y-4">
                  <div className="flex items-center justify-between">
                    <div>
                      <h3 className="text-sm font-bold text-slate-900">Raw Data Preview</h3>
                      <p className="text-xs text-slate-500">
                        Showing first {(selectedDataset.preview || selectedDataset.sample_data || []).length} rows of version {selectedDataset.current_version_number || 1}
                      </p>
                    </div>
                    <span className="text-[11px] font-bold text-slate-500">
                      {(selectedDataset.profile?.columns || []).length} Columns &bull; {(selectedDataset.profile?.total_rows || 0).toLocaleString()} Rows
                    </span>
                  </div>

                  <div className="overflow-x-auto border border-slate-200 rounded-xl max-h-[380px]">
                    <table className="w-full text-left text-xs">
                      <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 sticky top-0">
                        <tr>
                          {(selectedDataset.profile?.columns || []).map((c) => (
                            <th key={c.name} className="px-3 py-2 font-bold whitespace-nowrap">
                              <div>{c.name}</div>
                              <span className="text-[9px] font-normal text-slate-400">
                                {c.semantic_type}
                              </span>
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100 text-slate-800">
                        {(selectedDataset.preview || selectedDataset.sample_data || []).map((row, idx) => (
                          <tr key={idx} className="hover:bg-slate-50/50">
                            {(selectedDataset.profile?.columns || []).map((c) => (
                              <td key={c.name} className="px-3 py-2 whitespace-nowrap text-slate-700">
                                {row[c.name] !== null && row[c.name] !== undefined
                                  ? String(row[c.name])
                                  : <span className="text-slate-300 italic">null</span>}
                              </td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              {/* TAB 2: Quality & Profiling */}
              {activeTab === 'profiling' && (
                <div className="bg-white border border-slate-200/80 rounded-2xl p-5 shadow-sm space-y-4">
                  <div className="flex items-center justify-between">
                    <div>
                      <h3 className="text-sm font-bold text-slate-900">Automated Schema &amp; Column Profiling</h3>
                      <p className="text-xs text-slate-500">
                        Quality diagnostics, cardinality, completeness, and distribution bounds
                      </p>
                    </div>
                    <span className="text-xs font-bold text-emerald-700 bg-emerald-50 px-2 py-0.5 rounded border border-emerald-200">
                      {selectedDataset.profile?.quality_score_pct ?? 100}% Health Score
                    </span>
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    {(selectedDataset.profile?.columns || []).map((col) => (
                      <div key={col.name} className="p-3 rounded-xl border border-slate-200 bg-slate-50/60 text-xs space-y-1.5">
                        <div className="flex items-center justify-between">
                          <span className="font-bold text-slate-900">{col.name}</span>
                          <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-slate-200 text-slate-700">
                            {col.semantic_type}
                          </span>
                        </div>
                        <div className="grid grid-cols-2 gap-2 text-[11px] text-slate-600 pt-1 border-t border-slate-200/60">
                          <div>Distinct: <strong>{(col.unique_count ?? 0).toLocaleString()}</strong></div>
                          <div>Missing: <strong className={col.missing_count > 0 ? 'text-amber-600' : 'text-emerald-600'}>{col.missing_count}</strong></div>
                          {col.min_value !== undefined && col.min_value !== null && (
                            <div>Min: <strong>{String(col.min_value)}</strong></div>
                          )}
                          {col.max_value !== undefined && col.max_value !== null && (
                            <div>Max: <strong className={Number(col.max_value) >= 900 ? 'text-amber-600' : ''}>{String(col.max_value)}</strong></div>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* TAB 3: Cleaning & Recipe Builder */}
              {activeTab === 'cleaning' && (
                <div className="bg-white border border-slate-200/80 rounded-2xl p-5 shadow-sm space-y-5">
                  <div className="flex items-center justify-between">
                    <div>
                      <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                        <Wand2 className="w-4 h-4 text-indigo-600" />
                        Interactive Cleaning Recipe Builder
                      </h3>
                      <p className="text-xs text-slate-500">
                        Build repeatable data transformations. Applying cleaning generates an immutable new version.
                      </p>
                    </div>
                  </div>

                  {applySuccess && (
                    <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-xl text-xs text-emerald-800 flex items-center gap-2 font-medium">
                      <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                      <span>{applySuccess}</span>
                    </div>
                  )}

                  {/* Recipe Steps */}
                  <div className="space-y-3">
                    {recipes.map((item, idx) => (
                      <div
                        key={idx}
                        className="flex items-center gap-3 p-3 bg-slate-50 border border-slate-200 rounded-xl text-xs"
                      >
                        <span className="w-5 h-5 rounded-full bg-indigo-100 text-indigo-700 font-bold flex items-center justify-center text-[10px] shrink-0">
                          {idx + 1}
                        </span>

                        <div className="flex-1 grid grid-cols-1 sm:grid-cols-3 gap-2">
                          <select
                            value={item.action}
                            onChange={(e) => {
                              const updated = [...recipes];
                              updated[idx].action = e.target.value as any;
                              setRecipes(updated);
                            }}
                            className="bg-white border border-slate-200 rounded-lg px-2.5 py-1.5 text-xs font-semibold text-slate-800"
                          >
                            <option value="remove_duplicates">Remove Duplicate Rows</option>
                            <option value="impute_missing">Impute Missing Values</option>
                            <option value="cap_outliers">Cap Outliers (IQR 1.5x)</option>
                          </select>

                          {item.action !== 'remove_duplicates' && (
                            <select
                              value={item.column || ''}
                              onChange={(e) => {
                                const updated = [...recipes];
                                updated[idx].column = e.target.value;
                                setRecipes(updated);
                              }}
                              className="bg-white border border-slate-200 rounded-lg px-2.5 py-1.5 text-xs font-semibold text-slate-800"
                            >
                              {(selectedDataset.profile?.columns || []).map((c) => (
                                <option key={c.name} value={c.name}>
                                  Column: {c.name}
                                </option>
                              ))}
                            </select>
                          )}

                          {item.action === 'impute_missing' && (
                            <select
                              value={item.strategy || 'median'}
                              onChange={(e) => {
                                const updated = [...recipes];
                                updated[idx].strategy = e.target.value as any;
                                setRecipes(updated);
                              }}
                              className="bg-white border border-slate-200 rounded-lg px-2.5 py-1.5 text-xs font-semibold text-slate-800"
                            >
                              <option value="median">Strategy: Median</option>
                              <option value="mean">Strategy: Mean</option>
                              <option value="mode">Strategy: Mode</option>
                              <option value="drop">Strategy: Drop Row</option>
                            </select>
                          )}
                        </div>

                        <button
                          onClick={() => handleRemoveRecipeStep(idx)}
                          className="text-slate-400 hover:text-rose-600 p-1"
                          title="Remove step"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
                    ))}
                  </div>

                  {/* Add Step Buttons */}
                  <div className="flex flex-wrap gap-2 pt-1">
                    <button
                      onClick={() => handleAddRecipeStep('remove_duplicates')}
                      className="px-3 py-1.5 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-lg text-xs font-medium cursor-pointer"
                    >
                      + Remove Duplicates
                    </button>
                    <button
                      onClick={() => handleAddRecipeStep('impute_missing')}
                      className="px-3 py-1.5 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-lg text-xs font-medium cursor-pointer"
                    >
                      + Impute Missing
                    </button>
                    <button
                      onClick={() => handleAddRecipeStep('cap_outliers')}
                      className="px-3 py-1.5 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-lg text-xs font-medium cursor-pointer"
                    >
                      + Cap Outliers
                    </button>
                  </div>

                  {/* Action Controls */}
                  <div className="flex items-center gap-3 pt-3 border-t border-slate-100">
                    <button
                      onClick={handlePreviewCleaning}
                      disabled={previewingCleaning || recipes.length === 0}
                      className="px-4 py-2 bg-slate-100 hover:bg-slate-200 disabled:opacity-50 text-slate-700 rounded-xl text-xs font-semibold transition cursor-pointer"
                    >
                      {previewingCleaning ? 'Computing Preview...' : 'Preview Transformation'}
                    </button>
                    <button
                      onClick={handleApplyCleaning}
                      disabled={applyingCleaning || recipes.length === 0}
                      className="px-5 py-2 bg-indigo-600 hover:bg-indigo-700 disabled:opacity-50 text-white rounded-xl text-xs font-semibold shadow-sm transition cursor-pointer"
                    >
                      {applyingCleaning ? 'Applying Cleaning...' : 'Apply & Create New Version'}
                    </button>
                  </div>

                  {/* Cleaning Preview Summary & Diff */}
                  {cleaningPreview && (
                    <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-3 mt-4">
                      <h4 className="text-xs font-bold text-slate-900">Transformation Preview Diff</h4>
                      <div className="grid grid-cols-3 gap-3 text-xs">
                        <div className="p-2.5 bg-white rounded-lg border border-slate-200">
                          <span className="text-[10px] text-slate-400 uppercase font-bold block">Original Rows</span>
                          <span className="text-base font-bold text-slate-800">{cleaningPreview.before?.total_rows ?? '—'}</span>
                        </div>
                        <div className="p-2.5 bg-white rounded-lg border border-slate-200">
                          <span className="text-[10px] text-slate-400 uppercase font-bold block">Transformed Rows</span>
                          <span className="text-base font-bold text-slate-800">{cleaningPreview.after?.total_rows ?? '—'}</span>
                        </div>
                        <div className="p-2.5 bg-white rounded-lg border border-slate-200">
                          <span className="text-[10px] text-slate-400 uppercase font-bold block">Health Score</span>
                          <span className="text-base font-bold text-emerald-600">{cleaningPreview.after?.quality_score_pct ?? 100}%</span>
                        </div>
                      </div>
                    </div>
                  )}
                </div>
              )}

              {/* TAB 4: Version History & Lineage */}
              {activeTab === 'lineage' && (
                <div className="bg-white border border-slate-200/80 rounded-2xl p-5 shadow-sm space-y-4">
                  <div className="flex items-center justify-between">
                    <div>
                      <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                        <GitBranch className="w-4 h-4 text-indigo-600" />
                        Version History &amp; Cryptographic Provenance
                      </h3>
                      <p className="text-xs text-slate-500">
                        Immutable ledger of dataset versions, lineage parents, and SHA-256 integrity hashes.
                      </p>
                    </div>
                  </div>

                  <div className="space-y-3">
                    {(selectedDataset.versions || []).map((ver) => (
                      <div
                        key={ver.id}
                        className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 text-xs space-y-2"
                      >
                        <div className="flex items-center justify-between">
                          <div className="flex items-center gap-2">
                            <span className="font-extrabold px-2 py-0.5 rounded bg-indigo-100 text-indigo-800 text-[11px]">
                              Version {ver.version_number}
                            </span>
                            <span className="font-bold text-slate-900">{ver.description || 'Raw Upload'}</span>
                          </div>
                          <span className="text-slate-400 text-[11px]">
                            {(ver.row_count ?? 0).toLocaleString()} rows &bull; {ver.column_count ?? 0} cols
                          </span>
                        </div>

                        <div className="p-2 bg-white rounded-lg border border-slate-200/80 flex items-center justify-between gap-3 text-[11px]">
                          <span className="text-slate-500">SHA-256 Hash Digest:</span>
                          <span className="font-mono text-indigo-700 font-bold truncate max-w-md select-all">
                            {ver.sha256_hash}
                          </span>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </>
          ) : (
            <div className="bg-white border border-slate-200/80 rounded-2xl p-16 text-center text-slate-400">
              Select a dataset to inspect its schema, versions, and profiling metrics.
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
