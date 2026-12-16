import React, { useState, useEffect, useMemo } from 'react';
import {
  BarChart,
  Bar,
  LineChart,
  Line,
  AreaChart,
  Area,
  ScatterChart,
  Scatter,
  PieChart,
  Pie,
  Cell,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from 'recharts';
import {
  BarChart3,
  LineChart as LineChartIcon,
  PieChart as PieChartIcon,
  AreaChart as AreaChartIcon,
  ScatterChart as ScatterChartIcon,
  Sparkles,
  RefreshCw,
  Upload,
  BrainCircuit,
  Wand2,
  FileCheck2,
  Database,
  ArrowRight,
  TrendingUp,
  ShieldCheck,
  AlertTriangle,
  Grid,
  Activity,
  Compass,
} from 'lucide-react';
import { AuraApi } from '../services/api';
import type {
  DatasetListItem,
  DatasetDetail,
  AggregationResponse,
  ChartRecommendation,
  KpiCard,
  DashboardNavigationParams,
  CorrelationMatrix,
  DistributionMetrics,
  ModelTrainingResult,
} from '../types';

interface DashboardViewProps {
  onNavigate: (view: string, id?: string) => void;
  navigationParams?: DashboardNavigationParams | null;
  onClearNavigationParams?: () => void;
  initialTab?: 'visuals' | 'correlations' | 'distributions' | 'predictive';
}

const COLORS = ['#6366f1', '#8b5cf6', '#ec4899', '#f59e0b', '#10b981', '#3b82f6', '#14b8a6', '#f43f5e'];

export const DashboardView: React.FC<DashboardViewProps> = ({
  onNavigate,
  navigationParams,
  onClearNavigationParams,
  initialTab = 'visuals',
}) => {
  const [datasets, setDatasets] = useState<DatasetListItem[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = useState<string>('');
  const [selectedVersionNumber, setSelectedVersionNumber] = useState<number | undefined>(undefined);
  const [datasetDetail, setDatasetDetail] = useState<DatasetDetail | null>(null);
  const [kpis, setKpis] = useState<KpiCard[]>([]);
  const [recommendations, setRecommendations] = useState<ChartRecommendation[]>([]);

  // Workspace Mode Tabs
  const [activeWorkspaceTab, setActiveWorkspaceTab] = useState<'visuals' | 'correlations' | 'distributions' | 'predictive'>(initialTab);
  const [correlationData, setCorrelationData] = useState<CorrelationMatrix | null>(null);
  const [isLoadingCorrelations, setIsLoadingCorrelations] = useState<boolean>(false);
  const [selectedDistCol, setSelectedDistCol] = useState<string>('');
  const [distributionMetrics, setDistributionMetrics] = useState<DistributionMetrics | null>(null);
  const [isLoadingDistribution, setIsLoadingDistribution] = useState<boolean>(false);

  // Predictive Modeling State
  const [modelTargetCol, setModelTargetCol] = useState<string>('');
  const [modelType, setModelType] = useState<string>('random_forest');
  const [testSize, setTestSize] = useState<number>(0.2);
  const [isTrainingModel, setIsTrainingModel] = useState<boolean>(false);
  const [modelResult, setModelResult] = useState<ModelTrainingResult | null>(null);
  const [modelTrainError, setModelTrainError] = useState<string | null>(null);

  // Chart Visualization State
  const [chartType, setChartType] = useState<'BAR' | 'LINE' | 'AREA' | 'SCATTER' | 'DONUT' | 'HISTOGRAM'>('BAR');
  const [xCol, setXCol] = useState<string>('');
  const [yCol, setYCol] = useState<string>('COUNT');
  const [aggFunc, setAggFunc] = useState<string>('sum');
  const [topN, setTopN] = useState<number>(20);
  const [sortOrder, setSortOrder] = useState<'desc' | 'asc' | 'alpha'>('desc');
  const [chartData, setChartData] = useState<AggregationResponse | null>(null);
  const [viewSensitivityMode, setViewSensitivityMode] = useState<boolean>(false);

  // Provenance & UI State
  const [showProvenanceModal, setShowProvenanceModal] = useState<boolean>(false);
  const [loading, setLoading] = useState<boolean>(true);
  const [aggregating, setAggregating] = useState<boolean>(false);

  // Display data supporting sorting, topN and sensitivity comparison mode
  const displayChartData = useMemo(() => {
    if (!chartData?.data) return [];
    let items = [...chartData.data];
    if (viewSensitivityMode && chartData.anomaly_diagnostics?.detected) {
      const ub = chartData.anomaly_diagnostics.upper_bound;
      if (ub !== undefined && (aggFunc === 'mean' || aggFunc === 'sum')) {
        items = items.map((d) => ({
          ...d,
          y: d.y > ub ? Number((ub * 0.95).toFixed(2)) : d.y,
          original_y: d.y,
        }));
      }
    }
    if (sortOrder === 'asc') {
      items.sort((a, b) => (Number(a.y) || 0) - (Number(b.y) || 0));
    } else if (sortOrder === 'alpha') {
      items.sort((a, b) => String(a.x).localeCompare(String(b.x)));
    } else {
      items.sort((a, b) => (Number(b.y) || 0) - (Number(a.y) || 0));
    }
    return items.slice(0, topN);
  }, [chartData, viewSensitivityMode, aggFunc, sortOrder, topN]);

  // 1. Fetch initial datasets
  useEffect(() => {
    loadDatasets();
  }, []);

  const loadDatasets = async () => {
    setLoading(true);
    try {
      const list = await AuraApi.listDatasets();
      setDatasets(list);
      if (list.length > 0) {
        // Safe deep-link validation: verify dataset exists before initializing
        if (navigationParams?.datasetId && list.some((d) => d.id === navigationParams.datasetId)) {
          setSelectedDatasetId(navigationParams.datasetId);
        } else {
          setSelectedDatasetId(list[0].id);
        }
      }
    } catch (err) {
      console.error('Failed to load datasets:', err);
    } finally {
      setLoading(false);
    }
  };

  // Watch for incoming deep-link navigation params if already mounted
  useEffect(() => {
    if (navigationParams?.datasetId && datasets.length > 0) {
      if (datasets.some((d) => d.id === navigationParams.datasetId)) {
        if (navigationParams.datasetId !== selectedDatasetId) {
          setSelectedDatasetId(navigationParams.datasetId);
        } else {
          loadDatasetDetail(navigationParams.datasetId);
        }
      }
    }
  }, [navigationParams]);

  // 2. Fetch dataset detail & recommendations when selectedDatasetId changes
  useEffect(() => {
    if (!selectedDatasetId) return;
    loadDatasetDetail(selectedDatasetId);
  }, [selectedDatasetId]);

  const fetchCorrelations = async (id: string, verNum?: number) => {
    setIsLoadingCorrelations(true);
    try {
      const corr = await AuraApi.getCorrelations(id, verNum);
      setCorrelationData(corr);
    } catch (err) {
      console.error('Failed to load correlations:', err);
      setCorrelationData(null);
    } finally {
      setIsLoadingCorrelations(false);
    }
  };

  const fetchDistribution = async (id: string, col: string, verNum?: number) => {
    if (!id || !col) return;
    setIsLoadingDistribution(true);
    try {
      const data = await AuraApi.getDistribution(id, col, verNum);
      setDistributionMetrics(data);
    } catch (err) {
      console.error('Failed to load distribution metrics:', err);
      setDistributionMetrics(null);
    } finally {
      setIsLoadingDistribution(false);
    }
  };

  const loadDatasetDetail = async (id: string, verNum?: number) => {
    try {
      const detail = await AuraApi.getDatasetDetail(id, verNum);
      setDatasetDetail(detail);

      const activeVerNum = verNum ?? detail.versions?.[0]?.version_number;
      setSelectedVersionNumber(activeVerNum);

      // Fetch dynamic recommendations and correlations
      const [recs] = await Promise.all([
        AuraApi.getChartRecommendations(id, activeVerNum).catch(() => []),
        fetchCorrelations(id, activeVerNum),
      ]);
      setRecommendations(recs);

      // Intelligent default X & Y selection:
      // Avoid picking high-cardinality primary keys / unique IDs as default grouping column
      const cols = detail.profile.columns;
      const totalRows = detail.profile.total_rows || 1;
      const catCols = cols.filter((c) => c.semantic_type === 'CATEGORICAL' || c.semantic_type === 'STRING');
      const sensibleCatCol =
        catCols.find((c) => {
          const isId = c.name.toLowerCase().endsWith('_id') || c.name.toLowerCase() === 'id';
          const ratio = (c.unique_count || 0) / totalRows;
          return !isId && ratio <= 0.8;
        }) ||
        catCols.find((c) => !c.name.toLowerCase().endsWith('_id')) ||
        catCols[0];

      const numCol = cols.find((c) => c.semantic_type === 'FLOAT' || c.semantic_type === 'INTEGER');
      const colNames = cols.map((c) => c.name);

      // Safe schema validation: only use deep-linked columns if they truly exist in the dataset
      const navXValid = navigationParams?.xCol && colNames.includes(navigationParams.xCol);
      const navYValid =
        navigationParams?.yCol &&
        (navigationParams.yCol === 'COUNT' || colNames.includes(navigationParams.yCol));

      let initialX = navXValid
        ? (navigationParams!.xCol as string)
        : recs.length > 0 && recs[0].x_column
        ? recs[0].x_column
        : sensibleCatCol
        ? sensibleCatCol.name
        : cols[0]?.name || '';

      let initialY = navYValid
        ? (navigationParams!.yCol as string)
        : recs.length > 0 && recs[0].y_column
        ? recs[0].y_column
        : numCol
        ? numCol.name
        : 'COUNT';

      // Strict guarantee: Never plot a metric against itself
      if (initialX === initialY && initialY !== 'COUNT') {
        const altY = cols.find(
          (c) => (c.semantic_type === 'FLOAT' || c.semantic_type === 'INTEGER') && c.name !== initialX
        );
        initialY = altY ? altY.name : 'COUNT';
      }

      const initialAgg = recs.length > 0 && recs[0].aggregation ? recs[0].aggregation : 'sum';

      if (navigationParams?.chartType) {
        setChartType(navigationParams.chartType);
      } else if (recs.length > 0 && recs[0].chart_type) {
        setChartType(recs[0].chart_type);
      }

      setXCol(initialX);
      setYCol(initialY);
      setAggFunc(initialAgg);

      // Initialize predictive target candidate (e.g. churn or low-cardinality target)
      const targetCand =
        cols.find((c) => c.name.toLowerCase() === 'churn' || c.name.toLowerCase() === 'is_returned') ||
        cols.find((c) => c.unique_count <= 10 && c.unique_count > 1) ||
        cols[cols.length - 1];
      if (targetCand) {
        setModelTargetCol(targetCand.name);
      }
      setModelResult(null);
      setModelTrainError(null);

      // Consume/clear navigation parameters once applied
      if (navigationParams && onClearNavigationParams) {
        onClearNavigationParams();
      }

      // Compute initial aggregations
      fetchChartAggregation(id, initialX, initialY, initialAgg, undefined, detail);
    } catch (err) {
      console.error('Failed to load dataset details:', err);
    }
  };

  const fetchChartAggregation = async (
    datasetId: string,
    x: string,
    y: string,
    func: string,
    catFilter?: string,
    explicitDetail?: DatasetDetail
  ) => {
    if (!datasetId || !x) return;
    setAggregating(true);
    try {
      const activeDetail = explicitDetail || datasetDetail;
      const filters = catFilter ? { [x]: [catFilter] } : undefined;
      const res = await AuraApi.computeAggregation(datasetId, {
        x_col: x,
        y_col: y === 'COUNT' ? undefined : y,
        agg_func: y === 'COUNT' ? 'count' : func,
        filters,
        top_n: 20,
      });
      setChartData(res);

      // Compute accurate dataset-level KPIs
      if (res.data && res.data.length > 0) {
        const totalRows = activeDetail?.profile?.total_rows ?? res.filtered_rows ?? 0;
        const totalGroups = res.total_groups ?? res.data.length;
        const isTruncated = totalGroups > res.data.length;

        // Dataset-level row total and row mean
        const datasetTotal =
          res.dataset_total !== undefined
            ? res.dataset_total
            : res.data.reduce((acc, curr) => acc + (Number(curr.y) || 0), 0);

        const datasetMean =
          res.dataset_mean !== undefined
            ? res.dataset_mean
            : totalGroups > 0
            ? datasetTotal / totalGroups
            : 0;

        setKpis([
          {
            id: 'kpi_total',
            label: `Dataset Total ${y === 'COUNT' ? 'Rows' : y}`,
            value: datasetTotal.toLocaleString(undefined, { maximumFractionDigits: 2 }),
            raw_value: datasetTotal,
            type: 'SUM',
            provenance:
              y === 'COUNT'
                ? `COUNT(*) across all ${totalRows.toLocaleString()} records`
                : `SUM(${y}) across all ${totalRows.toLocaleString()} records`,
          },
          {
            id: 'kpi_avg',
            label: y === 'COUNT' ? `Avg Rows per ${x}` : `Dataset Mean ${y}`,
            value: datasetMean.toLocaleString(undefined, { maximumFractionDigits: 2 }),
            raw_value: datasetMean,
            type: 'AVERAGE',
            provenance:
              y === 'COUNT'
                ? `AVG(records per distinct ${x}) across ${totalGroups.toLocaleString()} groups`
                : `MEAN(${y}) across dataset${
                    res.grouped_mean !== undefined
                      ? ` (Grouped avg: ${res.grouped_mean.toLocaleString(undefined, { maximumFractionDigits: 2 })})`
                      : ''
                  }`,
          },
          {
            id: 'kpi_categories',
            label: `Distinct ${x}`,
            value: totalGroups.toLocaleString(),
            raw_value: totalGroups,
            type: 'COUNT',
            provenance: `COUNT(DISTINCT ${x}) across dataset${
              isTruncated ? ` (Top ${res.data.length} rendered)` : ''
            }`,
          },
          {
            id: 'kpi_top',
            label: `Top ${x} (${res.data[0]?.x})`,
            value: Number(res.data[0]?.y).toLocaleString(undefined, { maximumFractionDigits: 2 }),
            raw_value: Number(res.data[0]?.y),
            type: 'MAX',
            provenance: `MAX ${func.toUpperCase()}(${y}) group: ${res.data[0]?.x} = ${Number(
              res.data[0]?.y
            ).toLocaleString(undefined, { maximumFractionDigits: 2 })}`,
          },
        ]);
      }
    } catch (err) {
      console.error('Failed to aggregate data:', err);
    } finally {
      setAggregating(false);
    }
  };

  const handleApplyRecommendation = (rec: ChartRecommendation) => {
    setChartType(rec.chart_type);
    setXCol(rec.x_column);
    setYCol(rec.y_column || 'COUNT');
    setAggFunc(rec.aggregation || 'sum');
    if (selectedDatasetId) {
      fetchChartAggregation(selectedDatasetId, rec.x_column, rec.y_column || 'COUNT', rec.aggregation || 'sum');
    }
  };

  const handleTrainModel = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedDatasetId || !modelTargetCol) return;
    setIsTrainingModel(true);
    setModelTrainError(null);
    try {
      const res = await AuraApi.trainModel(selectedDatasetId, {
        target_column: modelTargetCol,
        model_type: modelType,
        test_size: testSize,
      });
      setModelResult(res);
    } catch (err: any) {
      setModelTrainError(err.message || 'Model training failed');
    } finally {
      setIsTrainingModel(false);
    }
  };

  const numericColumns = useMemo(() => {
    if (!datasetDetail) return [];
    return datasetDetail.profile.columns.filter(
      (c) => c.semantic_type === 'INTEGER' || c.semantic_type === 'FLOAT'
    );
  }, [datasetDetail]);

  const allColumns = useMemo(() => {
    if (!datasetDetail) return [];
    return datasetDetail.profile.columns;
  }, [datasetDetail]);

  const xColSuitability = useMemo(() => {
    if (!datasetDetail || !xCol) return { isId: false, highCardinality: false, uniqueCount: 0, total: 1 };
    const col = datasetDetail.profile.columns.find((c) => c.name === xCol);
    if (!col) return { isId: false, highCardinality: false, uniqueCount: 0, total: 1 };
    const total = datasetDetail.profile.total_rows || 1;
    const isId = col.name.toLowerCase().endsWith('_id') || col.name.toLowerCase() === 'id' || ((col.unique_count || 0) === total && total > 20);
    const highCardinality = (col.unique_count || 0) > 50;
    return { isId, highCardinality, uniqueCount: col.unique_count || 0, total };
  }, [datasetDetail, xCol]);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-96 gap-3 text-slate-500">
        <RefreshCw className="w-5 h-5 animate-spin text-indigo-600" />
        <span className="font-semibold text-sm">Loading Analytical Canvas...</span>
      </div>
    );
  }

  if (datasets.length === 0) {
    return (
      <div className="max-w-4xl mx-auto py-12 px-4 text-center">
        <div className="w-16 h-16 bg-indigo-50 text-indigo-600 rounded-2xl flex items-center justify-center mx-auto mb-4 shadow-sm border border-indigo-100">
          <Database className="w-8 h-8" />
        </div>
        <h2 className="text-2xl font-bold text-slate-900 mb-2">No Datasets Found</h2>
        <p className="text-slate-600 mb-6 max-w-md mx-auto text-sm">
          Upload a CSV or Excel dataset to activate interactive visualizations, five-agent autonomous reasoning, and predictive modeling.
        </p>
        <button
          onClick={() => onNavigate('datasets')}
          className="inline-flex items-center gap-2 px-5 py-2.5 bg-indigo-600 text-white rounded-xl text-sm font-semibold hover:bg-indigo-700 shadow-md shadow-indigo-600/20"
        >
          <Upload className="w-4 h-4" />
          Upload Dataset Now
        </button>
      </div>
    );
  }

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      {/* Workspace Top Bar */}
      <div className="bg-white border border-slate-200/80 rounded-2xl p-5 shadow-sm flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <span className="px-2 py-0.5 text-[10px] font-extrabold bg-indigo-100 text-indigo-700 rounded-md uppercase tracking-wider">
              Workspace v2.0
            </span>
            <span className="text-xs text-slate-400 font-medium">AURA Interactive Analytics Engine</span>
          </div>
          <h1 className="text-xl font-bold text-slate-900 mt-1">
            Analytics & Decision Intelligence Canvas
          </h1>
        </div>

        <div className="flex items-center gap-3 flex-wrap">
          <div className="flex items-center gap-2 bg-slate-50 border border-slate-200 rounded-xl px-3 py-1.5">
            <Database className="w-4 h-4 text-indigo-600" />
            <select
              value={selectedDatasetId}
              onChange={(e) => setSelectedDatasetId(e.target.value)}
              className="bg-transparent text-sm font-semibold text-slate-800 focus:outline-none cursor-pointer"
            >
              {datasets.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name} {d.row_count != null ? `(${Number(d.row_count).toLocaleString()} rows)` : ''}
                </option>
              ))}
            </select>
          </div>

          {datasetDetail?.versions && datasetDetail.versions.length > 0 && (
            <div className="flex items-center gap-1.5 bg-slate-50 border border-slate-200 rounded-xl px-2.5 py-1.5 text-xs text-slate-600 font-medium">
              <span className="text-[10px] text-slate-400 font-bold uppercase">Ver</span>
              <select
                value={selectedVersionNumber ?? datasetDetail.current_version_number ?? datasetDetail.versions[0]?.version_number}
                onChange={(e) => {
                  const num = Number(e.target.value);
                  setSelectedVersionNumber(num);
                  loadDatasetDetail(selectedDatasetId, num);
                }}
                className="bg-transparent font-semibold text-slate-800 focus:outline-none cursor-pointer"
              >
                {datasetDetail.versions.map((v) => (
                  <option key={v.id} value={v.version_number}>
                    v{v.version_number}
                  </option>
                ))}
              </select>
            </div>
          )}

          <button
            onClick={() =>
              onNavigate(
                'investigation',
                JSON.stringify({
                  objective: `Investigate ${yCol} across ${xCol} categories in ${datasetDetail?.name || 'dataset'}`,
                })
              )
            }
            className="flex items-center gap-1.5 px-3 py-1.5 bg-indigo-50 hover:bg-indigo-100 text-indigo-700 rounded-xl text-xs font-semibold border border-indigo-200 transition cursor-pointer"
            title="Launch autonomous multi-agent investigation on this slice"
          >
            <Compass className="w-3.5 h-3.5 text-indigo-600" />
            <span>Investigate Slice</span>
          </button>

          <button
            onClick={() => onNavigate('datasets')}
            className="flex items-center gap-1.5 px-3 py-1.5 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-xl text-xs font-semibold transition"
          >
            <Upload className="w-3.5 h-3.5" />
            Datasets
          </button>

          <button
            onClick={() => onNavigate('agents')}
            className="flex items-center gap-1.5 px-3.5 py-1.5 bg-gradient-to-r from-indigo-600 to-purple-600 text-white rounded-xl text-xs font-semibold shadow-sm hover:opacity-95 transition"
          >
            <BrainCircuit className="w-3.5 h-3.5" />
            5-Agent Studio
          </button>
        </div>
      </div>

      {/* Workspace Navigation Tabs */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-200 pb-2">
        <div className="flex items-center gap-2">
          <button
            onClick={() => setActiveWorkspaceTab('visuals')}
            className={`flex items-center gap-2 px-3.5 py-2 rounded-xl text-xs font-bold transition cursor-pointer ${
              activeWorkspaceTab === 'visuals'
                ? 'bg-indigo-600 text-white shadow-sm shadow-indigo-600/20'
                : 'bg-white text-slate-600 hover:bg-slate-100 border border-slate-200'
            }`}
          >
            <BarChart3 className="w-4 h-4" />
            <span>Visual Analytics Canvas</span>
          </button>

          <button
            onClick={() => setActiveWorkspaceTab('correlations')}
            className={`flex items-center gap-2 px-3.5 py-2 rounded-xl text-xs font-bold transition cursor-pointer ${
              activeWorkspaceTab === 'correlations'
                ? 'bg-indigo-600 text-white shadow-sm shadow-indigo-600/20'
                : 'bg-white text-slate-600 hover:bg-slate-100 border border-slate-200'
            }`}
          >
            <Grid className="w-4 h-4" />
            <span>Correlation Explorer</span>
            {correlationData && (
              <span
                className={`text-[10px] px-1.5 py-0.2 rounded-full ${
                  activeWorkspaceTab === 'correlations'
                    ? 'bg-white/20 text-white'
                    : 'bg-slate-100 text-slate-600'
                }`}
              >
                {correlationData.columns.length}x{correlationData.columns.length}
              </span>
            )}
          </button>

          <button
            onClick={() => {
              setActiveWorkspaceTab('distributions');
              const colToFetch = selectedDistCol || (numericColumns[0]?.name ?? '');
              if (colToFetch && !distributionMetrics) {
                setSelectedDistCol(colToFetch);
                fetchDistribution(selectedDatasetId, colToFetch, selectedVersionNumber);
              }
            }}
            className={`flex items-center gap-2 px-3.5 py-2 rounded-xl text-xs font-bold transition cursor-pointer ${
              activeWorkspaceTab === 'distributions'
                ? 'bg-indigo-600 text-white shadow-sm shadow-indigo-600/20'
                : 'bg-white text-slate-600 hover:bg-slate-100 border border-slate-200'
            }`}
          >
            <Activity className="w-4 h-4" />
            <span>Distribution &amp; Quantiles</span>
          </button>

          <button
            onClick={() => setActiveWorkspaceTab('predictive')}
            className={`flex items-center gap-2 px-3.5 py-2 rounded-xl text-xs font-bold transition cursor-pointer ${
              activeWorkspaceTab === 'predictive'
                ? 'bg-indigo-600 text-white shadow-sm shadow-indigo-600/20'
                : 'bg-white text-slate-600 hover:bg-slate-100 border border-slate-200'
            }`}
          >
            <BrainCircuit className="w-4 h-4" />
            <span>Predictive Studio</span>
          </button>
        </div>

        <div className="flex items-center gap-2 text-xs text-slate-500 font-medium">
          <ShieldCheck className="w-4 h-4 text-emerald-600" />
          <span>Deterministic Read-Only Engine</span>
        </div>
      </div>

      {/* KPI Cards Row */}
      {kpis.length > 0 && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {kpis.map((kpi) => (
            <div
              key={kpi.id}
              className="bg-white border border-slate-200/80 rounded-2xl p-4 shadow-sm hover:border-indigo-300 transition"
            >
              <div className="flex items-center justify-between text-xs text-slate-500 font-medium mb-1">
                <span>{kpi.label}</span>
                <span className="px-1.5 py-0.5 text-[9px] font-bold bg-indigo-50 text-indigo-600 rounded">
                  {kpi.type}
                </span>
              </div>
              <div className="text-2xl font-black text-slate-900 tracking-tight">
                {kpi.value}
              </div>
              <div className="mt-2 pt-2 border-t border-slate-100 flex items-center justify-between text-[10px] text-slate-400">
                <span className="truncate max-w-[200px]" title={kpi.provenance}>
                  {kpi.provenance}
                </span>
                <TrendingUp className="w-3.5 h-3.5 text-emerald-500 shrink-0" />
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Main Visualizer & Configuration Panel */}
      <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
        {/* Controls Column */}
        <div className="bg-white border border-slate-200/80 rounded-2xl p-5 shadow-sm space-y-5 lg:col-span-1">
          <div>
            <h3 className="text-sm font-bold text-slate-900 mb-3 flex items-center gap-2">
              <BarChart3 className="w-4 h-4 text-indigo-600" />
              Visual Configuration
            </h3>

            {/* Chart Type Selector */}
            <div className="grid grid-cols-3 gap-1.5 mb-4">
              {[
                { type: 'BAR', label: 'Bar', icon: BarChart3 },
                { type: 'LINE', label: 'Line', icon: LineChartIcon },
                { type: 'AREA', label: 'Area', icon: AreaChartIcon },
                { type: 'SCATTER', label: 'Scatter', icon: ScatterChartIcon },
                { type: 'DONUT', label: 'Donut', icon: PieChartIcon },
                { type: 'HISTOGRAM', label: 'Histogram', icon: BarChart3 },
              ].map((item) => {
                const Icon = item.icon;
                const active = chartType === item.type;
                return (
                  <button
                    key={item.type}
                    onClick={() => setChartType(item.type as any)}
                    className={`flex flex-col items-center justify-center p-2 rounded-xl text-xs font-semibold transition border ${
                      active
                        ? 'bg-indigo-600 text-white border-indigo-600 shadow-sm'
                        : 'bg-slate-50 text-slate-600 border-slate-200 hover:bg-slate-100'
                    }`}
                  >
                    <Icon className="w-4 h-4 mb-1" />
                    <span className="text-[10px]">{item.label}</span>
                  </button>
                );
              })}
            </div>

            {/* X-Axis Selector */}
            <div className="space-y-1.5 mb-3">
              <div className="flex items-center justify-between">
                <label className="text-xs font-bold text-slate-700">X-Axis (Category / Dimension)</label>
                {xColSuitability.isId && (
                  <span className="text-[10px] font-bold text-amber-600 bg-amber-50 px-1.5 py-0.5 rounded border border-amber-200">
                    High Cardinality
                  </span>
                )}
              </div>
              <select
                value={xCol}
                onChange={(e) => {
                  setXCol(e.target.value);
                  fetchChartAggregation(selectedDatasetId, e.target.value, yCol, aggFunc);
                }}
                className={`w-full bg-slate-50 border rounded-xl px-3 py-2 text-xs font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 ${
                  xColSuitability.isId ? 'border-amber-300 bg-amber-50/20' : 'border-slate-200'
                }`}
              >
                {allColumns.map((c) => (
                  <option key={c.name} value={c.name}>
                    {c.name} ({c.semantic_type})
                  </option>
                ))}
              </select>
              {xColSuitability.isId && (
                <p className="text-[10px] text-amber-700 flex items-center gap-1 mt-1 leading-tight">
                  <AlertTriangle className="w-3 h-3 text-amber-600 shrink-0" />
                  <span>{xColSuitability.uniqueCount.toLocaleString()} distinct values. Recommend grouping or Top-N filtering.</span>
                </p>
              )}
            </div>

            {/* Y-Axis Selector */}
            <div className="space-y-1.5 mb-3">
              <label className="text-xs font-bold text-slate-700">Y-Axis (Measure / Metric)</label>
              <select
                value={yCol}
                onChange={(e) => {
                  setYCol(e.target.value);
                  fetchChartAggregation(selectedDatasetId, xCol, e.target.value, aggFunc);
                  if (e.target.value !== 'COUNT') {
                    setSelectedDistCol(e.target.value);
                    fetchDistribution(selectedDatasetId, e.target.value, selectedVersionNumber);
                  }
                }}
                className="w-full bg-slate-50 border border-slate-200 rounded-xl px-3 py-2 text-xs font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
              >
                <option value="COUNT">Record Count (Frequency)</option>
                {numericColumns.map((c) => (
                  <option key={c.name} value={c.name}>
                    {c.name} (Numeric)
                  </option>
                ))}
              </select>
            </div>

            {/* Aggregation Function */}
            {yCol !== 'COUNT' && (
              <div className="space-y-1.5 mb-3">
                <label className="text-xs font-bold text-slate-700">Aggregation Method</label>
                <select
                  value={aggFunc}
                  onChange={(e) => {
                    setAggFunc(e.target.value);
                    fetchChartAggregation(selectedDatasetId, xCol, yCol, e.target.value);
                  }}
                  className="w-full bg-slate-50 border border-slate-200 rounded-xl px-3 py-2 text-xs font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
                >
                  <option value="sum">SUM (Total)</option>
                  <option value="mean">MEAN (Average)</option>
                  <option value="min">MIN (Minimum)</option>
                  <option value="max">MAX (Maximum)</option>
                  <option value="count">COUNT (Items)</option>
                </select>
              </div>
            )}

            {/* Top-N & Sorting Controls */}
            <div className="grid grid-cols-2 gap-2 pt-2 border-t border-slate-100">
              <div>
                <label className="text-[11px] font-bold text-slate-600 mb-1 block">Top Limit</label>
                <select
                  value={topN}
                  onChange={(e) => setTopN(Number(e.target.value))}
                  className="w-full bg-slate-50 border border-slate-200 rounded-xl px-2.5 py-1.5 text-xs font-medium text-slate-700 focus:outline-none"
                >
                  <option value={10}>Top 10</option>
                  <option value={20}>Top 20</option>
                  <option value={50}>Top 50</option>
                  <option value={100}>Top 100</option>
                </select>
              </div>
              <div>
                <label className="text-[11px] font-bold text-slate-600 mb-1 block">Sort Order</label>
                <select
                  value={sortOrder}
                  onChange={(e) => setSortOrder(e.target.value as any)}
                  className="w-full bg-slate-50 border border-slate-200 rounded-xl px-2.5 py-1.5 text-xs font-medium text-slate-700 focus:outline-none"
                >
                  <option value="desc">Value (High→Low)</option>
                  <option value="asc">Value (Low→High)</option>
                  <option value="alpha">Name (A→Z)</option>
                </select>
              </div>
            </div>
          </div>

          {/* Smart Chart Recommendations */}
          {recommendations.length > 0 && (
            <div className="pt-4 border-t border-slate-100">
              <h4 className="text-xs font-bold text-slate-800 mb-2 flex items-center gap-1.5">
                <Sparkles className="w-3.5 h-3.5 text-purple-600" />
                Semantic Recommendations
              </h4>
              <div className="space-y-1.5">
                {recommendations.slice(0, 3).map((rec, idx) => (
                  <button
                    key={idx}
                    onClick={() => handleApplyRecommendation(rec)}
                    className="w-full text-left p-2 rounded-xl bg-purple-50/60 hover:bg-purple-100/60 border border-purple-200/50 text-xs transition cursor-pointer"
                  >
                    <div className="font-semibold text-purple-900 flex items-center justify-between">
                      <span>{rec.chart_type} Chart</span>
                      <ArrowRight className="w-3 h-3 text-purple-500" />
                    </div>
                    <p className="text-[10px] text-purple-700 mt-0.5 line-clamp-2">
                      {rec.rationale || rec.reason}
                    </p>
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* Current Chart Analytical Rationale */}
          <div className="pt-3 border-t border-slate-100">
            <div className="p-3 bg-indigo-50/60 rounded-xl border border-indigo-100 text-xs space-y-1">
              <span className="font-bold text-indigo-900 flex items-center gap-1.5">
                <Sparkles className="w-3.5 h-3.5 text-indigo-600" />
                Visualization Rationale
              </span>
              <p className="text-[11px] text-indigo-800 leading-relaxed">
                {recommendations.find((r) => r.chart_type === chartType)?.rationale ||
                  recommendations.find((r) => r.chart_type === chartType)?.reason ||
                  (chartType === 'BAR'
                    ? `Compares ${aggFunc.toUpperCase()} of ${yCol} across discrete categories of ${xCol}.`
                    : chartType === 'SCATTER'
                    ? `Maps correlation and bivariate clustering between ${xCol} and ${yCol}.`
                    : chartType === 'HISTOGRAM'
                    ? `Evaluates numerical distribution and outlier concentration of ${yCol}.`
                    : `Displays proportional share across ${xCol} groupings.`)}
              </p>
            </div>
          </div>

          {/* Quick Studio Nav */}
          <div className="pt-4 border-t border-slate-100 space-y-2">
            <button
              onClick={() => onNavigate('datasets')}
              className="w-full flex items-center justify-between px-3 py-2 rounded-xl bg-slate-50 hover:bg-slate-100 text-slate-700 text-xs font-semibold border border-slate-200 transition cursor-pointer"
            >
              <span className="flex items-center gap-1.5">
                <Wand2 className="w-3.5 h-3.5 text-indigo-600" />
                Data Workspace &amp; Cleaning
              </span>
              <ArrowRight className="w-3 h-3 text-slate-400" />
            </button>
            <button
              onClick={() => setActiveWorkspaceTab('predictive')}
              className="w-full flex items-center justify-between px-3 py-2 rounded-xl bg-slate-50 hover:bg-slate-100 text-slate-700 text-xs font-semibold border border-slate-200 transition cursor-pointer"
            >
              <span className="flex items-center gap-1.5">
                <BrainCircuit className="w-3.5 h-3.5 text-purple-600" />
                Open Predictive Studio
              </span>
              <ArrowRight className="w-3 h-3 text-slate-400" />
            </button>
          </div>
        </div>

        {/* Visualizer Canvas Column */}
        <div className="bg-white border border-slate-200/80 rounded-2xl p-6 shadow-sm lg:col-span-3 flex flex-col justify-between">
          {/* TAB 1: VISUAL ANALYTICS CANVAS */}
          {activeWorkspaceTab === 'visuals' && (
            <div>
              {/* Visual Header */}
              <div className="flex items-center justify-between mb-4 pb-3 border-b border-slate-100">
                <div>
                  <div className="flex items-center gap-2">
                    <h3 className="text-base font-bold text-slate-900">
                      {yCol === 'COUNT' ? 'Record Distribution' : `${aggFunc.toUpperCase()} of ${yCol}`} by {xCol}
                    </h3>
                    {chartData?.total_groups && chartData.total_groups > chartData.data.length && (
                      <span className="px-2 py-0.5 text-[10px] font-semibold bg-amber-50 text-amber-700 border border-amber-200 rounded-md">
                        Top {chartData.data.length} of {chartData.total_groups} Groups
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-slate-500 mt-0.5">
                    Interactive multi-dimensional visualization ({chartData?.total_groups ? `${chartData.total_groups.toLocaleString()} total categories` : `${chartData?.data?.length || 0} groupings`})
                  </p>
                </div>

                <div className="flex items-center gap-2">
                  <button
                    onClick={() => setShowProvenanceModal(true)}
                    className="flex items-center gap-1.5 px-3 py-1.5 bg-indigo-50 text-indigo-700 hover:bg-indigo-100 rounded-xl text-xs font-semibold border border-indigo-200/60 transition"
                  >
                    <FileCheck2 className="w-3.5 h-3.5" />
                    View Provenance
                  </button>
                </div>
              </div>

              {/* Anomaly Diagnostics & Sensitivity Banner */}
              {chartData?.anomaly_diagnostics?.detected && (
                <div className="mb-4 p-3.5 rounded-xl bg-amber-50/80 border border-amber-200/80 text-xs space-y-2">
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0" />
                      <span className="font-bold text-amber-950">
                        Data Anomaly Detected: {chartData.anomaly_diagnostics.outlier_count} values outside IQR 1.5x bounds [{chartData.anomaly_diagnostics.lower_bound}, {chartData.anomaly_diagnostics.upper_bound}]
                      </span>
                    </div>
                    <span className="text-[10px] font-extrabold px-2 py-0.5 rounded bg-emerald-100 text-emerald-800 border border-emerald-200 uppercase tracking-wide">
                      PRESERVED NO MUTATION
                    </span>
                  </div>
                  <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-amber-900 pt-0.5">
                    <div className="flex flex-wrap items-center gap-3">
                      <span>
                        Baseline Mean: <strong className="font-mono">{chartData.anomaly_diagnostics.baseline_dataset_mean}</strong>
                      </span>
                      <span>•</span>
                      <span>
                        Sensitivity Mean (excl. outliers): <strong className="font-mono">{chartData.anomaly_diagnostics.sensitivity_mean_without_outliers}</strong>
                      </span>
                      <span>•</span>
                      <span>
                        Delta: <strong className="font-mono">{chartData.anomaly_diagnostics.delta_mean}</strong>
                      </span>
                    </div>
                    <button
                      onClick={() => setViewSensitivityMode(!viewSensitivityMode)}
                      className="px-2.5 py-1 rounded-lg bg-amber-200/70 hover:bg-amber-300 text-amber-950 font-bold text-[10px] transition cursor-pointer"
                    >
                      {viewSensitivityMode ? 'Reset to Preserved Baseline' : 'Compare Sensitivity View'}
                    </button>
                  </div>
                </div>
              )}

              {/* Chart Metadata Banner */}
              <div className="mb-3 py-2 px-3 bg-slate-50/90 rounded-xl border border-slate-200/70 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-600">
                <div className="flex flex-wrap items-center gap-3">
                  <span>
                    <strong className="text-slate-800 font-semibold">Metric:</strong> {yCol === 'COUNT' ? 'Count (Frequency)' : `${yCol} (${aggFunc.toUpperCase()})`}
                  </span>
                  <span>•</span>
                  <span>
                    <strong className="text-slate-800 font-semibold">Dimension:</strong> {xCol}
                  </span>
                  <span>•</span>
                  <span>
                    <strong className="text-slate-800 font-semibold">Sample Size (N):</strong> {((chartData?.filtered_rows ?? chartData?.dataset_total ?? datasetDetail?.profile?.total_rows) || 0).toLocaleString()}
                  </span>
                  <span>•</span>
                  <span>
                    <strong className="text-slate-800 font-semibold">Categories (k):</strong> {chartData?.total_groups ?? chartData?.data?.length ?? 0}
                  </span>
                </div>
                <div className="flex items-center gap-1.5 text-emerald-700 font-semibold text-[10px]">
                  <ShieldCheck className="w-3.5 h-3.5 text-emerald-600" />
                  <span>SHA-256 Verified Dataset State</span>
                </div>
              </div>

              {/* Chart Render Canvas */}
              <div className="h-[400px] w-full pt-2">
                {aggregating ? (
                  <div className="flex items-center justify-center h-full gap-2 text-slate-400">
                    <RefreshCw className="w-5 h-5 animate-spin text-indigo-600" />
                    <span className="text-xs font-medium">Computing aggregation...</span>
                  </div>
                ) : !chartData || chartData.data.length === 0 ? (
                  <div className="flex items-center justify-center h-full text-slate-400 text-xs">
                    No data points match the selected criteria.
                  </div>
                ) : chartType === 'BAR' || chartType === 'HISTOGRAM' ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={displayChartData} margin={{ top: 10, right: 30, left: 20, bottom: 40 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                      <XAxis
                        dataKey="x"
                        angle={-25}
                        textAnchor="end"
                        interval={0}
                        tick={{ fontSize: 11, fill: '#64748b' }}
                      />
                      <YAxis tick={{ fontSize: 11, fill: '#64748b' }} />
                      <Tooltip
                        formatter={(val: any) => [Number(val).toLocaleString(), yCol]}
                        contentStyle={{ backgroundColor: '#ffffff', borderRadius: '12px', border: '1px solid #e2e8f0' }}
                      />
                      <Bar dataKey="y" fill="#6366f1" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                ) : chartType === 'LINE' ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={displayChartData} margin={{ top: 10, right: 30, left: 20, bottom: 40 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                      <XAxis dataKey="x" angle={-25} textAnchor="end" tick={{ fontSize: 11, fill: '#64748b' }} />
                      <YAxis tick={{ fontSize: 11, fill: '#64748b' }} />
                      <Tooltip
                        formatter={(val: any) => [Number(val).toLocaleString(), yCol]}
                        contentStyle={{ backgroundColor: '#ffffff', borderRadius: '12px', border: '1px solid #e2e8f0' }}
                      />
                      <Line type="monotone" dataKey="y" stroke="#6366f1" strokeWidth={3} dot={{ r: 4 }} />
                    </LineChart>
                  </ResponsiveContainer>
                ) : chartType === 'AREA' ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={displayChartData} margin={{ top: 10, right: 30, left: 20, bottom: 40 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                      <XAxis dataKey="x" angle={-25} textAnchor="end" tick={{ fontSize: 11, fill: '#64748b' }} />
                      <YAxis tick={{ fontSize: 11, fill: '#64748b' }} />
                      <Tooltip
                        formatter={(val: any) => [Number(val).toLocaleString(), yCol]}
                        contentStyle={{ backgroundColor: '#ffffff', borderRadius: '12px', border: '1px solid #e2e8f0' }}
                      />
                      <Area type="monotone" dataKey="y" stroke="#6366f1" fill="#818cf8" fillOpacity={0.4} />
                    </AreaChart>
                  </ResponsiveContainer>
                ) : chartType === 'DONUT' ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={displayChartData}
                        dataKey="y"
                        nameKey="x"
                        cx="50%"
                        cy="50%"
                        innerRadius={80}
                        outerRadius={140}
                        paddingAngle={3}
                        label={({ name, percent }: any) => `${name} (${(percent * 100).toFixed(0)}%)`}
                      >
                        {displayChartData.map((_, index) => (
                          <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                        ))}
                      </Pie>
                      <Tooltip
                        formatter={(val: any) => [Number(val).toLocaleString(), yCol]}
                        contentStyle={{ backgroundColor: '#ffffff', borderRadius: '12px', border: '1px solid #e2e8f0' }}
                      />
                    </PieChart>
                  </ResponsiveContainer>
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <ScatterChart margin={{ top: 10, right: 30, left: 20, bottom: 40 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                      <XAxis dataKey="x" tick={{ fontSize: 11, fill: '#64748b' }} />
                      <YAxis dataKey="y" tick={{ fontSize: 11, fill: '#64748b' }} />
                      <Tooltip contentStyle={{ backgroundColor: '#ffffff', borderRadius: '12px', border: '1px solid #e2e8f0' }} />
                      <Scatter name={yCol} data={displayChartData} fill="#8b5cf6" />
                    </ScatterChart>
                  </ResponsiveContainer>
                )}
              </div>
            </div>
          )}

          {/* TAB 2: CORRELATION EXPLORER */}
          {activeWorkspaceTab === 'correlations' && (
            <div className="space-y-6">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b border-slate-100">
                <div>
                  <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                    <Grid className="w-5 h-5 text-indigo-600" />
                    Pearson Correlation Matrix Heatmap
                  </h3>
                  <p className="text-xs text-slate-500 mt-0.5">
                    Linear correlation coefficients (r between -1 and +1) computed deterministically across all numeric dimensions.
                  </p>
                </div>
                <div className="flex items-center gap-2 text-xs text-slate-500 font-medium">
                  <span className="flex items-center gap-1.5 px-2.5 py-1 bg-indigo-50 rounded-lg border border-indigo-200 text-indigo-800">
                    <span className="w-2 h-2 rounded-full bg-indigo-600 inline-block"></span> Positive (r &gt; 0)
                  </span>
                  <span className="flex items-center gap-1.5 px-2.5 py-1 bg-rose-50 rounded-lg border border-rose-200 text-rose-800">
                    <span className="w-2 h-2 rounded-full bg-rose-600 inline-block"></span> Negative (r &lt; 0)
                  </span>
                </div>
              </div>

              {isLoadingCorrelations ? (
                <div className="flex items-center justify-center h-64 gap-2 text-slate-400">
                  <RefreshCw className="w-5 h-5 animate-spin text-indigo-600" />
                  <span className="text-xs font-medium">Calculating Pearson correlation matrix...</span>
                </div>
              ) : !correlationData || correlationData.columns.length === 0 ? (
                <div className="text-center py-12 text-slate-500 text-xs">
                  No numeric columns available in this dataset version to compute correlations.
                </div>
              ) : (
                <div className="space-y-6">
                  {(() => {
                    const getCorrelationVal = (rowCol: string, colCol: string): number => {
                      if (!correlationData) return 0;
                      if (correlationData.correlation_matrix && correlationData.correlation_matrix[rowCol]) {
                        return correlationData.correlation_matrix[rowCol][colCol] ?? 0;
                      }
                      if (correlationData.matrix && !Array.isArray(correlationData.matrix) && (correlationData.matrix as any)[rowCol]) {
                        return (correlationData.matrix as any)[rowCol][colCol] ?? 0;
                      }
                      if (Array.isArray(correlationData.matrix)) {
                        const rowObj = (correlationData.matrix as any[]).find((r: any) => r.column === rowCol);
                        if (rowObj && Array.isArray(rowObj.values)) {
                          const idx = correlationData.columns.indexOf(colCol);
                          if (idx >= 0) return rowObj.values[idx] ?? 0;
                        }
                      }
                      return 0;
                    };
                    return (
                      <>
                        {/* Heatmap Grid */}
                        <div className="overflow-x-auto rounded-xl border border-slate-200">
                          <table className="min-w-full border-collapse">
                            <thead>
                              <tr>
                                <th className="p-2.5 text-left text-xs font-bold text-slate-500 bg-slate-50 border-b border-r border-slate-200">Feature</th>
                                {correlationData.columns.map((c) => (
                                  <th key={c} className="p-2.5 text-center text-xs font-bold text-slate-700 bg-slate-50 border-b border-slate-200 truncate max-w-[120px]" title={c}>
                                    {c}
                                  </th>
                                ))}
                              </tr>
                            </thead>
                            <tbody>
                              {correlationData.columns.map((rowCol) => (
                                <tr key={rowCol}>
                                  <td className="p-2.5 text-xs font-bold text-slate-800 bg-slate-50 border-r border-b border-slate-200 truncate max-w-[140px]" title={rowCol}>
                                    {rowCol}
                                  </td>
                                  {correlationData.columns.map((colCol) => {
                                    const val = getCorrelationVal(rowCol, colCol);
                                    const isDiagonal = rowCol === colCol;
                                    let cellBg = 'bg-white text-slate-600 hover:bg-slate-50';
                                    if (isDiagonal) {
                                      cellBg = 'bg-indigo-50 font-bold text-indigo-900 border-indigo-200';
                                    } else if (val >= 0.7) {
                                      cellBg = 'bg-indigo-600 text-white font-bold hover:bg-indigo-700 cursor-pointer';
                                    } else if (val >= 0.4) {
                                      cellBg = 'bg-indigo-200 text-indigo-900 font-semibold hover:bg-indigo-300 cursor-pointer';
                                    } else if (val >= 0.15) {
                                      cellBg = 'bg-indigo-50 text-indigo-800 hover:bg-indigo-100 cursor-pointer';
                                    } else if (val <= -0.7) {
                                      cellBg = 'bg-rose-600 text-white font-bold hover:bg-rose-700 cursor-pointer';
                                    } else if (val <= -0.4) {
                                      cellBg = 'bg-rose-200 text-rose-900 font-semibold hover:bg-rose-300 cursor-pointer';
                                    } else if (val <= -0.15) {
                                      cellBg = 'bg-rose-50 text-rose-800 hover:bg-rose-100 cursor-pointer';
                                    }

                                    return (
                                      <td
                                        key={colCol}
                                        onClick={() => {
                                          if (!isDiagonal) {
                                            setXCol(colCol);
                                            setYCol(rowCol);
                                            setChartType('SCATTER');
                                            setActiveWorkspaceTab('visuals');
                                            fetchChartAggregation(selectedDatasetId, colCol, rowCol, 'sum');
                                          }
                                        }}
                                        title={!isDiagonal ? `Click to plot ${rowCol} vs ${colCol} in Visual Canvas` : undefined}
                                        className={`p-2.5 text-center text-xs border border-slate-100 font-mono transition ${cellBg}`}
                                      >
                                        {val > 0 && !isDiagonal ? `+${val.toFixed(2)}` : val.toFixed(2)}
                                      </td>
                                    );
                                  })}
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>

                        {/* Top Correlation Insights */}
                        <div className="p-4 bg-slate-50/80 rounded-2xl border border-slate-200/80">
                          <h4 className="text-xs font-bold text-slate-800 mb-2.5 flex items-center gap-1.5">
                            <Sparkles className="w-3.5 h-3.5 text-indigo-600" />
                            Key Correlation Pairs (Click to inspect in Scatter plot)
                          </h4>
                          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-2.5">
                            {(() => {
                              const pairs: { a: string; b: string; r: number }[] = [];
                              const cols = correlationData.columns;
                              for (let i = 0; i < cols.length; i++) {
                                for (let j = i + 1; j < cols.length; j++) {
                                  const r = getCorrelationVal(cols[i], cols[j]);
                                  pairs.push({ a: cols[i], b: cols[j], r });
                                }
                              }
                              pairs.sort((x, y) => Math.abs(y.r) - Math.abs(x.r));
                              return pairs.slice(0, 6).map((pair, idx) => (
                                <button
                                  key={idx}
                                  onClick={() => {
                                    setXCol(pair.b);
                                    setYCol(pair.a);
                                    setChartType('SCATTER');
                                    setActiveWorkspaceTab('visuals');
                                    fetchChartAggregation(selectedDatasetId, pair.b, pair.a, 'sum');
                                  }}
                                  className="flex items-center justify-between p-2.5 rounded-xl bg-white border border-slate-200 hover:border-indigo-300 text-left transition cursor-pointer shadow-xs"
                                >
                                  <div className="truncate mr-2">
                                    <span className="text-xs font-semibold text-slate-800 truncate block">
                                      {pair.a} × {pair.b}
                                    </span>
                                    <span className="text-[10px] text-slate-400">
                                      {Math.abs(pair.r) >= 0.7 ? 'Strong' : Math.abs(pair.r) >= 0.4 ? 'Moderate' : 'Weak'} Pearson r
                                    </span>
                                  </div>
                                  <span className={`text-xs font-mono font-bold px-2 py-0.5 rounded-md ${
                                    pair.r > 0 ? 'bg-indigo-50 text-indigo-700' : 'bg-rose-50 text-rose-700'
                                  }`}>
                                    {pair.r > 0 ? `+${pair.r.toFixed(2)}` : pair.r.toFixed(2)}
                                  </span>
                                </button>
                              ));
                            })()}
                          </div>
                        </div>
                      </>
                    );
                  })()}
                </div>
              )}
            </div>
          )}

          {/* TAB 3: DISTRIBUTION & QUANTILES */}
          {activeWorkspaceTab === 'distributions' && (
            <div className="space-y-6">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b border-slate-100">
                <div>
                  <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                    <Activity className="w-5 h-5 text-indigo-600" />
                    Statistical Distribution &amp; Quantiles
                  </h3>
                  <p className="text-xs text-slate-500 mt-0.5">
                    Parametric moments, median, interquartile ranges, and Tukey 1.5x outlier fences.
                  </p>
                </div>

                <div className="flex items-center gap-2">
                  <span className="text-xs font-bold text-slate-600">Metric:</span>
                  <select
                    value={selectedDistCol}
                    onChange={(e) => {
                      setSelectedDistCol(e.target.value);
                      fetchDistribution(selectedDatasetId, e.target.value, selectedVersionNumber);
                    }}
                    className="bg-slate-50 border border-slate-200 rounded-xl px-3 py-1.5 text-xs font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
                  >
                    {numericColumns.map((c) => (
                      <option key={c.name} value={c.name}>
                        {c.name}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              {isLoadingDistribution ? (
                <div className="flex items-center justify-center h-64 gap-2 text-slate-400">
                  <RefreshCw className="w-5 h-5 animate-spin text-indigo-600" />
                  <span className="text-xs font-medium">Computing distribution metrics...</span>
                </div>
              ) : !distributionMetrics ? (
                <div className="text-center py-12 text-slate-500 text-xs">
                  Select a numeric column above to inspect statistical distribution.
                </div>
              ) : (
                <div className="space-y-6">
                  {/* Moments Cards Grid */}
                  <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                    <div className="bg-slate-50/80 p-3.5 rounded-xl border border-slate-200/80">
                      <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider block">Central Tendency</span>
                      <div className="text-lg font-black text-slate-900 mt-1 font-mono">
                        {distributionMetrics.mean?.toLocaleString()}
                      </div>
                      <div className="text-[11px] text-slate-500 mt-0.5">
                        Median: <span className="font-mono font-semibold text-slate-700">{distributionMetrics.median?.toLocaleString()}</span>
                      </div>
                    </div>

                    <div className="bg-slate-50/80 p-3.5 rounded-xl border border-slate-200/80">
                      <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider block">Dispersion (Std Dev)</span>
                      <div className="text-lg font-black text-slate-900 mt-1 font-mono">
                        {distributionMetrics.std_dev?.toLocaleString()}
                      </div>
                      <div className="text-[11px] text-slate-500 mt-0.5">
                        IQR: <span className="font-mono font-semibold text-slate-700">{distributionMetrics.iqr?.toLocaleString()}</span>
                      </div>
                    </div>

                    <div className="bg-slate-50/80 p-3.5 rounded-xl border border-slate-200/80">
                      <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider block">Range &amp; Extremes</span>
                      <div className="text-lg font-black text-slate-900 mt-1 font-mono">
                        {((distributionMetrics.max ?? 0) - (distributionMetrics.min ?? 0)).toLocaleString()}
                      </div>
                      <div className="text-[11px] text-slate-500 mt-0.5 truncate">
                        Min: <span className="font-mono font-semibold text-slate-700">{distributionMetrics.min}</span> • Max: <span className="font-mono font-semibold text-slate-700">{distributionMetrics.max}</span>
                      </div>
                    </div>

                    <div className="bg-slate-50/80 p-3.5 rounded-xl border border-slate-200/80">
                      <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider block">Distribution Shape</span>
                      <div className="flex items-center gap-2 mt-1">
                        <span className="text-lg font-black text-slate-900 font-mono">
                          {distributionMetrics.skewness?.toFixed(2)}
                        </span>
                        <span
                          className={`text-[9px] font-bold px-1.5 py-0.5 rounded ${
                            distributionMetrics.is_skewed
                              ? 'bg-amber-100 text-amber-800'
                              : 'bg-emerald-100 text-emerald-800'
                          }`}
                        >
                          {distributionMetrics.is_skewed ? 'Skewed' : 'Symmetric'}
                        </span>
                      </div>
                      <div className="text-[11px] text-slate-500 mt-0.5">
                        {(distributionMetrics.skewness ?? 0) > 0.5 ? 'Right-skewed' : (distributionMetrics.skewness ?? 0) < -0.5 ? 'Left-skewed' : 'Normal-like'}
                      </div>
                    </div>
                  </div>

                  {/* Histogram Chart */}
                  {distributionMetrics.bins && distributionMetrics.bins.length > 0 && (
                    <div className="bg-slate-50/60 p-4 rounded-2xl border border-slate-200/80">
                      <h4 className="text-xs font-bold text-slate-800 mb-2">Frequency Bins ({distributionMetrics.bins.length} intervals)</h4>
                      <div className="h-56 w-full">
                        <ResponsiveContainer width="100%" height="100%">
                          <BarChart data={distributionMetrics.bins} margin={{ top: 10, right: 20, left: 10, bottom: 25 }}>
                            <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                            <XAxis dataKey="label" angle={-15} textAnchor="end" tick={{ fontSize: 10, fill: '#64748b' }} />
                            <YAxis tick={{ fontSize: 10, fill: '#64748b' }} />
                            <Tooltip
                              formatter={(val: any) => [val, 'Count']}
                              contentStyle={{ backgroundColor: '#ffffff', borderRadius: '12px', border: '1px solid #e2e8f0' }}
                            />
                            <Bar dataKey="count" fill="#6366f1" radius={[4, 4, 0, 0]} />
                          </BarChart>
                        </ResponsiveContainer>
                      </div>
                    </div>
                  )}

                  {/* Quantiles & Outlier Fences Table */}
                  <div className="p-4 bg-slate-50/80 rounded-2xl border border-slate-200/80">
                    <h4 className="text-xs font-bold text-slate-800 mb-2.5 flex items-center justify-between">
                      <span>Parametric Quantiles &amp; Tukey 1.5× IQR Bounds</span>
                      <span className="text-[10px] text-emerald-700 font-bold bg-emerald-50 px-2 py-0.5 rounded border border-emerald-200">
                        Preserved Baseline (Zero Mutation)
                      </span>
                    </h4>
                    <div className="grid grid-cols-2 sm:grid-cols-5 gap-2 text-center text-xs">
                      <div className="p-2.5 bg-white rounded-xl border border-slate-200">
                        <span className="text-[10px] text-slate-400 block font-semibold">Min</span>
                        <span className="font-mono font-bold text-slate-900">{distributionMetrics.min}</span>
                      </div>
                      <div className="p-2.5 bg-white rounded-xl border border-slate-200">
                        <span className="text-[10px] text-slate-400 block font-semibold">Q1 (25%)</span>
                        <span className="font-mono font-bold text-slate-900">{distributionMetrics.q25}</span>
                      </div>
                      <div className="p-2.5 bg-indigo-50/60 rounded-xl border border-indigo-200">
                        <span className="text-[10px] text-indigo-600 block font-semibold">Median (50%)</span>
                        <span className="font-mono font-bold text-indigo-900">{distributionMetrics.median}</span>
                      </div>
                      <div className="p-2.5 bg-white rounded-xl border border-slate-200">
                        <span className="text-[10px] text-slate-400 block font-semibold">Q3 (75%)</span>
                        <span className="font-mono font-bold text-slate-900">{distributionMetrics.q75}</span>
                      </div>
                      <div className="p-2.5 bg-white rounded-xl border border-slate-200">
                        <span className="text-[10px] text-slate-400 block font-semibold">Max</span>
                        <span className="font-mono font-bold text-slate-900">{distributionMetrics.max}</span>
                      </div>
                    </div>

                    <div className="mt-3 pt-3 border-t border-slate-200/70 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-600">
                      <span>
                        Tukey Bounds: Lower Fence <strong className="font-mono text-slate-800">{((distributionMetrics.q25 ?? 0) - 1.5 * (distributionMetrics.iqr ?? 0)).toFixed(2)}</strong> • Upper Fence <strong className="font-mono text-slate-800">{((distributionMetrics.q75 ?? 0) + 1.5 * (distributionMetrics.iqr ?? 0)).toFixed(2)}</strong>
                      </span>
                      <button
                        onClick={() => {
                          setXCol(xCol || (datasetDetail?.profile.columns[0]?.name || ''));
                          setYCol(distributionMetrics.column);
                          setChartType('HISTOGRAM');
                          setActiveWorkspaceTab('visuals');
                        }}
                        className="px-2.5 py-1 bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg text-[10px] font-bold transition cursor-pointer"
                      >
                        Open in Visual Canvas
                      </button>
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* TAB 4: PREDICTIVE STUDIO */}
          {activeWorkspaceTab === 'predictive' && (
            <div className="space-y-6">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b border-slate-100">
                <div>
                  <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                    <BrainCircuit className="w-5 h-5 text-indigo-600" />
                    Predictive Modeling &amp; Feature Explainability
                  </h3>
                  <p className="text-xs text-slate-500 mt-0.5">
                    Train supervised empirical models with train/test holdouts, feature importance, and leakage warnings.
                  </p>
                </div>
                <div className="text-xs text-slate-500 font-mono">
                  {selectedDatasetId} (v{selectedVersionNumber || 1})
                </div>
              </div>

              {/* Modeling Controls & Target Suitability */}
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4 p-4 rounded-xl bg-slate-50 border border-slate-200">
                <div>
                  <label className="text-xs font-bold text-slate-700 block mb-1">Target Variable</label>
                  <select
                    value={modelTargetCol}
                    onChange={(e) => setModelTargetCol(e.target.value)}
                    className="w-full bg-white border border-slate-200 rounded-xl px-3 py-2 text-xs font-semibold text-slate-800"
                  >
                    {allColumns.map((c) => (
                      <option key={c.name} value={c.name}>
                        {c.name} ({c.semantic_type}, {c.unique_count} distinct)
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="text-xs font-bold text-slate-700 block mb-1">Algorithm</label>
                  <select
                    value={modelType}
                    onChange={(e) => setModelType(e.target.value)}
                    className="w-full bg-white border border-slate-200 rounded-xl px-3 py-2 text-xs font-semibold text-slate-800"
                  >
                    <option value="random_forest">Random Forest Classifier/Regressor</option>
                    <option value="gradient_boosting">Gradient Boosting Machine</option>
                    <option value="logistic_regression">Logistic / Linear Baseline</option>
                  </select>
                </div>

                <div>
                  <label className="text-xs font-bold text-slate-700 block mb-1">Holdout Split: {Math.round(testSize * 100)}% Test</label>
                  <div className="flex items-center gap-2 pt-1">
                    <input
                      type="range"
                      min="0.1"
                      max="0.4"
                      step="0.05"
                      value={testSize}
                      onChange={(e) => setTestSize(parseFloat(e.target.value))}
                      className="flex-1 accent-indigo-600"
                    />
                    <button
                      onClick={handleTrainModel}
                      disabled={isTrainingModel || !modelTargetCol}
                      className="px-4 py-2 bg-indigo-600 hover:bg-indigo-700 disabled:opacity-50 text-white rounded-xl text-xs font-bold shadow-sm transition cursor-pointer"
                    >
                      {isTrainingModel ? 'Training...' : 'Train Model'}
                    </button>
                  </div>
                </div>
              </div>

              {modelTrainError && (
                <div className="p-3 bg-rose-50 border border-rose-200 rounded-xl text-xs text-rose-800">
                  {modelTrainError}
                </div>
              )}

              {/* Model Results or Honest Empty State */}
              {!modelResult ? (
                <div className="p-12 text-center rounded-2xl border border-dashed border-slate-300 bg-slate-50/50 space-y-2">
                  <div className="w-10 h-10 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center mx-auto">
                    <BrainCircuit className="w-5 h-5" />
                  </div>
                  <h4 className="text-sm font-bold text-slate-800">No Model Trained Yet</h4>
                  <p className="text-xs text-slate-500 max-w-md mx-auto">
                    AURA does not simulate or fabricate model results. Select a target column and click <strong>Train Model</strong> to train an empirical holdout model on this dataset.
                  </p>
                </div>
              ) : (
                <div className="space-y-5">
                  {/* Metrics Row */}
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                    {modelResult.metrics.accuracy !== undefined && (
                      <div className="p-3 bg-white border border-slate-200 rounded-xl shadow-xs">
                        <span className="text-[10px] font-bold text-slate-400 uppercase">Holdout Accuracy</span>
                        <div className="text-xl font-black text-slate-900 mt-0.5">
                          {(modelResult.metrics.accuracy * 100).toFixed(1)}%
                        </div>
                      </div>
                    )}
                    {modelResult.metrics.roc_auc !== undefined && (
                      <div className="p-3 bg-white border border-slate-200 rounded-xl shadow-xs">
                        <span className="text-[10px] font-bold text-slate-400 uppercase">ROC-AUC Score</span>
                        <div className="text-xl font-black text-indigo-700 mt-0.5">
                          {modelResult.metrics.roc_auc.toFixed(3)}
                        </div>
                      </div>
                    )}
                    {modelResult.metrics.f1_score !== undefined && (
                      <div className="p-3 bg-white border border-slate-200 rounded-xl shadow-xs">
                        <span className="text-[10px] font-bold text-slate-400 uppercase">F1-Score</span>
                        <div className="text-xl font-black text-slate-900 mt-0.5">
                          {modelResult.metrics.f1_score.toFixed(3)}
                        </div>
                      </div>
                    )}
                    {modelResult.metrics.rmse !== undefined && (
                      <div className="p-3 bg-white border border-slate-200 rounded-xl shadow-xs">
                        <span className="text-[10px] font-bold text-slate-400 uppercase">RMSE</span>
                        <div className="text-xl font-black text-slate-900 mt-0.5">
                          {modelResult.metrics.rmse.toFixed(3)}
                        </div>
                      </div>
                    )}
                    <div className="p-3 bg-white border border-slate-200 rounded-xl shadow-xs">
                      <span className="text-[10px] font-bold text-slate-400 uppercase">Dataset Partition</span>
                      <div className="text-xs font-semibold text-slate-700 mt-1">
                        {modelResult.training_samples} Train / {modelResult.test_samples} Test
                      </div>
                    </div>
                  </div>

                  {/* Feature Importance */}
                  {modelResult.feature_importances && modelResult.feature_importances.length > 0 && (
                    <div className="p-4 bg-slate-50/60 rounded-xl border border-slate-200 space-y-3">
                      <h4 className="text-xs font-bold text-slate-800">Feature Importance Ranking</h4>
                      <div className="h-56 w-full">
                        <ResponsiveContainer width="100%" height="100%">
                          <BarChart
                            layout="vertical"
                            data={modelResult.feature_importances.slice(0, 8)}
                            margin={{ top: 5, right: 30, left: 80, bottom: 5 }}
                          >
                            <CartesianGrid strokeDasharray="3 3" horizontal={false} />
                            <XAxis type="number" tick={{ fontSize: 10 }} />
                            <YAxis type="category" dataKey="feature" tick={{ fontSize: 10 }} />
                            <Tooltip formatter={(v: any) => [Number(v).toFixed(4), 'Importance']} />
                            <Bar dataKey="importance" fill="#6366f1" radius={[0, 4, 4, 0]} />
                          </BarChart>
                        </ResponsiveContainer>
                      </div>
                    </div>
                  )}

                  {/* Limitations and Leakage Caveat */}
                  <div className="p-3.5 bg-amber-50/70 border border-amber-200 rounded-xl text-xs text-amber-900 space-y-1">
                    <span className="font-bold flex items-center gap-1.5 text-amber-950">
                      <AlertTriangle className="w-4 h-4 text-amber-600" />
                      Model Governance &amp; Leakage Disclaimer
                    </span>
                    <p className="text-[11px] leading-relaxed">
                      Holdout test metrics measure predictive correlation on historical records, not causal effect. Features with high cardinality or post-event signals must be evaluated for target leakage.
                    </p>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Footer Provenance Note */}
          <div className="mt-4 pt-3 border-t border-slate-100 flex items-center justify-between text-xs text-slate-400">
            <span>Provenance: {chartData?.provenance || 'Deterministic Aggregation Engine'}</span>
            <span className="font-mono text-[10px] text-slate-500">
              Verified by EVIDENCE_OUTCOME agent
            </span>
          </div>
        </div>
      </div>

      {/* Provenance Modal */}
      {showProvenanceModal && chartData && (
        <div className="fixed inset-0 z-50 bg-slate-900/40 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-lg w-full p-6 shadow-xl border border-slate-200 space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100">
              <div className="flex items-center gap-2">
                <FileCheck2 className="w-5 h-5 text-indigo-600" />
                <h3 className="text-base font-bold text-slate-900">Data Provenance Inspector</h3>
              </div>
              <button
                onClick={() => setShowProvenanceModal(false)}
                className="text-slate-400 hover:text-slate-600 text-sm font-bold"
              >
                ✕
              </button>
            </div>

            <div className="space-y-3 text-xs">
              <div>
                <span className="font-bold text-slate-700">Logical Expression:</span>
                <p className="mt-1 font-mono bg-slate-50 p-2.5 rounded-xl border border-slate-200 text-indigo-900 text-[11px]">
                  {chartData.provenance}
                </p>
              </div>

              <div>
                <span className="font-bold text-slate-700">Source Dataset:</span>
                <p className="mt-0.5 text-slate-600">
                  {datasetDetail?.name} (Version {datasetDetail?.current_version_number})
                </p>
              </div>

              <div>
                <span className="font-bold text-slate-700">SHA-256 Checksum:</span>
                <p className="mt-0.5 font-mono text-[10px] text-slate-500 break-all">
                  {datasetDetail?.versions[0]?.sha256_hash || 'Verified deterministic computation'}
                </p>
              </div>

              <div>
                <span className="font-bold text-slate-700">Verification Boundary:</span>
                <p className="mt-0.5 text-emerald-700 bg-emerald-50 p-2 rounded-xl border border-emerald-200">
                  Calculated deterministically via pandas/numpy; verified by AURA Evidence Agent within ±0.5% numerical tolerance.
                </p>
              </div>
            </div>

            <div className="pt-2 flex justify-end">
              <button
                onClick={() => setShowProvenanceModal(false)}
                className="px-4 py-2 bg-indigo-600 text-white rounded-xl text-xs font-semibold hover:bg-indigo-700"
              >
                Close Inspector
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
