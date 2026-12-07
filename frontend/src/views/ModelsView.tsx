import React, { useState, useEffect } from 'react';
import {
  BrainCircuit,
  Database,
  Play,
  RefreshCw,
  BarChart3,
  AlertCircle,
} from 'lucide-react';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from 'recharts';
import { AuraApi } from '../services/api';
import type {
  DatasetListItem,
  DatasetDetail,
  ModelTrainingResult,
} from '../types';

interface ModelsViewProps {
  onNavigate?: (view: string, id?: string) => void;
}

export const ModelsView: React.FC<ModelsViewProps> = () => {
  const [datasets, setDatasets] = useState<DatasetListItem[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = useState<string>('');
  const [datasetDetail, setDatasetDetail] = useState<DatasetDetail | null>(null);
  const [loading, setLoading] = useState<boolean>(true);

  // Training Configuration
  const [targetColumn, setTargetColumn] = useState<string>('');
  const [modelType, setModelType] = useState<string>('random_forest');
  const [testSize, setTestSize] = useState<number>(0.2);
  const [training, setTraining] = useState<boolean>(false);
  const [result, setResult] = useState<ModelTrainingResult | null>(null);
  const [trainError, setTrainError] = useState<string | null>(null);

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
      setResult(null);
      setTrainError(null);

      // Default target column to a categorical column or last column
      const cols = detail.profile.columns;
      const defaultTarget = cols.find((c) => c.unique_count <= 10 && c.unique_count > 1)?.name || cols[cols.length - 1]?.name || '';
      setTargetColumn(defaultTarget);
    } catch (err) {
      console.error('Failed to load dataset detail:', err);
    }
  };

  const handleTrainModel = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedDatasetId || !targetColumn) return;

    setTraining(true);
    setTrainError(null);
    try {
      const res = await AuraApi.trainModel(selectedDatasetId, {
        target_column: targetColumn,
        model_type: modelType,
        test_size: testSize,
      });
      setResult(res);
    } catch (err: any) {
      setTrainError(err.message || 'Model training failed');
    } finally {
      setTraining(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-96 gap-3 text-slate-500">
        <RefreshCw className="w-5 h-5 animate-spin text-indigo-600" />
        <span className="font-semibold text-sm">Loading Predictive Studio...</span>
      </div>
    );
  }

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      {/* Top Banner */}
      <div className="bg-white border border-slate-200/80 rounded-2xl p-6 shadow-sm flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <span className="px-2 py-0.5 text-[10px] font-extrabold bg-indigo-100 text-indigo-700 rounded-md uppercase tracking-wider">
              ANALYSIS_MODEL_INTELLIGENCE Agent
            </span>
            <span className="text-xs text-slate-400 font-medium">Auto-ML Engine</span>
          </div>
          <h1 className="text-xl font-bold text-slate-900 mt-1">
            Predictive Modeling & Feature Explainability Studio
          </h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Train classification and regression models deterministically using Scikit-Learn with holdout evaluation.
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
                  {d.name} ({d.row_count} rows)
                </option>
              ))}
            </select>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left Column: Model Training Form */}
        <div className="bg-white border border-slate-200/80 rounded-2xl p-6 shadow-sm space-y-5 lg:col-span-1">
          <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
            <BrainCircuit className="w-4 h-4 text-indigo-600" />
            Model Specification
          </h3>

          <form onSubmit={handleTrainModel} className="space-y-4">
            <div>
              <label className="text-xs font-bold text-slate-700">Target Column to Predict</label>
              <select
                value={targetColumn}
                onChange={(e) => setTargetColumn(e.target.value)}
                className="w-full mt-1 bg-slate-50 border border-slate-200 rounded-xl px-3 py-2 text-xs font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
              >
                {datasetDetail?.profile.columns.map((c) => (
                  <option key={c.name} value={c.name}>
                    {c.name} ({c.semantic_type}, {c.unique_count} distinct)
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="text-xs font-bold text-slate-700">Algorithm Family</label>
              <select
                value={modelType}
                onChange={(e) => setModelType(e.target.value)}
                className="w-full mt-1 bg-slate-50 border border-slate-200 rounded-xl px-3 py-2 text-xs font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
              >
                <option value="random_forest">Random Forest Ensemble (Default)</option>
                <option value="gradient_boosting">Gradient Boosted Trees</option>
                <option value="linear">Logistic / Ridge Regularized Linear</option>
              </select>
            </div>

            <div>
              <div className="flex justify-between text-xs font-bold text-slate-700 mb-1">
                <span>Holdout Test Split</span>
                <span>{Math.round(testSize * 100)}% Test / {Math.round((1 - testSize) * 100)}% Train</span>
              </div>
              <input
                type="range"
                min="0.1"
                max="0.4"
                step="0.05"
                value={testSize}
                onChange={(e) => setTestSize(parseFloat(e.target.value))}
                className="w-full accent-indigo-600 cursor-pointer"
              />
            </div>

            {trainError && (
              <div className="p-3 rounded-xl bg-red-50 border border-red-200 text-xs text-red-700 flex items-center gap-2">
                <AlertCircle className="w-4 h-4 shrink-0" />
                <span>{trainError}</span>
              </div>
            )}

            <button
              type="submit"
              disabled={training || !targetColumn}
              className="w-full py-2.5 px-4 bg-indigo-600 hover:bg-indigo-700 disabled:opacity-50 text-white rounded-xl text-xs font-semibold shadow-sm transition flex items-center justify-center gap-2"
            >
              {training ? (
                <>
                  <RefreshCw className="w-4 h-4 animate-spin" />
                  <span>Fitting Model on Holdout...</span>
                </>
              ) : (
                <>
                  <Play className="w-4 h-4 fill-white" />
                  <span>Train & Evaluate Model</span>
                </>
              )}
            </button>
          </form>

          <div className="pt-4 border-t border-slate-100 text-[11px] text-slate-500 space-y-1.5">
            <p className="font-semibold text-slate-700">Governance & Verification Note:</p>
            <p>
              Evaluation metrics are calculated strictly on unseen holdout test samples. Model weights and importances are audited by the EVIDENCE_OUTCOME agent.
            </p>
          </div>
        </div>

        {/* Right Column: Training Results & Feature Importance */}
        <div className="space-y-6 lg:col-span-2">
          {result ? (
            <>
              {/* Metrics Header */}
              <div className="bg-white border border-slate-200/80 rounded-2xl p-6 shadow-sm">
                <div className="flex items-center justify-between pb-4 border-b border-slate-100">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="px-2 py-0.5 rounded text-[10px] font-extrabold bg-indigo-100 text-indigo-700 uppercase">
                        {result.task_type.toUpperCase()}
                      </span>
                      <span className="text-xs text-slate-400 font-medium">{result.algorithm}</span>
                    </div>
                    <h3 className="text-base font-bold text-slate-900 mt-1">
                      Predicting '{result.target_column}'
                    </h3>
                  </div>

                  <div className="text-right text-xs text-slate-500">
                    <p>{result.training_samples} Train Samples</p>
                    <p>{result.test_samples} Test Samples</p>
                  </div>
                </div>

                {/* Score Cards */}
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mt-4">
                  {result.task_type === 'classification' ? (
                    <>
                      <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-center">
                        <span className="text-[10px] font-bold text-slate-500 uppercase">Accuracy</span>
                        <div className="text-xl font-black text-slate-900 mt-0.5">
                          {((result.metrics.accuracy || 0) * 100).toFixed(1)}%
                        </div>
                      </div>
                      <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-center">
                        <span className="text-[10px] font-bold text-slate-500 uppercase">Precision</span>
                        <div className="text-xl font-black text-slate-900 mt-0.5">
                          {((result.metrics.precision || 0) * 100).toFixed(1)}%
                        </div>
                      </div>
                      <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-center">
                        <span className="text-[10px] font-bold text-slate-500 uppercase">Recall</span>
                        <div className="text-xl font-black text-slate-900 mt-0.5">
                          {((result.metrics.recall || 0) * 100).toFixed(1)}%
                        </div>
                      </div>
                      <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-center">
                        <span className="text-[10px] font-bold text-slate-500 uppercase">F1 Score</span>
                        <div className="text-xl font-black text-slate-900 mt-0.5">
                          {((result.metrics.f1_score || 0) * 100).toFixed(1)}%
                        </div>
                      </div>
                    </>
                  ) : (
                    <>
                      <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-center">
                        <span className="text-[10px] font-bold text-slate-500 uppercase">R² Score</span>
                        <div className="text-xl font-black text-slate-900 mt-0.5">
                          {(result.metrics.r2_score || 0).toFixed(3)}
                        </div>
                      </div>
                      <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-center">
                        <span className="text-[10px] font-bold text-slate-500 uppercase">RMSE</span>
                        <div className="text-xl font-black text-slate-900 mt-0.5">
                          {(result.metrics.rmse || 0).toFixed(2)}
                        </div>
                      </div>
                      <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-center">
                        <span className="text-[10px] font-bold text-slate-500 uppercase">MAE</span>
                        <div className="text-xl font-black text-slate-900 mt-0.5">
                          {(result.metrics.mae || 0).toFixed(2)}
                        </div>
                      </div>
                      <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-center">
                        <span className="text-[10px] font-bold text-slate-500 uppercase">Algorithm</span>
                        <div className="text-xs font-bold text-slate-700 mt-1 truncate">
                          {result.algorithm}
                        </div>
                      </div>
                    </>
                  )}
                </div>
              </div>

              {/* Feature Importances Chart */}
              <div className="bg-white border border-slate-200/80 rounded-2xl p-6 shadow-sm">
                <div className="flex items-center justify-between mb-4">
                  <div>
                    <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                      <BarChart3 className="w-4 h-4 text-indigo-600" />
                      Feature Importance Breakdown
                    </h3>
                    <p className="text-xs text-slate-500 mt-0.5">
                      Relative contribution of predictors in the trained model
                    </p>
                  </div>
                </div>

                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={result.feature_importances}
                      layout="vertical"
                      margin={{ top: 10, right: 30, left: 60, bottom: 10 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                      <XAxis type="number" tick={{ fontSize: 11, fill: '#64748b' }} />
                      <YAxis dataKey="feature" type="category" tick={{ fontSize: 11, fill: '#64748b' }} />
                      <Tooltip
                        formatter={(val: any) => [`${(Number(val) * 100).toFixed(1)}%`, 'Contribution']}
                        contentStyle={{ backgroundColor: '#ffffff', borderRadius: '12px', border: '1px solid #e2e8f0' }}
                      />
                      <Bar dataKey="importance" fill="#8b5cf6" radius={[0, 6, 6, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </>
          ) : (
            <div className="bg-white border border-slate-200/80 rounded-2xl p-16 text-center text-slate-400 space-y-3">
              <BrainCircuit className="w-12 h-12 text-slate-300 mx-auto" />
              <h4 className="text-sm font-bold text-slate-700">No Model Trained Yet</h4>
              <p className="text-xs max-w-sm mx-auto text-slate-500">
                Select your target column and algorithm family on the left, then click "Train & Evaluate Model" to fit and visualize performance metrics.
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
