import { Component, ReactNode } from 'react';
import { Button } from '@/components/ui/button';
import Icon from '@/components/ui/icon';

interface Props { children: ReactNode; }
interface State { hasError: boolean; error: Error | null; }

export default class ErrorBoundary extends Component<Props, State> {
  state: State = { hasError: false, error: null };

  static getDerivedStateFromError(error: Error) {
    return { hasError: true, error };
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="min-h-screen flex items-center justify-center bg-slate-50">
          <div className="text-center p-8 max-w-md">
            <Icon name="AlertTriangle" size={48} className="text-amber-500 mx-auto mb-4" />
            <h2 className="text-xl font-bold mb-2">Что-то пошло не так</h2>
            <p className="text-sm text-slate-500 mb-4">
              Произошла ошибка при загрузке страницы. Попробуйте обновить.
            </p>
            <Button onClick={() => window.location.reload()}>
              <Icon name="RefreshCw" size={16} className="mr-2" />
              Обновить страницу
            </Button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}
