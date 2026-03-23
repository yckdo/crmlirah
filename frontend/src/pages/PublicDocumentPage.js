/**
 * CRM LIRAH - Public Document Page
 * Page d'accès public aux documents partagés
 */
import React, { useState, useEffect } from 'react';
import { useParams } from 'react-router-dom';
import { Card, CardContent } from '../components/ui/card';
import { Button } from '../components/ui/button';
import { FileText, Download, AlertCircle, Clock, Building2 } from 'lucide-react';

const API_URL = process.env.REACT_APP_BACKEND_URL || '';

export default function PublicDocumentPage() {
  const { token } = useParams();
  const [docInfo, setDocInfo] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    loadDocInfo();
  }, [token]);

  const loadDocInfo = async () => {
    try {
      const response = await fetch(`${API_URL}/api/public/d/${token}/info`);
      if (!response.ok) {
        const data = await response.json();
        throw new Error(data.detail || 'Lien invalide');
      }
      const data = await response.json();
      setDocInfo(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleDownload = () => {
    window.location.href = `${API_URL}/api/public/d/${token}`;
  };

  const formatSize = (bytes) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  const formatExpiry = (isoString) => {
    const date = new Date(isoString);
    return date.toLocaleString('fr-FR', {
      day: '2-digit',
      month: 'long',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  };

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-blue-50 via-white to-indigo-50">
        <div className="w-8 h-8 border-2 border-blue-600 border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center p-4 bg-gradient-to-br from-blue-50 via-white to-indigo-50">
        <Card className="w-full max-w-md">
          <CardContent className="p-8 text-center">
            <div className="w-16 h-16 bg-red-100 rounded-full flex items-center justify-center mx-auto mb-4">
              <AlertCircle className="w-8 h-8 text-red-600" />
            </div>
            <h1 className="text-xl font-bold text-gray-900 mb-2">Lien non valide</h1>
            <p className="text-gray-500">{error}</p>
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <div className="min-h-screen flex flex-col items-center justify-center p-4 bg-gradient-to-br from-blue-50 via-white to-indigo-50">
      {/* Logo */}
      <div className="flex items-center gap-3 mb-8">
        <div className="w-10 h-10 bg-gradient-to-br from-blue-600 to-indigo-600 rounded-xl flex items-center justify-center">
          <Building2 className="w-6 h-6 text-white" />
        </div>
        <span className="font-bold text-lg">CRM LIRAH</span>
      </div>

      <Card className="w-full max-w-md shadow-xl" data-testid="public-doc-card">
        <CardContent className="p-8">
          <div className="text-center mb-6">
            <div className="w-20 h-20 bg-blue-50 rounded-2xl flex items-center justify-center mx-auto mb-4">
              <FileText className="w-10 h-10 text-blue-600" />
            </div>
            <h1 className="text-xl font-bold text-gray-900 mb-1">
              Document partagé
            </h1>
            <p className="text-sm text-gray-500">
              Ce document a été partagé avec vous
            </p>
          </div>

          <div className="bg-gray-50 rounded-xl p-4 mb-6">
            <h2 className="font-medium text-gray-900 mb-3 truncate" title={docInfo.filename}>
              {docInfo.filename}
            </h2>
            <div className="space-y-2 text-sm text-gray-500">
              <div className="flex items-center justify-between">
                <span>Taille</span>
                <span className="font-mono">{formatSize(docInfo.size)}</span>
              </div>
              <div className="flex items-center justify-between">
                <span>Type</span>
                <span className="font-mono">{docInfo.mime_type}</span>
              </div>
              <div className="flex items-center justify-between">
                <span>Accès restants</span>
                <span className="font-bold text-blue-600">{docInfo.remaining_access}</span>
              </div>
            </div>
          </div>

          <div className="flex items-center gap-2 text-xs text-gray-400 mb-6">
            <Clock className="w-4 h-4" />
            <span>Expire le {formatExpiry(docInfo.expires_at)}</span>
          </div>

          <Button
            onClick={handleDownload}
            className="w-full h-12 bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-700 hover:to-indigo-700"
            data-testid="download-btn"
          >
            <Download className="w-5 h-5 mr-2" />
            Télécharger le document
          </Button>
        </CardContent>
      </Card>

      <p className="mt-8 text-sm text-gray-400">
        staging.gedlirah.fr © 2024 LIRA Corp
      </p>
    </div>
  );
}
