import { ReactNode } from 'react';
import { Navigate } from 'react-router-dom';
import { useGeoAuth } from '@/contexts/GeoAuthContext';
import { GeoProjectProvider } from '@/contexts/GeoProjectContext';
import { Skeleton } from '@/components/ui/skeleton';
import GeoLayout from './GeoLayout';
import ErrorBoundary from './ErrorBoundary';

export default function GeoProtectedRoute({ children }: { children: ReactNode }) {
  const { user, loading } = useGeoAuth();

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50">
        <Skeleton className="h-8 w-48 rounded-lg" />
      </div>
    );
  }
  if (!user) return <Navigate to="/geo/login" replace />;
  return (
    <GeoProjectProvider>
      <GeoLayout>
        <ErrorBoundary>{children}</ErrorBoundary>
      </GeoLayout>
    </GeoProjectProvider>
  );
}