/**
 * CRM LIRAH - Autorisations Page
 * Gestion des autorisations de consultation
 */
import React, { useState, useEffect, useCallback } from 'react';
import { authorizationsService, documentsService } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { Button } from '../components/ui/button';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import { Card, CardContent, CardHeader, CardTitle } from '../components/ui/card';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '../components/ui/dialog';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '../components/ui/select';
import {
  Shield,
  Plus,
  Clock,
  CheckCircle,
  XCircle,
  User,
  FileText,
  Check,
  X,
} from 'lucide-react';
import { toast } from 'sonner';

export default function AutorisationsPage() {
  const { isDirecteurOrAdmin } = useAuth();
  const [authorizations, setAuthorizations] = useState([]);
  const [documents, setDocuments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState('all');
  const [createOpen, setCreateOpen] = useState(false);
  const [formData, setFormData] = useState({
    document_id: '',
    first_name: '',
    last_name: '',
    email: '',
  });

  const loadData = useCallback(async () => {
    try {
      const [authData, docsData] = await Promise.all([
        authorizationsService.list(filter === 'all' ? null : filter),
        documentsService.list(),
      ]);
      setAuthorizations(authData.authorizations || []);
      setDocuments(docsData.documents || []);
    } catch (error) {
      toast.error('Erreur lors du chargement');
    } finally {
      setLoading(false);
    }
  }, [filter]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleCreate = async (e) => {
    e.preventDefault();
    try {
      await authorizationsService.create(formData);
      toast.success('Autorisation créée');
      setCreateOpen(false);
      setFormData({ document_id: '', first_name: '', last_name: '', email: '' });
      loadData();
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Erreur lors de la création');
    }
  };

  const handleUpdate = async (id, status) => {
    try {
      await authorizationsService.update(id, status);
      toast.success(`Autorisation ${status === 'approved' ? 'approuvée' : 'rejetée'}`);
      loadData();
    } catch (error) {
      toast.error('Erreur lors de la mise à jour');
    }
  };

  const getStatusConfig = (status) => {
    switch (status) {
      case 'pending':
        return { icon: Clock, label: 'En attente', class: 'status-pending' };
      case 'approved':
        return { icon: CheckCircle, label: 'Approuvée', class: 'status-approved' };
      case 'rejected':
        return { icon: XCircle, label: 'Rejetée', class: 'status-rejected' };
      default:
        return { icon: Clock, label: status, class: 'status-pending' };
    }
  };

  const formatDate = (isoString) => {
    return new Date(isoString).toLocaleDateString('fr-FR', {
      day: '2-digit',
      month: 'short',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  };

  const stats = {
    pending: authorizations.filter((a) => a.status === 'pending').length,
    approved: authorizations.filter((a) => a.status === 'approved').length,
    rejected: authorizations.filter((a) => a.status === 'rejected').length,
  };

  return (
    <div className="space-y-6 animate-fade-in" data-testid="autorisations-page">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Autorisations</h1>
          <p className="text-gray-500 mt-1">Gérez les demandes de consultation</p>
        </div>
        <Dialog open={createOpen} onOpenChange={setCreateOpen}>
          <DialogTrigger asChild>
            <Button className="bg-blue-600 hover:bg-blue-700" data-testid="create-auth-btn">
              <Plus className="w-4 h-4 mr-2" />
              Nouvelle autorisation
            </Button>
          </DialogTrigger>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>Créer une autorisation</DialogTitle>
            </DialogHeader>
            <form onSubmit={handleCreate} className="space-y-4 py-4">
              <div className="space-y-2">
                <Label>Document</Label>
                <Select
                  value={formData.document_id}
                  onValueChange={(v) => setFormData({ ...formData, document_id: v })}
                >
                  <SelectTrigger data-testid="select-document">
                    <SelectValue placeholder="Sélectionner un document" />
                  </SelectTrigger>
                  <SelectContent>
                    {documents.map((doc) => (
                      <SelectItem key={doc.id} value={doc.id}>
                        {doc.original_filename}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div className="space-y-2">
                  <Label>Prénom</Label>
                  <Input
                    value={formData.first_name}
                    onChange={(e) => setFormData({ ...formData, first_name: e.target.value })}
                    required
                    data-testid="input-firstname"
                  />
                </div>
                <div className="space-y-2">
                  <Label>Nom</Label>
                  <Input
                    value={formData.last_name}
                    onChange={(e) => setFormData({ ...formData, last_name: e.target.value })}
                    required
                    data-testid="input-lastname"
                  />
                </div>
              </div>
              <div className="space-y-2">
                <Label>Email (optionnel)</Label>
                <Input
                  type="email"
                  value={formData.email}
                  onChange={(e) => setFormData({ ...formData, email: e.target.value })}
                  data-testid="input-email"
                />
              </div>
              <Button type="submit" className="w-full" data-testid="submit-auth">
                Créer l'autorisation
              </Button>
            </form>
          </DialogContent>
        </Dialog>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-3 gap-4">
        <Card className="cursor-pointer" onClick={() => setFilter('pending')}>
          <CardContent className="p-4 flex items-center gap-3">
            <div className="w-10 h-10 bg-yellow-100 rounded-lg flex items-center justify-center">
              <Clock className="w-5 h-5 text-yellow-600" />
            </div>
            <div>
              <p className="text-2xl font-bold">{stats.pending}</p>
              <p className="text-xs text-gray-500">En attente</p>
            </div>
          </CardContent>
        </Card>
        <Card className="cursor-pointer" onClick={() => setFilter('approved')}>
          <CardContent className="p-4 flex items-center gap-3">
            <div className="w-10 h-10 bg-green-100 rounded-lg flex items-center justify-center">
              <CheckCircle className="w-5 h-5 text-green-600" />
            </div>
            <div>
              <p className="text-2xl font-bold">{stats.approved}</p>
              <p className="text-xs text-gray-500">Approuvées</p>
            </div>
          </CardContent>
        </Card>
        <Card className="cursor-pointer" onClick={() => setFilter('rejected')}>
          <CardContent className="p-4 flex items-center gap-3">
            <div className="w-10 h-10 bg-red-100 rounded-lg flex items-center justify-center">
              <XCircle className="w-5 h-5 text-red-600" />
            </div>
            <div>
              <p className="text-2xl font-bold">{stats.rejected}</p>
              <p className="text-xs text-gray-500">Rejetées</p>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Filter */}
      <div className="flex items-center gap-2">
        <Button
          variant={filter === 'all' ? 'default' : 'outline'}
          size="sm"
          onClick={() => setFilter('all')}
        >
          Toutes
        </Button>
        <Button
          variant={filter === 'pending' ? 'default' : 'outline'}
          size="sm"
          onClick={() => setFilter('pending')}
        >
          En attente
        </Button>
        <Button
          variant={filter === 'approved' ? 'default' : 'outline'}
          size="sm"
          onClick={() => setFilter('approved')}
        >
          Approuvées
        </Button>
        <Button
          variant={filter === 'rejected' ? 'default' : 'outline'}
          size="sm"
          onClick={() => setFilter('rejected')}
        >
          Rejetées
        </Button>
      </div>

      {/* List */}
      {loading ? (
        <div className="space-y-3">
          {[1, 2, 3].map((i) => (
            <Card key={i} className="animate-pulse">
              <CardContent className="p-4">
                <div className="h-16 bg-gray-200 rounded" />
              </CardContent>
            </Card>
          ))}
        </div>
      ) : authorizations.length === 0 ? (
        <Card>
          <CardContent className="flex flex-col items-center justify-center py-16">
            <Shield className="w-16 h-16 text-gray-300 mb-4" />
            <p className="text-lg font-medium text-gray-500">Aucune autorisation</p>
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-3">
          {authorizations.map((auth) => {
            const statusConfig = getStatusConfig(auth.status);
            const StatusIcon = statusConfig.icon;
            return (
              <Card key={auth.id} data-testid={`auth-${auth.id}`}>
                <CardContent className="p-4">
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                    <div className="flex items-start gap-4">
                      <div className="w-10 h-10 bg-blue-50 rounded-full flex items-center justify-center flex-shrink-0">
                        <User className="w-5 h-5 text-blue-600" />
                      </div>
                      <div>
                        <h3 className="font-medium">
                          {auth.first_name} {auth.last_name}
                        </h3>
                        <div className="flex items-center gap-2 mt-1 text-sm text-gray-500">
                          <FileText className="w-4 h-4" />
                          <span className="truncate max-w-[200px]">{auth.document_name}</span>
                        </div>
                        <p className="text-xs text-gray-400 mt-1">{formatDate(auth.created_at)}</p>
                      </div>
                    </div>
                    <div className="flex items-center gap-3">
                      <span className={`px-3 py-1 rounded-full text-xs font-medium ${statusConfig.class}`}>
                        <StatusIcon className="w-3 h-3 inline mr-1" />
                        {statusConfig.label}
                      </span>
                      {auth.status === 'pending' && isDirecteurOrAdmin() && (
                        <div className="flex items-center gap-1">
                          <Button
                            size="icon"
                            variant="ghost"
                            className="text-green-600 hover:bg-green-50"
                            onClick={() => handleUpdate(auth.id, 'approved')}
                            data-testid={`approve-${auth.id}`}
                          >
                            <Check className="w-4 h-4" />
                          </Button>
                          <Button
                            size="icon"
                            variant="ghost"
                            className="text-red-600 hover:bg-red-50"
                            onClick={() => handleUpdate(auth.id, 'rejected')}
                            data-testid={`reject-${auth.id}`}
                          >
                            <X className="w-4 h-4" />
                          </Button>
                        </div>
                      )}
                    </div>
                  </div>
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}
