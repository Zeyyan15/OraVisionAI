/**
 * OraVisionAI - Patient Screening History List Page
 *
 * Paginated screening history with status filter pills and clean navigation to detailed findings.
 */

import React, { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { listPatientScreenings } from '../../api/screeningEndpoints';
import { ScreeningResponse } from '../../types/screening';
import type { ScreeningStatus } from '../../types/domain';
import { Button } from '../../components/ui/Button';
import { Badge } from '../../components/ui/Badge';
import { LoadingSkeleton } from '../../components/feedback/LoadingSkeleton';
import { EmptyState } from '../../components/feedback/EmptyState';
import { ErrorState } from '../../components/feedback/ErrorState';
import {
  Plus,
  Clock,
  ChevronRight,
  RefreshCw,
  ChevronLeft,
  CheckCircle2,
  AlertCircle,
  Loader2,
  FileText,
  UploadCloud,
} from 'lucide-react';

const STATUS_FILTERS: Array<{ value: string; label: string }> = [
  { value: 'all', label: 'All' },
  { value: 'completed', label: 'Completed' },
  { value: 'processing', label: 'Processing' },
  { value: 'uploading', label: 'Uploading' },
  { value: 'pending', label: 'Pending' },
  { value: 'failed', label: 'Failed' },
];

function formatSessionDate(iso: string): { date: string; time: string } {
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) {
    return { date: 'Oral Screening Session', time: 'Date unavailable' };
  }
  return {
    date: parsed.toLocaleDateString(undefined, {
      day: 'numeric',
      month: 'long',
      year: 'numeric',
    }),
    time: parsed.toLocaleTimeString(undefined, {
      hour: '2-digit',
      minute: '2-digit',
    }),
  };
}

function getStatusMeta(status: ScreeningStatus) {
  switch (status) {
    case 'completed':
      return {
        variant: 'success' as const,
        icon: CheckCircle2,
        tile: 'bg-emerald-50 text-[#087f75] ring-emerald-100',
        label: 'Completed',
      };
    case 'processing':
      return {
        variant: 'warning' as const,
        icon: Loader2,
        tile: 'bg-amber-50 text-amber-700 ring-amber-100',
        label: 'Processing',
        spin: true,
      };
    case 'uploading':
      return {
        variant: 'warning' as const,
        icon: UploadCloud,
        tile: 'bg-sky-50 text-sky-700 ring-sky-100',
        label: 'Uploading',
      };
    case 'failed':
      return {
        variant: 'danger' as const,
        icon: AlertCircle,
        tile: 'bg-rose-50 text-rose-600 ring-rose-100',
        label: 'Failed',
      };
    default:
      return {
        variant: 'neutral' as const,
        icon: FileText,
        tile: 'bg-slate-100 text-slate-600 ring-slate-200',
        label: 'Pending',
      };
  }
}

