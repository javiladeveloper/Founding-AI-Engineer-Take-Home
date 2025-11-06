import { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { ArrowLeft, Save, AlertTriangle } from 'lucide-react';
import { documentsApi } from '../services/api';

export default function DocumentDetailPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [documentType, setDocumentType] = useState('');
  const [fields, setFields] = useState<Record<string, any>>({});
  const [notes, setNotes] = useState('');

  const { data: document, isLoading } = useQuery({
    queryKey: ['document', id],
    queryFn: () => documentsApi.getDocument(id!),
    enabled: !!id,
  });

  // Update state when document data changes
  useEffect(() => {
    if (document) {
      if (document.classification) {
        setDocumentType(document.corrected_type || document.classification.predicted_type);
      }
      if (document.extraction) {
        const fieldValues: Record<string, any> = {};
        document.extraction.fields.forEach((field) => {
          fieldValues[field.name] = document.corrected_fields?.[field.name] ?? field.value;
        });
        setFields(fieldValues);
      }
    }
  }, [document]);

  const correctionMutation = useMutation({
    mutationFn: (data: any) => documentsApi.submitCorrection(id!, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['document', id] });
      queryClient.invalidateQueries({ queryKey: ['documents'] });
      alert('Correction saved successfully!');
    },
  });

  const handleSubmitCorrection = () => {
    correctionMutation.mutate({
      document_type: documentType !== document?.classification?.predicted_type ? documentType : undefined,
      fields,
      notes: notes || undefined,
    });
  };

  if (isLoading) {
    return <div className="text-center py-12">Loading document...</div>;
  }

  if (!document) {
    return <div className="text-center py-12">Document not found</div>;
  }

  const needsReview =
    document.classification?.needs_review || document.extraction?.needs_review;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <button
          onClick={() => navigate('/')}
          className="flex items-center text-gray-600 hover:text-gray-900"
        >
          <ArrowLeft className="w-5 h-5 mr-2" />
          Back to Documents
        </button>
        <button
          onClick={handleSubmitCorrection}
          className="inline-flex items-center px-4 py-2 border border-transparent rounded-md shadow-sm text-sm font-medium text-white bg-blue-600 hover:bg-blue-700"
          disabled={correctionMutation.isLoading}
        >
          <Save className="w-4 h-4 mr-2" />
          Save Correction
        </button>
      </div>

      {/* Document Info */}
      <div className="bg-white shadow rounded-lg p-6">
        <h1 className="text-2xl font-bold text-gray-900 mb-2">{document.filename}</h1>
        <div className="flex items-center space-x-4 text-sm text-gray-600">
          <span>Status: {document.status}</span>
          <span>Pages: {document.total_pages}</span>
          {document.processing_time_ms && (
            <span>Processing: {document.processing_time_ms.toFixed(0)}ms</span>
          )}
        </div>
      </div>

      {needsReview && (
        <div className="bg-orange-50 border border-orange-200 rounded-lg p-4 flex items-start">
          <AlertTriangle className="w-5 h-5 text-orange-500 mr-3 mt-0.5" />
          <div>
            <h3 className="text-sm font-medium text-orange-800">Review Required</h3>
            <p className="text-sm text-orange-700 mt-1">
              This document has low confidence predictions. Please review and correct.
            </p>
          </div>
        </div>
      )}

      <div className="grid grid-cols-2 gap-6">
        {/* PDF Viewer */}
        <div className="bg-white shadow rounded-lg p-6">
          <h2 className="text-lg font-medium text-gray-900 mb-4">Document Preview</h2>
          <div className="border rounded overflow-hidden bg-gray-100" style={{ height: '600px' }}>
            <object
              data={documentsApi.getFile(document.id)}
              type="application/pdf"
              className="w-full h-full"
            >
              <div className="flex flex-col items-center justify-center h-full p-8 text-center">
                <p className="text-gray-600 mb-4">
                  PDF preview not available in your browser.
                </p>
                <a
                  href={documentsApi.getFile(document.id)}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center px-4 py-2 border border-transparent rounded-md shadow-sm text-sm font-medium text-white bg-blue-600 hover:bg-blue-700"
                >
                  Open PDF in New Tab
                </a>
              </div>
            </object>
          </div>
        </div>

        {/* Fields Editor */}
        <div className="bg-white shadow rounded-lg p-6 space-y-6">
          <div>
            <h2 className="text-lg font-medium text-gray-900 mb-4">Document Classification</h2>
            <div className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">
                  Document Type
                </label>
                <select
                  value={documentType}
                  onChange={(e) => setDocumentType(e.target.value)}
                  className="w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500"
                >
                  <option value="bank_statement">Bank Statement</option>
                  <option value="government_id">Government ID</option>
                  <option value="w9">W-9 Form</option>
                  <option value="certificate_of_insurance">Certificate of Insurance</option>
                  <option value="articles_of_incorporation">Articles of Incorporation</option>
                  <option value="unknown">Unknown/Other</option>
                </select>
                {document.classification && (
                  <p className="text-sm text-gray-500 mt-1">
                    Confidence: {(document.classification.confidence * 100).toFixed(1)}%
                  </p>
                )}
              </div>
            </div>
          </div>

          <div>
            <h2 className="text-lg font-medium text-gray-900 mb-4">Extracted Fields</h2>
            <div className="space-y-4 max-h-96 overflow-y-auto">
              {document.extraction?.fields.map((field) => (
                <div key={field.name}>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    {field.name.replace(/_/g, ' ').replace(/\b\w/g, (l) => l.toUpperCase())}
                  </label>
                  <input
                    type="text"
                    value={fields[field.name] ?? ''}
                    onChange={(e) => setFields({ ...fields, [field.name]: e.target.value })}
                    className={`w-full px-3 py-2 border rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500 ${
                      !field.validation_passed ? 'border-red-300' : 'border-gray-300'
                    }`}
                  />
                  <div className="flex items-center justify-between mt-1">
                    <span className="text-xs text-gray-500">
                      Confidence: {(field.confidence * 100).toFixed(1)}%
                    </span>
                    {!field.validation_passed && field.validation_message && (
                      <span className="text-xs text-red-600">{field.validation_message}</span>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">Notes</label>
            <textarea
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              rows={3}
              className="w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500"
              placeholder="Optional notes about this correction..."
            />
          </div>
        </div>
      </div>
    </div>
  );
}
