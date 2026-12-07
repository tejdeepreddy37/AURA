import React, { useState, useEffect } from 'react';
import {
  Wand2,
  Database,
  CheckCircle2,
  AlertTriangle,
  RefreshCw,
  Sparkles,
  Trash2,
} from 'lucide-react';
import { AuraApi } from '../services/api';
import type {
  DatasetListItem,
  DatasetDetail,
  CleaningRecipeItem,
  CleaningPreviewResponse,
} from '../types';

interface CleaningViewProps {
  onNavigate?: (view: string, id?: string) => void;
}

export const CleaningView: React.FC<CleaningViewProps> = () => {
  const [datasets, setDatasets] = useState<DatasetListItem[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = useState<string>('');
  const [datasetDetail, setDatasetDetail] = useState<DatasetDetail | null>(null);
  const [loading, setLoading] = useState<boolean>(true);

  // Recipe Builder State
  const [recipes, setRecipes] = useState<CleaningRecipeItem[]>([
    { action: 'remove_duplicates' },
  ]);
  const [preview, setPreview] = useState<CleaningPreviewResponse | null>(null);
  const [previewing, setPreviewing] = useState<boolean>(false);
  const [applying, setApplying] = useState<boolean>(false);
  const [applySuccess, setApplySuccess] = useState<string | null>(null);

  useEffect(() => {
    loadDatasets();
  }, []);

  const loadDatasets = async () => {
    setLoading(true);
    try {
      const list = await AuraApi.listDatasets();
      setDatasets(list);
      if (list.length > 0) {
        setSelectedDatasetId(list[0].id);
      }
    } catch (err) {
      console.error('Failed to load datasets:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!selectedDatasetId) return;
    loadDetail(selectedDatasetId);
  }, [selectedDatasetId]);

  const loadDetail = async (id: string) => {
    try {
      const detail = await AuraApi.getDatasetDetail(id);
      setDatasetDetail(detail);
      setPreview(null);
      setApplySuccess(null);

      // Initialize default recommended recipe based on warnings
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
      console.error('Failed to load dataset detail:', err);
    }
  };

  const handleAddRecipeStep = (action: 'remove_duplicates' | 'impute_missing' | 'cap_outliers') => {
    if (!datasetDetail) return;
    const defaultCol = datasetDetail?.profile?.columns?.[0]?.name || '';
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
    if (!selectedDatasetId || recipes.length === 0) return;
    setPreviewing(true);
    setApplySuccess(null);
    try {
      const res = await AuraApi.previewCleaning(selectedDatasetId, recipes);
      setPreview(res);
    } catch (err) {
      console.error('Failed to preview cleaning:', err);
    } finally {
      setPreviewing(false);
    }
  };

  const handleApplyCleaning = async () => {
    if (!selectedDatasetId || recipes.length === 0) return;
    setApplying(true);
    try {
      const updated = await AuraApi.applyCleaning(
        selectedDatasetId,
        recipes,
        `Cleaned via AURA Data Intelligence: ${recipes.length} transformations`
      );
      setDatasetDetail(updated);
      setApplySuccess(`Successfully created Version ${updated.current_version_number}!`);
      setPreview(null);
      // Reload datasets list
      const list = await AuraApi.listDatasets();
      setDatasets(list);
    } catch (err) {
      console.error('Failed to apply cleaning:', err);
    } finally {
      setApplying(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-96 gap-3 text-slate-500">
        <RefreshCw className="w-5 h-5 animate-spin text-indigo-600" />
        <span className="font-semibold text-sm">Loading Data Profiler...</span>
      </div>
    );
  }

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      {/* Top Header */}
      <div className="bg-white border border-slate-200/80 rounded-2xl p-6 shadow-sm flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <span className="px-2 py-0.5 text-[10px] font-extrabold bg-purple-100 text-purple-700 rounded-md uppercase tracking-wider">
              DATA_INTELLIGENCE Agent
            </span>
            <span className="text-xs text-slate-400 font-medium">Automated Quality Engine</span>
          </div>
          <h1 className="text-xl font-bold text-slate-900 mt-1">
            Data Profiling & Quality Cleaning Studio
          </h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Diagnose missing values, duplicates, and outliers with non-destructive before/after previews.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <div className="flex items-center gap-2 bg-slate-50 border border-slate-200 rounded-xl px-3 py-1.5">
            <Database className="w-4 h-4 text-indigo-600" />
            <select
              value={selectedDatasetId}
              onChange={(e) => setSelectedDatasetId(e.target.value)}
              className="bg-transparent text-sm font-semibold text-slate-800 focus:outline-none cursor-pointer"
            >
              {datasets.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name} (v{d.current_version_number})
                </option>
              ))}
            </select>
          </div>
        </div>
      </div>

      {datasetDetail && datasetDetail.profile && (
        <>
          {/* Quality Metrics Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="bg-white border border-slate-200/80 rounded-2xl p-4 shadow-sm">
              <span className="text-xs text-slate-500 font-medium">Quality Health Score</span>
              <div className="flex items-baseline gap-2 mt-1">
                <span className="text-3xl font-black text-slate-900">
                  {datasetDetail.profile.quality_score_pct}%
                </span>
                <span className="text-xs text-emerald-600 font-bold">
                  {datasetDetail.profile.quality_score_pct >= 90 ? 'EXCELLENT' : 'NEEDS CLEANING'}
                </span>
              </div>
              <p className="text-[10px] text-slate-400 mt-1">
                Scored across Completeness, Uniqueness, and Validity
              </p>
            </div>

            <div className="bg-white border border-slate-200/80 rounded-2xl p-4 shadow-sm">
              <span className="text-xs text-slate-500 font-medium">Total Rows</span>
              <div className="text-3xl font-black text-slate-900 mt-1">
                {datasetDetail.profile.total_rows.toLocaleString()}
              </div>
            </div>

            <div className="bg-white border border-slate-200/80 rounded-2xl p-4 shadow-sm">
              <span className="text-xs text-slate-500 font-medium">Duplicate Rows</span>
              <div className="flex items-baseline gap-2 mt-1">
                <span className="text-3xl font-black text-slate-900">
                  {datasetDetail.profile.duplicate_rows}
                </span>
                {datasetDetail.profile.duplicate_rows > 0 && (
                  <span className="text-xs text-amber-600 font-semibold">Removable</span>
                )}
              </div>
            </div>

            <div className="bg-white border border-slate-200/80 rounded-2xl p-4 shadow-sm">
              <span className="text-xs text-slate-500 font-medium">Total Columns</span>
              <div className="text-3xl font-black text-slate-900 mt-1">
                {datasetDetail.profile.total_columns}
              </div>
            </div>
          </div>

          {/* Warnings Banner */}
          {((datasetDetail.profile.warnings || (datasetDetail.profile as any).validation_warnings || []).length > 0) && (
            <div className="bg-amber-50 border border-amber-200 rounded-2xl p-4 text-xs text-amber-800 space-y-1">
              <div className="flex items-center gap-2 font-bold mb-1">
                <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0" />
                <span>Detected Data Quality Warnings</span>
              </div>
              {(datasetDetail.profile.warnings || (datasetDetail.profile as any).validation_warnings || []).map((w: string, idx: number) => (
                <div key={idx} className="ml-6 text-[11px] list-disc">
                  &bull; {w}
                </div>
              ))}
            </div>
          )}

          {/* Column Profiler Table */}
          <div className="bg-white border border-slate-200/80 rounded-2xl p-6 shadow-sm space-y-4">
            <h3 className="text-sm font-bold text-slate-900">Column Health Diagnostics</h3>
            <div className="overflow-x-auto border border-slate-200 rounded-xl">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 text-slate-600 font-bold border-b border-slate-200">
                  <tr>
                    <th className="px-3 py-2.5">Column Name</th>
                    <th className="px-3 py-2.5">Semantic Type</th>
                    <th className="px-3 py-2.5">Missing Count</th>
                    <th className="px-3 py-2.5">Missing %</th>
                    <th className="px-3 py-2.5">Unique Count</th>
                    <th className="px-3 py-2.5">Outliers (IQR)</th>
                    <th className="px-3 py-2.5">Summary Statistics</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-slate-700">
                  {datasetDetail.profile.columns.map((col) => {
                    const outlierCount = col.outlier_count ?? (col as any).stats?.outliers_count ?? 0;
                    const missingPct = col.missing_pct ?? (col as any).missing_percentage ?? 0;
                    const meanVal = col.mean_value ?? (col as any).stats?.mean;
                    const medianVal = col.median_value ?? (col as any).stats?.median;
                    return (
                      <tr key={col.name} className="hover:bg-slate-50/50">
                        <td className="px-3 py-2 font-semibold text-slate-900">{col.name}</td>
                        <td className="px-3 py-2">
                          <span className="px-2 py-0.5 rounded font-extrabold text-[9px] bg-slate-100 text-slate-700">
                            {col.semantic_type}
                          </span>
                        </td>
                        <td className="px-3 py-2 font-mono">
                          {col.missing_count > 0 ? (
                            <span className="text-amber-600 font-bold">{col.missing_count}</span>
                          ) : (
                            <span className="text-slate-400">0</span>
                          )}
                        </td>
                        <td className="px-3 py-2">
                          <div className="flex items-center gap-2">
                            <div className="w-16 bg-slate-100 rounded-full h-1.5 overflow-hidden">
                              <div
                                className={`h-full ${missingPct > 0 ? 'bg-amber-500' : 'bg-emerald-500'}`}
                                style={{ width: `${Math.min(missingPct, 100)}%` }}
                              />
                            </div>
                            <span className="text-[10px] text-slate-500">{missingPct}%</span>
                          </div>
                        </td>
                        <td className="px-3 py-2 font-mono">{col.unique_count}</td>
                        <td className="px-3 py-2 font-mono">
                          {outlierCount > 0 ? (
                            <span className="text-red-500 font-bold">{outlierCount}</span>
                          ) : (
                            <span className="text-slate-400">0</span>
                          )}
                        </td>
                        <td className="px-3 py-2 text-[10px] text-slate-500">
                          {meanVal !== undefined
                            ? `Mean: ${meanVal.toFixed(1)} | Median: ${medianVal?.toFixed(1) ?? '—'}`
                            : Array.isArray(col.top_categories) && col.top_categories.length > 0
                            ? `Top: ${col.top_categories[0]?.value || 'N/A'}`
                            : (col as any).stats?.top_categories
                            ? `Top: ${Object.keys((col as any).stats.top_categories)[0] || 'N/A'}`
                            : '—'}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>

          {/* Cleaning Recipe Builder */}
          <div className="bg-white border border-slate-200/80 rounded-2xl p-6 shadow-sm space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                  <Wand2 className="w-4 h-4 text-indigo-600" />
                  Cleaning Recipe & Transformation Pipeline
                </h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  Build non-destructive rules to sanitize the dataset.
                </p>
              </div>

              <div className="flex items-center gap-2">
                <button
                  onClick={() => handleAddRecipeStep('remove_duplicates')}
                  className="px-2.5 py-1.5 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-xl text-xs font-semibold"
                >
                  + Deduplicate
                </button>
                <button
                  onClick={() => handleAddRecipeStep('impute_missing')}
                  className="px-2.5 py-1.5 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-xl text-xs font-semibold"
                >
                  + Impute Missing
                </button>
                <button
                  onClick={() => handleAddRecipeStep('cap_outliers')}
                  className="px-2.5 py-1.5 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-xl text-xs font-semibold"
                >
                  + Cap Outliers
                </button>
              </div>
            </div>

            {/* Recipe Steps List */}
            <div className="space-y-2">
              {recipes.map((r, idx) => (
                <div
                  key={idx}
                  className="flex items-center justify-between p-3 rounded-xl bg-slate-50 border border-slate-200 text-xs"
                >
                  <div className="flex items-center gap-3">
                    <span className="w-5 h-5 rounded-full bg-indigo-600 text-white flex items-center justify-center font-bold text-[10px]">
                      {idx + 1}
                    </span>

                    {r.action === 'remove_duplicates' ? (
                      <span className="font-semibold text-slate-800">
                        Remove all duplicate rows across entire dataset
                      </span>
                    ) : r.action === 'impute_missing' ? (
                      <div className="flex items-center gap-2">
                        <span className="font-semibold text-slate-800">Impute missing values in</span>
                        <select
                          value={r.column}
                          onChange={(e) => {
                            const newR = [...recipes];
                            newR[idx].column = e.target.value;
                            setRecipes(newR);
                          }}
                          className="bg-white border border-slate-300 rounded px-2 py-1 text-xs font-semibold"
                        >
                          {datasetDetail.profile.columns.map((c) => (
                            <option key={c.name} value={c.name}>
                              {c.name}
                            </option>
                          ))}
                        </select>
                        <span>using</span>
                        <select
                          value={r.strategy}
                          onChange={(e) => {
                            const newR = [...recipes];
                            newR[idx].strategy = e.target.value as any;
                            setRecipes(newR);
                          }}
                          className="bg-white border border-slate-300 rounded px-2 py-1 text-xs font-semibold"
                        >
                          <option value="mean">Mean (Average)</option>
                          <option value="median">Median (Middle value)</option>
                          <option value="mode">Mode (Most frequent)</option>
                          <option value="drop">Drop Rows</option>
                        </select>
                      </div>
                    ) : (
                      <div className="flex items-center gap-2">
                        <span className="font-semibold text-slate-800">Cap IQR Outliers in</span>
                        <select
                          value={r.column}
                          onChange={(e) => {
                            const newR = [...recipes];
                            newR[idx].column = e.target.value;
                            setRecipes(newR);
                          }}
                          className="bg-white border border-slate-300 rounded px-2 py-1 text-xs font-semibold"
                        >
                          {datasetDetail.profile.columns
                            .filter((c) => c.semantic_type === 'FLOAT' || c.semantic_type === 'INTEGER')
                            .map((c) => (
                              <option key={c.name} value={c.name}>
                                {c.name}
                              </option>
                            ))}
                        </select>
                        <span className="text-slate-400 text-[11px]">(Winsorize at 1.5×IQR boundary)</span>
                      </div>
                    )}
                  </div>

                  <button
                    onClick={() => handleRemoveRecipeStep(idx)}
                    className="text-slate-400 hover:text-red-500 p-1"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              ))}
            </div>

            {/* Action Buttons */}
            <div className="flex items-center justify-between pt-2">
              <button
                onClick={handlePreviewCleaning}
                disabled={previewing || recipes.length === 0}
                className="px-4 py-2 bg-slate-800 hover:bg-slate-900 disabled:opacity-50 text-white rounded-xl text-xs font-semibold transition flex items-center gap-2"
              >
                {previewing ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
                Preview Changes (Non-Destructive)
              </button>

              {preview && (
                <button
                  onClick={handleApplyCleaning}
                  disabled={applying}
                  className="px-4 py-2 bg-indigo-600 hover:bg-indigo-700 disabled:opacity-50 text-white rounded-xl text-xs font-semibold transition flex items-center gap-2 shadow-sm"
                >
                  {applying ? <RefreshCw className="w-4 h-4 animate-spin" /> : <CheckCircle2 className="w-4 h-4" />}
                  Apply & Create Version {datasetDetail.current_version_number + 1}
                </button>
              )}
            </div>

            {applySuccess && (
              <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-xl text-xs text-emerald-800 font-semibold flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                <span>{applySuccess}</span>
              </div>
            )}
          </div>

          {/* Before vs After Preview Comparison */}
          {preview && (
            <div className="bg-white border border-slate-200/80 rounded-2xl p-6 shadow-sm space-y-4">
              <h3 className="text-sm font-bold text-slate-900">Before vs. After Delta Comparison</h3>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 text-xs space-y-2">
                  <span className="font-extrabold text-slate-700 uppercase tracking-wide text-[10px]">
                    Current State (v{datasetDetail.current_version_number})
                  </span>
                  <div className="flex justify-between">
                    <span className="text-slate-500">Rows:</span>
                    <span className="font-bold">{preview.before?.total_rows != null ? preview.before.total_rows.toLocaleString() : '-'}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-500">Duplicates:</span>
                    <span className="font-bold text-amber-600">{preview.before?.duplicate_rows ?? 0}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-500">Quality Score:</span>
                    <span className="font-bold">{preview.before?.quality_score_pct ?? 0}%</span>
                  </div>
                </div>

                <div className="p-4 rounded-xl bg-emerald-50/60 border border-emerald-200 text-xs space-y-2">
                  <span className="font-extrabold text-emerald-800 uppercase tracking-wide text-[10px]">
                    Projected Cleaned State (v{datasetDetail.current_version_number + 1})
                  </span>
                  <div className="flex justify-between">
                    <span className="text-slate-600">Rows:</span>
                    <span className="font-bold text-emerald-900">{preview.after?.total_rows != null ? preview.after.total_rows.toLocaleString() : '-'}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-600">Duplicates:</span>
                    <span className="font-bold text-emerald-700">{preview.after?.duplicate_rows ?? 0}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-600">Quality Score:</span>
                    <span className="font-bold text-emerald-700">{preview.after?.quality_score_pct ?? 0}%</span>
                  </div>
                </div>
              </div>

              {/* Transformations Summary */}
              <div>
                <h4 className="text-xs font-bold text-slate-800 mb-1">Applied Transformations:</h4>
                <div className="space-y-1">
                  {(preview.changes_summary || []).map((ch, idx) => (
                    <div key={idx} className="text-[11px] text-slate-600 flex items-center gap-1.5">
                      <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500 shrink-0" />
                      <span>{ch}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
};