export const ScreeningsListPage: React.FC = () => {
  const navigate = useNavigate();
  const [screenings, setScreenings] = useState<ScreeningResponse[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [pageSize] = useState(10);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState<string>('all');

  const fetchList = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await listPatientScreenings(page, pageSize);
      setScreenings(data.items || []);
      setTotal(data.total || 0);
    } catch (err: unknown) {
      setError((err as Error).message || 'Failed to load screening history.');
    } finally {
      setLoading(false);
    }
  }, [page, pageSize]);

  useEffect(() => {
    fetchList();
  }, [fetchList]);

  const filteredScreenings = screenings.filter((s) => {
    if (statusFilter === 'all') return true;
    return s.status === statusFilter;
  });

  const totalPages = Math.ceil(total / pageSize) || 1;

  return (
    <div className='max-w-5xl mx-auto space-y-6 pb-8'>
      {/* Header */}
      <header className='flex flex-col sm:flex-row sm:items-end justify-between gap-4'>
        <div className='space-y-1'>
          <p className='text-[11px] font-semibold uppercase tracking-[0.14em] text-[#087f75]'>
            Your oral health record
          </p>
          <h1 className='text-2xl sm:text-3xl font-semibold tracking-tight text-[#173f38]'>
            My Screenings
          </h1>
          <p className='text-sm text-slate-500'>
            Review your past screenings, analysis results, and downloadable clinical reports.
          </p>
        </div>

        <div className='flex items-center gap-2.5 shrink-0'>
          <Button
            type='button'
            variant='outline'
            size='sm'
            onClick={fetchList}
            disabled={loading}
            className='border-[#dce8e3] text-[#173d3b] hover:bg-[#eef8f7]'
          >
            <RefreshCw className={'h-3.5 w-3.5 mr-1.5 ' + (loading ? 'animate-spin' : '')} />
            Refresh
          </Button>

          <Button
            type='button'
            variant='primary'
            size='sm'
            onClick={() => navigate('/patient/screenings/new')}
            className='bg-[#087f75] hover:bg-[#076c63] text-white shadow-sm'
          >
            <Plus className='h-4 w-4 mr-1.5' />
            New Screening
          </Button>
        </div>
      </header>

      {/* Filter Pills & Summary */}
      <div className='flex flex-col md:flex-row md:items-center justify-between gap-3 rounded-2xl border border-[#dce8e3] bg-white px-4 py-3 shadow-sm'>
        <div className='flex flex-wrap items-center gap-1.5' role='tablist' aria-label='Filter screenings by status'>
          {STATUS_FILTERS.map((filter) => {
            const active = statusFilter === filter.value;
            return (
              <button
                key={filter.value}
                type='button'
                role='tab'
                aria-selected={active}
                onClick={() => setStatusFilter(filter.value)}
                className={
                  'rounded-full px-3.5 py-1.5 text-xs font-semibold transition-colors ' +
                  (active
                    ? 'bg-[#087f75] text-white shadow-sm'
                    : 'bg-[#f4f8f7] text-[#526958] hover:bg-[#e5f1ef] hover:text-[#173d3b]')
                }
              >
                {filter.label}
                {filter.value === 'all' ? ` (${total})` : ''}
              </button>
            );
          })}
        </div>

        <p className='text-xs text-slate-500 shrink-0'>
          Showing <span className='font-semibold text-[#173f38] tabular-nums'>{filteredScreenings.length}</span> of{' '}
          <span className='font-semibold text-[#173f38] tabular-nums'>{total}</span> sessions
        </p>
      </div>

      {/* Loading Skeleton */}
      {loading && (
        <div className='space-y-3'>
          <LoadingSkeleton variant='table' count={4} />
        </div>
      )}

      {/* Error State */}
      {error && !loading && (
        <ErrorState
          title='Failed to Load Screenings'
          message={error}
          onRetry={fetchList}
        />
      )}

      {/* Empty State */}
      {!loading && !error && filteredScreenings.length === 0 && (
        <EmptyState
          title='No Screenings Found'
          description={
            statusFilter === 'all'
              ? 'You have not started any oral screenings yet. Upload your first photograph to begin.'
              : 'No screenings on this page match the selected status filter.'
          }
          actionLabel='Start New Screening'
          onAction={() => navigate('/patient/screenings/new')}
        />
      )}

      {/* Screenings List */}
      {!loading && !error && filteredScreenings.length > 0 && (
        <div className='space-y-4'>
          <div className='grid gap-3'>
            {filteredScreenings.map((screening) => {
              const meta = getStatusMeta(screening.status);
              const StatusIcon = meta.icon;
              const { date, time } = formatSessionDate(screening.created_at);
              const shortId = screening.id.slice(0, 8).toUpperCase();

              return (
                <button
                  key={screening.id}
                  type='button'
                  onClick={() => navigate('/patient/screenings/' + screening.id)}
                  className='group w-full text-left rounded-2xl border border-[#dce8e3] bg-white p-5 shadow-sm transition-all duration-150 hover:border-[#087f75]/45 hover:bg-[#fcfefd] hover:shadow-md focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#12b5a6]'
                >
                  <div className='flex items-center justify-between gap-4'>
                    <div className='flex items-start gap-4 min-w-0 flex-1'>
                      <div
                        className={
                          'mt-0.5 flex h-11 w-11 shrink-0 items-center justify-center rounded-xl ring-1 ' +
                          meta.tile
                        }
                      >
                        <StatusIcon className={'h-5 w-5 ' + (meta.spin ? 'animate-spin' : '')} />
                      </div>

                      <div className='min-w-0 flex-1 space-y-1.5'>
                        <div className='flex flex-wrap items-center gap-2.5'>
                          <h3 className='text-[15px] font-semibold text-[#173f38] group-hover:text-[#087f75] transition-colors'>
                            {date}
                          </h3>
                          <Badge variant={meta.variant}>{meta.label}</Badge>
                        </div>

                        <p className='text-[13px] text-slate-600 line-clamp-1'>
                          {screening.clinical_notes || (
                            <span className='text-slate-400'>No clinical symptoms noted</span>
                          )}
                        </p>

                        <div className='flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-400'>
                          <span className='inline-flex items-center gap-1'>
                            <Clock className='h-3.5 w-3.5' />
                            {time}
                          </span>
                          <span aria-hidden='true'>·</span>
                          <span className='font-mono text-[11px] text-slate-400'>
                            ID {shortId}
                          </span>
                        </div>
                      </div>
                    </div>

                    <div className='flex items-center gap-2 shrink-0'>
                      <span className='hidden sm:inline-flex items-center rounded-lg bg-[#f4f8f7] px-3 py-1.5 text-xs font-semibold text-[#173d3b] transition-colors group-hover:bg-[#087f75] group-hover:text-white'>
                        View results
                      </span>
                      <ChevronRight className='h-4 w-4 text-slate-400 transition-transform group-hover:translate-x-0.5 group-hover:text-[#087f75]' />
                    </div>
                  </div>
                </button>
              );
            })}
          </div>

          {/* Pagination */}
          {totalPages > 1 && (
            <div className='flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-2xl border border-[#dce8e3] bg-white px-5 py-3 text-xs text-slate-500'>
              <span>
                Page <span className='font-semibold text-[#173f38] tabular-nums'>{page}</span> of{' '}
                <span className='font-semibold text-[#173f38] tabular-nums'>{totalPages}</span>
              </span>
              <div className='flex items-center gap-2'>
                <Button
                  type='button'
                  variant='outline'
                  size='sm'
                  onClick={() => setPage((p) => Math.max(p - 1, 1))}
                  disabled={page <= 1 || loading}
                  className='border-[#dce8e3]'
                >
                  <ChevronLeft className='h-3.5 w-3.5 mr-1' />
                  Previous
                </Button>
                <Button
                  type='button'
                  variant='outline'
                  size='sm'
                  onClick={() => setPage((p) => Math.min(p + 1, totalPages))}
                  disabled={page >= totalPages || loading}
                  className='border-[#dce8e3]'
                >
                  Next
                  <ChevronRight className='h-3.5 w-3.5 ml-1' />
                </Button>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};

export default ScreeningsListPage;
