import axios from 'axios';
import type { Document, CorrectionRequest, Metrics, DocumentType } from '../types';

const API_BASE_URL = '/api';

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

export const documentsApi = {
  upload: async (file: File): Promise<{ document_id: string; status: string; message: string }> => {
    const formData = new FormData();
    formData.append('file', file);

    const response = await api.post('/documents/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return response.data;
  },

  getDocument: async (documentId: string): Promise<Document> => {
    const response = await api.get(`/documents/${documentId}`);
    return response.data;
  },

  listDocuments: async (page: number = 1, pageSize: number = 20, status?: string) => {
    const params = new URLSearchParams({
      page: page.toString(),
      page_size: pageSize.toString(),
    });

    if (status) {
      params.append('status', status);
    }

    const response = await api.get(`/documents?${params.toString()}`);
    return response.data;
  },

  submitCorrection: async (
    documentId: string,
    correction: CorrectionRequest
  ): Promise<{ correction_id: string; message: string; metrics_updated: boolean }> => {
    const response = await api.post(`/documents/${documentId}/correct`, correction);
    return response.data;
  },

  getFile: (documentId: string): string => {
    return `${API_BASE_URL}/files/${documentId}`;
  },
};

export const metricsApi = {
  getMetrics: async (): Promise<Metrics> => {
    const response = await api.get('/metrics');
    return response.data.metrics;
  },
};

export const configApi = {
  getThresholds: async (): Promise<Record<string, { classification: number; extraction: number }>> => {
    const response = await api.get('/config/thresholds');
    return response.data;
  },

  updateThreshold: async (
    typeKey: string,
    thresholdType: string,
    value: number
  ): Promise<{ message: string }> => {
    const response = await api.put('/config/thresholds', {
      type_key: typeKey,
      threshold_type: thresholdType,
      value,
    });
    return response.data;
  },

  getDocumentTypes: async (): Promise<Record<string, DocumentType>> => {
    const response = await api.get('/config/document-types');
    return response.data;
  },
};

export default api;
