import { useQuery } from '@tanstack/react-query';
import { BarChart, Bar, LineChart, Line, PieChart, Pie, Cell, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts';
import { TrendingUp, Clock, DollarSign, Users } from 'lucide-react';
import { metricsApi } from '../services/api';

const COLORS = ['#3B82F6', '#10B981', '#F59E0B', '#EF4444', '#8B5CF6'];

export default function DashboardPage() {
  const { data: metrics, isLoading } = useQuery({
    queryKey: ['metrics'],
    queryFn: metricsApi.getMetrics,
    refetchInterval: 5000,
  });

  if (isLoading) {
    return <div className="text-center py-12">Loading metrics...</div>;
  }

  if (!metrics) {
    return <div className="text-center py-12">No metrics available</div>;
  }

  const confusionData = Object.entries(metrics.classification.confusion_matrix.matrix).flatMap(
    ([actual, predictions]) =>
      Object.entries(predictions).map(([predicted, count]) => ({
        actual,
        predicted,
        count,
      }))
  );

  // Aggregate counts from all document types
  const confidenceChartData = metrics.confidence_distributions.length > 0
    ? metrics.confidence_distributions[0].bins.map((bin, idx) => {
        // Sum counts across all document types for this bin
        const totalClassification = metrics.confidence_distributions.reduce(
          (sum, dist) => sum + dist.classification_counts[idx],
          0
        );
        const totalExtraction = metrics.confidence_distributions.reduce(
          (sum, dist) => sum + dist.extraction_counts[idx],
          0
        );
        return {
          bin,
          classification: totalClassification,
          extraction: totalExtraction,
        };
      })
    : [];

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-gray-900">Metrics Dashboard</h1>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-6">
        <div className="bg-white shadow rounded-lg p-6">
          <div className="flex items-center">
            <TrendingUp className="w-8 h-8 text-blue-500" />
            <div className="ml-4">
              <p className="text-sm font-medium text-gray-600">Classification Accuracy</p>
              <p className="text-2xl font-bold text-gray-900">
                {(metrics.classification.accuracy * 100).toFixed(1)}%
              </p>
            </div>
          </div>
        </div>

        <div className="bg-white shadow rounded-lg p-6">
          <div className="flex items-center">
            <Clock className="w-8 h-8 text-green-500" />
            <div className="ml-4">
              <p className="text-sm font-medium text-gray-600">P95 Latency</p>
              <p className="text-2xl font-bold text-gray-900">
                {metrics.operational.p95_latency_ms.toFixed(0)}ms
              </p>
            </div>
          </div>
        </div>

        <div className="bg-white shadow rounded-lg p-6">
          <div className="flex items-center">
            <DollarSign className="w-8 h-8 text-yellow-500" />
            <div className="ml-4">
              <p className="text-sm font-medium text-gray-600">Avg Cost/Doc</p>
              <p className="text-2xl font-bold text-gray-900">
                ${metrics.operational.avg_cost_per_document.toFixed(4)}
              </p>
            </div>
          </div>
        </div>

        <div className="bg-white shadow rounded-lg p-6">
          <div className="flex items-center">
            <Users className="w-8 h-8 text-purple-500" />
            <div className="ml-4">
              <p className="text-sm font-medium text-gray-600">Review Rate</p>
              <p className="text-2xl font-bold text-gray-900">
                {(metrics.operational.human_review_rate * 100).toFixed(1)}%
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* Classification Metrics */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="bg-white shadow rounded-lg p-6">
          <h2 className="text-lg font-medium text-gray-900 mb-4">Classification Performance</h2>
          <div className="space-y-4">
            {Object.entries(metrics.classification.precision).map(([type, precision]) => (
              <div key={type}>
                <div className="flex justify-between text-sm mb-1">
                  <span className="text-gray-700">{type}</span>
                  <span className="text-gray-600">
                    P: {(precision * 100).toFixed(0)}% | R:{' '}
                    {((metrics.classification.recall[type] || 0) * 100).toFixed(0)}%
                  </span>
                </div>
                <div className="w-full bg-gray-200 rounded-full h-2">
                  <div
                    className="bg-blue-600 h-2 rounded-full"
                    style={{ width: `${precision * 100}%` }}
                  ></div>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="bg-white shadow rounded-lg p-6">
          <h2 className="text-lg font-medium text-gray-900 mb-4">Extraction Quality</h2>
          <div className="space-y-4">
            <div className="flex justify-between items-center">
              <span className="text-sm text-gray-700">Macro Exact Match</span>
              <span className="text-lg font-bold text-gray-900">
                {(metrics.extraction.macro_exact_match * 100).toFixed(1)}%
              </span>
            </div>
            <div className="flex justify-between items-center">
              <span className="text-sm text-gray-700">Macro Token F1</span>
              <span className="text-lg font-bold text-gray-900">
                {(metrics.extraction.macro_token_f1 * 100).toFixed(1)}%
              </span>
            </div>
            <div className="flex justify-between items-center">
              <span className="text-sm text-gray-700">Overall Confidence</span>
              <span className="text-lg font-bold text-gray-900">
                {(metrics.extraction.overall_confidence * 100).toFixed(1)}%
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Confidence Distribution */}
      {confidenceChartData.length > 0 && (
        <div className="bg-white shadow rounded-lg p-6">
          <h2 className="text-lg font-medium text-gray-900 mb-4">Confidence Distribution</h2>
          <ResponsiveContainer width="100%" height={300}>
            <BarChart data={confidenceChartData}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="bin" />
              <YAxis />
              <Tooltip />
              <Legend />
              <Bar dataKey="classification" fill="#3B82F6" name="Classification" />
              <Bar dataKey="extraction" fill="#10B981" name="Extraction" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Learning Metrics */}
      <div className="bg-white shadow rounded-lg p-6">
        <h2 className="text-lg font-medium text-gray-900 mb-4">Learning Loop Impact</h2>
        <div className="grid grid-cols-3 gap-6">
          <div>
            <p className="text-sm text-gray-600">Total Corrections</p>
            <p className="text-3xl font-bold text-gray-900">{metrics.learning.total_corrections}</p>
          </div>
          <div>
            <p className="text-sm text-gray-600">Few-shot Examples Used</p>
            <p className="text-3xl font-bold text-gray-900">
              {metrics.learning.few_shot_examples_used}
            </p>
          </div>
          <div>
            <p className="text-sm text-gray-600">Validation Rules</p>
            <p className="text-3xl font-bold text-gray-900">
              {metrics.learning.validation_rules_generated}
            </p>
          </div>
        </div>
        {Object.keys(metrics.learning.quality_improvement).length > 0 && (
          <div className="mt-6">
            <h3 className="text-sm font-medium text-gray-700 mb-2">Quality Improvements</h3>
            <div className="space-y-2">
              {Object.entries(metrics.learning.quality_improvement).map(([metric, improvement]) => (
                <div key={metric} className="flex justify-between items-center text-sm">
                  <span className="text-gray-700">{metric}</span>
                  <span className="text-green-600 font-medium">
                    +{(improvement * 100).toFixed(1)}%
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Operational Stats */}
      <div className="bg-white shadow rounded-lg p-6">
        <h2 className="text-lg font-medium text-gray-900 mb-4">Operational Metrics</h2>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-6">
          <div>
            <p className="text-sm text-gray-600">Documents Processed</p>
            <p className="text-2xl font-bold text-gray-900">
              {metrics.operational.total_documents_processed}
            </p>
          </div>
          <div>
            <p className="text-sm text-gray-600">P50 Latency</p>
            <p className="text-2xl font-bold text-gray-900">
              {metrics.operational.p50_latency_ms.toFixed(0)}ms
            </p>
          </div>
          <div>
            <p className="text-sm text-gray-600">Total Cost</p>
            <p className="text-2xl font-bold text-gray-900">
              ${metrics.operational.total_cost.toFixed(2)}
            </p>
          </div>
          <div>
            <p className="text-sm text-gray-600">Auto-approve Rate</p>
            <p className="text-2xl font-bold text-gray-900">
              {(metrics.operational.auto_approve_rate * 100).toFixed(1)}%
            </p>
          </div>
        </div>
      </div>

      <div className="text-xs text-gray-500 text-right">
        Last updated: {new Date(metrics.last_updated).toLocaleString()}
      </div>
    </div>
  );
}
