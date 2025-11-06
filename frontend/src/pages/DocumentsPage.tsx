import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { Upload, FileText, Clock, CheckCircle, AlertCircle } from 'lucide-react';
import { documentsApi } from '../services/api';
import type { Document } from '../types';

export default function DocumentsPage() {
  const [uploading, setUploading] = useState(false);
  const [isDragging, setIsDragging] = useState(false);
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const { data, isLoading } = useQuery({
    queryKey: ['documents'],
    queryFn: () => documentsApi.listDocuments(),
    refetchInterval: 3000,
  });

  const uploadMutation = useMutation({
    mutationFn: documentsApi.upload,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['documents'] });
      setUploading(false);
    },
  });

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      setUploading(true);
      await uploadMutation.mutateAsync(file);
    }
  };

  const handleDragOver = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(true);
  };

  const handleDragLeave = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
  };

  const handleDrop = async (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);

    const file = e.dataTransfer.files?.[0];
    if (file) {
      // Validate file type
      const validTypes = ['.pdf', '.png', '.jpg', '.jpeg', '.tiff'];
      const fileExtension = '.' + file.name.split('.').pop()?.toLowerCase();

      if (validTypes.includes(fileExtension)) {
        setUploading(true);
        await uploadMutation.mutateAsync(file);
      } else {
        alert('Invalid file type. Please upload PDF, PNG, JPG, JPEG, or TIFF files only.');
      }
    }
  };

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'uploaded':
      case 'processing':
        return <Clock className="w-5 h-5 text-yellow-500" />;
      case 'needs_review':
        return <AlertCircle className="w-5 h-5 text-orange-500" />;
      case 'completed':
      case 'reviewed':
        return <CheckCircle className="w-5 h-5 text-green-500" />;
      default:
        return <FileText className="w-5 h-5 text-gray-500" />;
    }
  };

  const getStatusBadge = (status: string) => {
    const classes: Record<string, string> = {
      uploaded: 'bg-blue-100 text-blue-800',
      processing: 'bg-yellow-100 text-yellow-800',
      needs_review: 'bg-orange-100 text-orange-800',
      completed: 'bg-green-100 text-green-800',
      reviewed: 'bg-green-100 text-green-800',
      error: 'bg-red-100 text-red-800',
    };
    return classes[status] || 'bg-gray-100 text-gray-800';
  };

  return (
    <div className="space-y-6">
      {/* Upload Panel */}
      <div className="bg-white shadow rounded-lg p-6">
        <h2 className="text-lg font-medium text-gray-900 mb-4">Upload Document</h2>
        <div
          className={`border-2 border-dashed rounded-lg p-12 text-center transition-colors ${
            isDragging
              ? 'border-blue-500 bg-blue-50'
              : 'border-gray-300 hover:border-gray-400'
          }`}
          onDragOver={handleDragOver}
          onDragLeave={handleDragLeave}
          onDrop={handleDrop}
        >
          <input
            type="file"
            id="file-upload"
            className="hidden"
            accept=".pdf,.png,.jpg,.jpeg,.tiff"
            onChange={handleFileUpload}
            disabled={uploading}
          />
          <label
            htmlFor="file-upload"
            className="cursor-pointer flex flex-col items-center"
          >
            <Upload className="w-12 h-12 text-gray-400 mb-4" />
            <p className="text-sm text-gray-600 mb-2">
              {uploading ? 'Uploading...' : 'Click to upload or drag and drop'}
            </p>
            <p className="text-xs text-gray-500">
              PDF, PNG, JPG, or TIFF (max 10MB)
            </p>
          </label>
        </div>
      </div>

      {/* Documents List */}
      <div className="bg-white shadow rounded-lg">
        <div className="px-6 py-4 border-b border-gray-200">
          <h2 className="text-lg font-medium text-gray-900">Documents</h2>
        </div>
        <div className="divide-y divide-gray-200">
          {isLoading && (
            <div className="p-6 text-center text-gray-500">Loading...</div>
          )}

          {data?.documents.length === 0 && !isLoading && (
            <div className="p-6 text-center text-gray-500">
              No documents yet. Upload one to get started.
            </div>
          )}

          {data?.documents.map((doc: Document) => (
            <div
              key={doc.id}
              className="p-6 hover:bg-gray-50 cursor-pointer transition-colors"
              onClick={() => navigate(`/document/${doc.id}`)}
            >
              <div className="flex items-center justify-between">
                <div className="flex items-center space-x-4 flex-1">
                  {getStatusIcon(doc.status)}
                  <div className="flex-1">
                    <p className="text-sm font-medium text-gray-900">
                      {doc.filename}
                    </p>
                    <div className="flex items-center space-x-4 mt-1">
                      <span
                        className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${getStatusBadge(
                          doc.status
                        )}`}
                      >
                        {doc.status.replace('_', ' ')}
                      </span>
                      {doc.classification && (
                        <span className="text-xs text-gray-500">
                          Type: {doc.classification.predicted_type}
                        </span>
                      )}
                      {doc.classification && (
                        <span className="text-xs text-gray-500">
                          Confidence: {(doc.classification.confidence * 100).toFixed(1)}%
                        </span>
                      )}
                    </div>
                  </div>
                </div>
                <div className="text-xs text-gray-500">
                  {new Date(doc.uploaded_at).toLocaleString()}
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
