/**
 * CRM LIRAH - Dashboard Page
 * Tableau de bord principal
 */
import React, { useState, useEffect } from 'react';
import { useAuth } from '../context/AuthContext';
import { statsService } from '../services/api';
import { Card, CardContent, CardHeader, CardTitle } from '../components/ui/card';
import { FileText, Users, Clock, CheckCircle, TrendingUp, AlertCircle } from 'lucide-react';

export default function DashboardPage() {
  const { user } = useAuth();
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    loadStats();
  }, []);

  const loadStats = async () => {
    try {
      const data = await statsService.get();
      setStats(data);
    } catch (error) {
      console.error('Erreur chargement stats:', error);
    } finally {
      setLoading(false);
    }
  };

  const StatCard = ({ title, value, icon: Icon, color, subtext }) => (
    <Card className="card-hover" data-testid={`stat-${title.toLowerCase().replace(/\s/g, '-')}`}>
      <CardContent className="p-6">
        <div className="flex items-start justify-between">
          <div>
            <p className="text-sm font-medium text-gray-500">{title}</p>
            <p className="text-3xl font-bold mt-2">{loading ? '-' : value}</p>
            {subtext && <p className="text-xs text-gray-400 mt-1">{subtext}</p>}
          </div>
          <div className={`p-3 rounded-xl ${color}`}>
            <Icon className="w-6 h-6" />
          </div>
        </div>
      </CardContent>
    </Card>
  );

  return (
    <div className="space-y-6 animate-fade-in" data-testid="dashboard-page">
      {/* Welcome Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">
            Bonjour, {user?.first_name || user?.username} 👋
          </h1>
          <p className="text-gray-500 mt-1">
            Voici un aperçu de votre activité
          </p>
        </div>
        <div className="flex items-center gap-2 text-sm text-gray-500">
          <Clock className="w-4 h-4" />
          {new Date().toLocaleDateString('fr-FR', {
            weekday: 'long',
            year: 'numeric',
            month: 'long',
            day: 'numeric',
          })}
        </div>
      </div>

      {/* Stats Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          title="Documents"
          value={stats?.total_documents || 0}
          icon={FileText}
          color="bg-blue-100 text-blue-600"
          subtext="Total actifs"
        />
        <StatCard
          title="Utilisateurs"
          value={stats?.total_users || 0}
          icon={Users}
          color="bg-green-100 text-green-600"
          subtext="Comptes actifs"
        />
        <StatCard
          title="En attente"
          value={stats?.pending_authorizations || 0}
          icon={AlertCircle}
          color="bg-yellow-100 text-yellow-600"
          subtext="Autorisations à traiter"
        />
        <StatCard
          title="Approuvées"
          value={stats?.approved_authorizations || 0}
          icon={CheckCircle}
          color="bg-emerald-100 text-emerald-600"
          subtext="Autorisations validées"
        />
      </div>

      {/* Quick Actions & Activity */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Quick Actions */}
        <Card className="lg:col-span-1">
          <CardHeader>
            <CardTitle className="text-lg">Actions rapides</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            <QuickAction
              icon={FileText}
              label="Ajouter un document"
              href="/documents"
              color="blue"
            />
            <QuickAction
              icon={Users}
              label="Gérer les utilisateurs"
              href="/utilisateurs"
              color="green"
            />
            <QuickAction
              icon={TrendingUp}
              label="Voir les statistiques"
              href="/statistiques"
              color="purple"
            />
          </CardContent>
        </Card>

        {/* Documents by Type */}
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle className="text-lg">Documents par type</CardTitle>
          </CardHeader>
          <CardContent>
            {loading ? (
              <div className="space-y-3">
                {[1, 2, 3].map((i) => (
                  <div key={i} className="h-8 skeleton rounded" />
                ))}
              </div>
            ) : stats?.documents_by_type?.length > 0 ? (
              <div className="space-y-3">
                {stats.documents_by_type.map((item) => (
                  <div key={item.type} className="flex items-center justify-between">
                    <div className="flex items-center gap-3">
                      <div className="w-10 h-10 bg-blue-50 rounded-lg flex items-center justify-center">
                        <FileText className="w-5 h-5 text-blue-600" />
                      </div>
                      <span className="font-medium">{getMimeLabel(item.type)}</span>
                    </div>
                    <span className="text-gray-500 font-mono">{item.count}</span>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-gray-500 text-center py-8">Aucun document pour le moment</p>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Recent Activity */}
      <Card>
        <CardHeader>
          <CardTitle className="text-lg">Accès récents (24h)</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="flex items-center justify-center py-8 text-gray-500">
            <TrendingUp className="w-5 h-5 mr-2" />
            <span>{stats?.recent_access_count || 0} accès aux documents</span>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}

function QuickAction({ icon: Icon, label, href, color }) {
  return (
    <a
      href={href}
      className={`flex items-center gap-3 p-3 rounded-lg bg-${color}-50 hover:bg-${color}-100 transition-colors`}
    >
      <div className={`w-10 h-10 bg-${color}-100 rounded-lg flex items-center justify-center`}>
        <Icon className={`w-5 h-5 text-${color}-600`} />
      </div>
      <span className="font-medium text-gray-700">{label}</span>
    </a>
  );
}

function getMimeLabel(mime) {
  const labels = {
    'application/pdf': 'PDF',
    'text/plain': 'Texte',
    'text/html': 'HTML',
    'image/png': 'PNG',
    'image/jpeg': 'JPEG',
    'image/gif': 'GIF',
  };
  return labels[mime] || mime;
}
